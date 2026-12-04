"""ARC-MEO v5 (development candidate): v4 + current-guided ruin and recreate (CRR).

Everything of the frozen v4 is kept: grounded population, uniform donor coupling,
task-branch current g_ij(t) for base copy / cluster transfer, the five native
operators, operator credit, 70/30 quality-diversity survivor selection, counted VND
(cap 0.09 B) and stagnation restarts.  v5 adds ONE operator to the operator policy:

CRR (current-guided ruin and recreate) for receiver i and donor j
  ruin    : among tasks the donor assigns to a different support point
            (b_i(t) != b_j(t)), remove q tasks sampled without replacement with
            probability proportional to g_ij(t) + eps  (eps = 5 % of the mean
            positive current), q ~ U[4, min(0.4 N, 60)] as in standard ALNS; if
            fewer than q such tasks exist the remainder are the tasks most related
            (directed-energy proximity) to the removed set.
  recreate: regret-2 insertion (capacity preserving, equal route cardinality),
            identical to the standard ALNS baseline.
The current thus decides WHICH mission structure is torn out and rebuilt.

Ablation ``current=False`` (the "v5 without current" control): identical CRR, but
the ruin step is one of the standard ALNS removals (random, worst, Shaw), chosen
uniformly at random; q and the recreate step are unchanged.

Operator policy: CRR receives a fixed structural share W_CRR of the operator
probability; the five native operators share the rest in the v3/v4 proportions;
operator credit (gain per evaluation) is applied over all six as in v4.
"""
from __future__ import annotations

import math

import numpy as np

import discrete_meo as F
from arc_meo_v4 import branch_transfer, branch_voltage
from discrete_meo import (OPERATORS, DiscreteResult, apply_operator, canonical_state, coupled_operator_probabilities,
                          evaluate_state, grounded_initial_population, is_better, quality_key, random_state, _elite_vnd,
                          _environmental_selection, _operator_reward, _population_potential)
from standard_alns import _Ctx, _destroy, _repair

W_CRR = 0.5
OPS = tuple(OPERATORS) + ("crr",)


def _q(ctx, rng):
    hi = max(4, min(int(0.4 * ctx.n), 60))
    return min(ctx.n, int(rng.integers(4, hi + 1)) if hi > 4 else 4)


def crr(ctx, rng, state, donor, current_row, use_current: bool):
    q = _q(ctx, rng)
    routes = [list(r) for r in state.routes]; bases = list(state.bases)
    if use_current:
        tb_i = F._task_base_vector(state, ctx.n); tb_j = F._task_base_vector(donor, ctx.n)
        diff = np.flatnonzero(tb_i != tb_j)
        removed = []
        if len(diff):
            g = current_row[diff]
            pos = g[g > 0]
            eps = 0.05 * float(pos.mean()) if len(pos) else 1.0
            w = g + eps
            k = min(q, len(diff))
            removed = [int(t) for t in rng.choice(diff, size=k, replace=False, p=w / w.sum())]
        if len(removed) < q:
            rest = np.asarray([t for t in range(ctx.n) if t not in set(removed)])
            if removed:
                prox = ctx.related[np.ix_(removed, rest)].min(axis=0)
                fill = rest[np.argsort(prox, kind="stable")[: q - len(removed)]]
            else:
                fill = rng.choice(rest, size=q - len(removed), replace=False)
            removed += [int(t) for t in fill]
        task_route = {t: k for k, r in enumerate(routes) for t in r}
        for t in removed:
            routes[task_route[t]].remove(t)
    else:
        op = ("random", "worst", "shaw")[int(rng.integers(3))]
        routes, bases, removed = _destroy(op, ctx, rng, routes, bases, q)
    routes = _repair("regret2", ctx, rng, routes, bases, removed)
    return canonical_state(routes, bases)


def arc_meo_v5(problem, population_size=30, evaluation_budget=5000, seed=1, *, current=True,
               w_crr: float = W_CRR, name="ARC-MEO v5"):
    rng = np.random.default_rng(seed)
    ctx = _Ctx(problem)
    population = grounded_initial_population(problem, rng, population_size)
    solutions = [evaluate_state(problem, s) for s in population]
    evaluations = population_size
    b = min(range(population_size), key=lambda i: quality_key(problem, solutions[i]))
    best_state, best_solution = population[b], solutions[b]
    history = [best_solution.objective]
    credit = np.ones(len(OPS))
    attempts = {o: 0 for o in OPS}; successes = {o: 0 for o in OPS}
    stagnation = generation = 0
    vnd_interval = max(4, int(math.ceil(population_size / 8)))
    vnd_used, vnd_cap_total = 0, max(100, int(0.09 * evaluation_budget))
    while evaluations < evaluation_budget:
        generation += 1
        progress = evaluations / evaluation_budget
        potential = _population_potential(problem, solutions, feasibility_rank=True)
        g = branch_voltage(problem, population, solutions) if current else None
        elite = set(np.argsort(potential)[:2].tolist())
        offspring, off_sol = [], []
        r_sum = np.zeros(len(OPS)); r_cnt = np.zeros(len(OPS))
        for i in range(population_size):
            if evaluations >= evaluation_budget:
                break
            if i in elite:
                continue
            wts = np.ones(population_size); wts[i] = 0.0
            j = int(rng.choice(population_size, p=wts / wts.sum()))
            sp = coupled_operator_probabilities(population[i], population[j], problem.n_tasks, progress)
            sp = np.concatenate(((1.0 - w_crr) * sp, [w_crr]))
            cp = (credit + 0.08) / np.sum(credit + 0.08)
            share = 0.25 + 0.55 * progress
            op_p = (1.0 - share) * sp + share * cp
            k = int(rng.choice(len(OPS), p=op_p / op_p.sum()))
            op = OPS[k]
            if op == "crr":
                cand = crr(ctx, rng, population[i], population[j], g[i, j] if current else None, current)
            elif current and op in ("base_copy", "cluster_copy"):
                cand = branch_transfer(population[i], population[j], op, rng, problem, g[i, j])
            else:
                cand = apply_operator(population[i], population[j], op, rng, problem)
            if op != "crr" and problem.n_tasks >= 48 and rng.random() < 0.42 * (1.0 - progress):
                pp = coupled_operator_probabilities(cand, population[j], problem.n_tasks, progress)
                cand = apply_operator(cand, population[j], str(rng.choice(OPERATORS, p=pp)), rng, problem)
            cs = evaluate_state(problem, cand)
            evaluations += 1
            attempts[op] += 1; r_cnt[k] += 1
            r_sum[k] += _operator_reward(problem, solutions[i], cs)
            if is_better(problem, cs, solutions[i]):
                successes[op] += 1
            offspring.append(cand); off_sol.append(cs)
        credit = 0.82 * credit + 0.18 * (0.10 + np.divide(r_sum, r_cnt + 1e-12))
        population, solutions = _environmental_selection(problem, population + offspring, solutions + off_sol,
                                                         population_size)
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
    res = DiscreteResult(name=name, best_state=best_state, best_solution=best_solution, history=np.asarray(history),
                         feasible_history=np.asarray([]), evaluations=evaluations, operator_attempts=attempts,
                         operator_successes=successes, vnd_evaluations=vnd_used)
    return res
