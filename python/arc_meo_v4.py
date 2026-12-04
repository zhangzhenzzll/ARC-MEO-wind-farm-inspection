"""ARC-MEO v4: branch-current mission optimisation (frozen 2026-11-02).

Clean implementation of the profile ``v4-ut`` selected on the Bear Creek
development site (see protocol/PHASE0_*).  It must reproduce
``arc_v4.run(..., profile="v4-ut")`` bit-exactly; the dead computations of the
development module (node conductance, which v4 does not use) are removed and do
not consume random numbers, so results are identical.

Search step for receiver i (non-elite):
  1. donor j ~ Uniform(population \\ {i})                     (diffusive coupling)
  2. task-branch voltage drops
       g_ij(t) = w_i(t) [c_i(t) - c_j(t)]_+  1{b_i(t) != b_j(t)},
     c_i(t): energy/uplink proxy of serving task t from the base i assigns it to,
     w_i(t) = 0.35 + 0.65 u_i(k(t)) / max_k u_i(k): utilisation of t's route in i.
  3. operator o ~ structural/credit policy of v3 (unchanged)
  4. if o in {base copy, cluster transfer}: the transferred task is drawn with
     probability g_ij(t) / sum_t g_ij(t)  (branch current); otherwise, and when
     sum_t g_ij(t) = 0, the frozen v3 operator is applied unchanged.
Operators, operator credit, 70/30 quality-diversity selection, counted VND
(cap 0.09 B) and stagnation restarts are imported from the frozen v3 module.
"""
from __future__ import annotations

import math
import numpy as np

import discrete_meo as F
from discrete_meo import (
    ARC_V3_OPERATORS, OPERATORS, DiscreteResult, apply_operator, canonical_state,
    coupled_operator_probabilities, evaluate_state, grounded_initial_population, is_better,
    quality_key, random_state, _elite_vnd, _environmental_selection, _operator_reward,
    _population_potential,
)


def branch_voltage(problem, population, solutions):
    """g[i, j, t] >= 0 for receiver i, donor j, task t (see module docstring)."""
    n = problem.n_tasks
    idx = np.arange(n)
    tb = np.asarray([F._task_base_vector(s, n) for s in population], dtype=int)
    nodes = problem.n_bases + idx
    cost = (problem.library.energy_J[: problem.n_bases, nodes]
            + problem.library.energy_J[nodes, : problem.n_bases].T) / 1e5
    if problem.communication_rate_Mbps is not None:
        r = problem.communication_rate_Mbps
        cost = cost + 0.8 / np.maximum(r, 1e-3) + 12.0 * (r + 1e-12 < problem.mission.min_uplink_rate_Mbps)
    c = cost[tb, idx[None, :]]
    w = np.ones_like(c)
    for i, (state, sol) in enumerate(zip(population, solutions)):
        u = sol.battery_utilization
        scale = max(float(np.max(u, initial=1.0)), 1e-9)
        for k, route in enumerate(state.routes):
            w[i, np.asarray(route, dtype=int)] = 0.35 + 0.65 * u[k] / scale
    g = np.maximum(c[:, None, :] - c[None, :, :], 0.0) * (tb[:, None, :] != tb[None, :, :]) * w[:, None, :]
    for i in range(len(population)):
        g[i, i, :] = 0.0
    return g


def branch_transfer(state, donor, operator, rng, problem, current):
    """Base copy / cluster transfer along the branch current of one donor pair."""
    if current.sum() <= 1e-14:
        return apply_operator(state, donor, operator, rng, problem)
    routes = [list(r) for r in state.routes]
    bases = list(state.bases)
    t2r = {t: k for k, r in enumerate(routes) for t in r}
    d2r = {t: k for k, r in enumerate(donor.routes) for t in r}
    task = int(rng.choice(problem.n_tasks, p=current / current.sum()))
    if operator == "base_copy":
        cur = t2r[task]
        desired = donor.bases[d2r[task]]
        if desired in bases:
            other = bases.index(desired)
            bases[cur], bases[other] = bases[other], bases[cur]
        elif desired not in problem.unavailable_bases:
            bases[cur] = desired
        return canonical_state(routes, bases)
    mates = [t for t in donor.routes[d2r[task]] if t != task]
    if not mates:
        return apply_operator(state, donor, operator, rng, problem)
    target = int(np.argmax(np.bincount([t2r[t] for t in mates], minlength=len(routes))))
    source = t2r[task]
    if target == source:
        return apply_operator(state, donor, operator, rng, problem)
    cand = [t for t in routes[target] if d2r.get(t) != d2r[task]] or routes[target]
    exch = int(rng.choice(cand))
    routes[source][routes[source].index(task)] = exch
    routes[target][routes[target].index(exch)] = task
    return canonical_state(routes, bases)


def arc_meo_v4(problem, population_size=30, evaluation_budget=5000, seed=1, *,
               branch_current=True, operator_credit=True, diversity_tier=True, name="ARC-MEO"):
    """branch_current=False gives the no-current control (uniform donor, v3 operators)."""
    rng = np.random.default_rng(seed)
    population = grounded_initial_population(problem, rng, population_size)
    solutions = [evaluate_state(problem, s) for s in population]
    evaluations = population_size
    b = min(range(population_size), key=lambda i: quality_key(problem, solutions[i]))
    best_state, best_solution = population[b], solutions[b]
    history = [best_solution.objective]
    feasible_history = [float(np.mean([s.feasible for s in solutions]))]
    credit = np.ones(len(ARC_V3_OPERATORS))
    attempts = {o: 0 for o in ARC_V3_OPERATORS}
    successes = {o: 0 for o in ARC_V3_OPERATORS}
    stagnation = generation = 0
    vnd_interval = max(4, int(math.ceil(population_size / 8)))
    vnd_used, vnd_cap_total = 0, max(100, int(0.09 * evaluation_budget))

    while evaluations < evaluation_budget:
        generation += 1
        progress = evaluations / evaluation_budget
        potential = _population_potential(problem, solutions, feasibility_rank=True)
        g = branch_voltage(problem, population, solutions) if branch_current else None
        elite = set(np.argsort(potential)[:2].tolist())
        offspring, off_sol = [], []
        r_sum = np.zeros(len(ARC_V3_OPERATORS)); r_cnt = np.zeros(len(ARC_V3_OPERATORS))
        for i in range(population_size):
            if evaluations >= evaluation_budget:
                break
            if i in elite:
                continue
            wts = np.ones(population_size); wts[i] = 0.0; wts /= wts.sum()
            j = int(rng.choice(population_size, p=wts))
            sp = coupled_operator_probabilities(population[i], population[j], problem.n_tasks, progress)
            sp = np.concatenate((sp, [0.0]))
            if operator_credit:
                cp = (credit + 0.08) / np.sum(credit + 0.08); cp[-1] = 0.0; cp /= cp.sum()
                share = 0.25 + 0.55 * progress
                op_p = (1.0 - share) * sp + share * cp
            else:
                op_p = sp
            k = int(rng.choice(len(ARC_V3_OPERATORS), p=op_p))
            op = ARC_V3_OPERATORS[k]
            if branch_current and op in ("base_copy", "cluster_copy"):
                cand = branch_transfer(population[i], population[j], op, rng, problem, g[i, j])
            else:
                cand = apply_operator(population[i], population[j], op, rng, problem)
            if problem.n_tasks >= 48 and rng.random() < 0.42 * (1.0 - progress):
                pp = coupled_operator_probabilities(cand, population[j], problem.n_tasks, progress)
                cand = apply_operator(cand, population[j], str(rng.choice(OPERATORS, p=pp)), rng, problem)
            cs = evaluate_state(problem, cand)
            evaluations += 1
            attempts[op] += 1; r_cnt[k] += 1.0
            r_sum[k] += _operator_reward(problem, solutions[i], cs)
            if is_better(problem, cs, solutions[i]):
                successes[op] += 1
            offspring.append(cand); off_sol.append(cs)
        if operator_credit:
            credit = 0.82 * credit + 0.18 * (0.10 + np.divide(r_sum, r_cnt + 1e-12))
        states, sols = population + offspring, solutions + off_sol
        if diversity_tier:
            population, solutions = _environmental_selection(problem, states, sols, population_size)
        else:
            order = sorted(range(len(states)), key=lambda q: quality_key(problem, sols[q]))[:population_size]
            population, solutions = [states[q] for q in order], [sols[q] for q in order]
        cb = min(range(len(population)), key=lambda q: quality_key(problem, solutions[q]))
        if is_better(problem, solutions[cb], best_solution):
            best_state, best_solution, stagnation = population[cb], solutions[cb], 0
        else:
            stagnation += 1
        if (evaluations < evaluation_budget and vnd_used < vnd_cap_total
                and (generation % vnd_interval == 0 or stagnation >= 4)):
            cap = min(max(0, vnd_cap_total - vnd_used), evaluation_budget - evaluations)
            s2, sol2, used = _elite_vnd(problem, best_state, best_solution, rng, cap, edge_delta_screening=True)
            evaluations += used; vnd_used += used
            if is_better(problem, sol2, best_solution):
                best_state, best_solution, stagnation = s2, sol2, 0
                worst = max(range(len(population)), key=lambda q: quality_key(problem, solutions[q]))
                population[worst], solutions[worst] = best_state, best_solution
        if stagnation >= 9 and evaluations < evaluation_budget:
            count = min(max(2, population_size // 8), evaluation_budget - evaluations)
            for q in sorted(range(len(population)), key=lambda q: quality_key(problem, solutions[q]),
                            reverse=True)[:count]:
                population[q] = random_state(problem, rng, constructive=True)
                solutions[q] = evaluate_state(problem, population[q])
                evaluations += 1
            stagnation = 0
        history.append(best_solution.objective)
        feasible_history.append(float(np.mean([s.feasible for s in solutions])))
    return DiscreteResult(name=name, best_state=best_state, best_solution=best_solution,
                          history=np.asarray(history), feasible_history=np.asarray(feasible_history),
                          evaluations=evaluations, operator_attempts=attempts,
                          operator_successes=successes, vnd_evaluations=vnd_used)
