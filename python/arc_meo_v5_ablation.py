"""Component-ablation copy of the FROZEN ARC-MEO v5 (python/arc_meo_v5.py is not modified).

arc_meo_v5_ablation() is a line-for-line copy of arc_meo_v5() with switches that each remove ONE component.
With all switches at their defaults it reproduces arc_meo_v5() exactly (tests: identical best objective,
history and evaluation count; and the 90 S1 + 27 S6 v5 results of the authoritative run).

  crr_current=False        CRR ruin without the current (random/worst/Shaw, as in "v5 without current")
                           while the task-branch current still steers base_copy/cluster_copy
  branch_current=False     base_copy/cluster_copy without the task-branch current (native v3 transfer)
                           while CRR keeps the current
  w_crr=0                  no CRR operator (the five native operators only)
  credit_on=False          no adaptive operator credit (structural probabilities only)
  structural_on=False      no structural donor-difference coupling (uniform over the native operators)
  survivor_diversity=False no 70/30 quality-diversity survivor rule (elitist truncation of unique states)
  vnd_on=False             no counted elite VND (its budget goes to the population operators)
"""
from __future__ import annotations

import math

import numpy as np

from arc_meo_v5 import OPS, W_CRR, crr
from arc_meo_v4 import branch_transfer, branch_voltage
from discrete_meo import (OPERATORS, DiscreteResult, apply_operator, coupled_operator_probabilities, evaluate_state,
                          grounded_initial_population, is_better, quality_key, random_state, _elite_vnd,
                          _environmental_selection, _operator_reward, _population_potential)
from standard_alns import _Ctx


def _elitist_selection(problem, states, solutions, population_size):
    """Feasibility-first truncation of unique states (no diversity tier)."""
    best = {}
    for s, sol in zip(states, solutions):
        inc = best.get(s)
        if inc is None or is_better(problem, sol, inc):
            best[s] = sol
    ordered = sorted(best, key=lambda s: quality_key(problem, best[s]))[:population_size]
    return ordered, [best[s] for s in ordered]


def arc_meo_v5_ablation(problem, population_size=30, evaluation_budget=5000, seed=1, *, crr_current=True,
                        branch_current=True, w_crr: float = W_CRR, credit_on=True, structural_on=True,
                        survivor_diversity=True, vnd_on=True, name="ARC-MEO v5 (ablation copy)"):
    current = crr_current or branch_current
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
            sp = (coupled_operator_probabilities(population[i], population[j], problem.n_tasks, progress)
                  if structural_on else np.full(len(OPERATORS), 1.0 / len(OPERATORS)))
            sp = np.concatenate(((1.0 - w_crr) * sp, [w_crr]))
            cp = (credit + 0.08) / np.sum(credit + 0.08)
            share = 0.25 + 0.55 * progress
            op_p = (1.0 - share) * sp + share * cp if credit_on else sp
            k = int(rng.choice(len(OPS), p=op_p / op_p.sum()))
            op = OPS[k]
            if op == "crr":
                cand = crr(ctx, rng, population[i], population[j], g[i, j] if crr_current else None, crr_current)
            elif branch_current and op in ("base_copy", "cluster_copy"):
                cand = branch_transfer(population[i], population[j], op, rng, problem, g[i, j])
            else:
                cand = apply_operator(population[i], population[j], op, rng, problem)
            if op != "crr" and problem.n_tasks >= 48 and rng.random() < 0.42 * (1.0 - progress):
                pp = (coupled_operator_probabilities(cand, population[j], problem.n_tasks, progress)
                      if structural_on else np.full(len(OPERATORS), 1.0 / len(OPERATORS)))
                cand = apply_operator(cand, population[j], str(rng.choice(OPERATORS, p=pp)), rng, problem)
            cs = evaluate_state(problem, cand)
            evaluations += 1
            attempts[op] += 1; r_cnt[k] += 1
            r_sum[k] += _operator_reward(problem, solutions[i], cs)
            if is_better(problem, cs, solutions[i]):
                successes[op] += 1
            offspring.append(cand); off_sol.append(cs)
        credit = 0.82 * credit + 0.18 * (0.10 + np.divide(r_sum, r_cnt + 1e-12))
        if survivor_diversity:
            population, solutions = _environmental_selection(problem, population + offspring, solutions + off_sol,
                                                             population_size)
        else:
            population, solutions = _elitist_selection(problem, population + offspring, solutions + off_sol,
                                                       population_size)
        cb = min(range(len(population)), key=lambda q: quality_key(problem, solutions[q]))
        if is_better(problem, solutions[cb], best_solution):
            best_state, best_solution, stagnation = population[cb], solutions[cb], 0
        else:
            stagnation += 1
        if (vnd_on and evaluations < evaluation_budget and vnd_used < vnd_cap_total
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
