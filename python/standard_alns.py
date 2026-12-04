"""Standard ALNS baseline (revision; R3-2, R4-10).

Adaptive large neighbourhood search with the operator set and adaptive-weight
scheme of Ropke & Pisinger (Transp. Sci. 2006) and Pisinger & Ropke (Comput.
Oper. Res. 2007), adapted to joint support selection, assignment and routing.
Parameters are the published defaults; they were not tuned on any site.

destroy : random, worst (p = 3), Shaw-related (p = 6), route removal,
          base relocation (empties one route and moves it to an unused support point)
repair  : greedy insertion, regret-2, regret-3   (all capacity-preserving: a
          task can only enter a route with |route| < Q, so every repaired state has
          the equal route cardinality N/K required by the model)
q       : uniform in [4, min(0.4 N, 60)]
scores  : sigma1 = 33 (new global best), sigma2 = 9 (improves current),
          sigma3 = 13 (accepted, not improving); segment 100; reaction 0.1
accept  : simulated annealing on the penalised objective; T0 accepts a 5 % worse
          solution with probability 0.5; geometric cooling to 0.2 % of T0 at the
          end of the evaluation budget
start   : best of the same grounded initial population of size P (P complete
          evaluations are charged), as for every other method
Every repaired candidate is one complete objective evaluation (common budget).
Insertion costs use the compiled directed energy library and penalise task
links below the minimum uplink rate; the full evaluator decides acceptance.
"""
from __future__ import annotations

import math
import time

import numpy as np

from discrete_meo import (DiscreteResult, canonical_state, evaluate_state, grounded_initial_population,
                          is_better, quality_key, _available_bases)

SIGMA = (33.0, 9.0, 13.0)
REACTION = 0.1
SEGMENT = 100
WORST_P = 3.0
SHAW_P = 6.0
LINK_PENALTY = 1e7      # J-equivalent penalty for an inadmissible task uplink


def _route_energy(E, base, route, nb):
    seq = [base] + [nb + t for t in route] + [base]
    return sum(E[a, b] for a, b in zip(seq, seq[1:]))


class _Ctx:
    def __init__(self, problem):
        self.p = problem
        self.E = problem.library.energy_J
        self.nb = problem.n_bases
        self.n = problem.n_tasks
        self.K = problem.mission.min_uavs
        self.Q = problem.n_tasks // self.K
        rates = problem.communication_rate_Mbps
        self.link_pen = (np.zeros((self.nb, self.n)) if rates is None
                         else LINK_PENALTY * (rates + 1e-12 < problem.mission.min_uplink_rate_Mbps))
        tn = self.nb + np.arange(self.n)
        d = self.E[np.ix_(tn, tn)]
        self.related = 0.5 * (d + d.T)
        self.related /= max(float(np.max(self.related)), 1e-9)


def _removal_saving(ctx, routes, bases, task_route, t):
    k = task_route[t]; r = routes[k]; i = r.index(t)
    prev = ctx.nb + r[i - 1] if i > 0 else bases[k]
    nxt = ctx.nb + r[i + 1] if i + 1 < len(r) else bases[k]
    node = ctx.nb + t
    return ctx.E[prev, node] + ctx.E[node, nxt] - ctx.E[prev, nxt] + ctx.link_pen[bases[k], t]


def _destroy(op, ctx, rng, routes, bases, q):
    routes = [list(r) for r in routes]; bases = list(bases)
    task_route = {t: k for k, r in enumerate(routes) for t in r}
    removed = []
    if op == "random":
        removed = list(rng.choice(ctx.n, size=q, replace=False))
    elif op == "worst":
        removed_set = set()
        while len(removed) < q:
            sav = np.full(ctx.n, -np.inf)
            for k, r in enumerate(routes):
                if not r:
                    continue
                seq = np.asarray([bases[k]] + [ctx.nb + x for x in r] + [bases[k]])
                prev, node, nxt = seq[:-2], seq[1:-1], seq[2:]
                sav[np.asarray(r)] = (ctx.E[prev, node] + ctx.E[node, nxt] - ctx.E[prev, nxt]
                                      + ctx.link_pen[bases[k], np.asarray(r)])
            cand = np.argsort(-sav)[: ctx.n - len(removed_set)]
            t = int(cand[int(len(cand) * rng.random() ** WORST_P)])
            routes[task_route[t]].remove(t); removed_set.add(t); removed.append(t)
        return routes, bases, removed
    elif op == "shaw":
        seed = int(rng.integers(ctx.n)); removed = [seed]
        while len(removed) < q:
            ref = removed[int(rng.integers(len(removed)))]
            rest = [t for t in range(ctx.n) if t not in set(removed)]
            score = ctx.related[ref, rest] + 0.3 * np.array([task_route[t] != task_route[ref] for t in rest])
            order = np.argsort(score)
            removed.append(rest[int(order[int(len(order) * rng.random() ** SHAW_P)])])
    elif op in ("route", "base"):
        k = int(rng.integers(ctx.K)); removed = list(routes[k])
        if op == "base":
            free = [b for b in _available_bases(ctx.p) if b not in bases]
            if free:
                # move to one of the three free support points closest (in energy) to the route's tasks
                cost = [float(np.sum(ctx.E[b, ctx.nb + np.asarray(removed)])) for b in free]
                nearest = [free[i] for i in np.argsort(cost)[:3]]
                bases[k] = int(nearest[int(rng.integers(len(nearest)))])
    removed = [int(t) for t in removed]
    for t in removed:
        if t in routes[task_route[t]]:
            routes[task_route[t]].remove(t)
    return routes, bases, removed


def _route_insertion(ctx, route, base, tasks):
    """Cheapest insertion (cost, position) of each task in ``tasks`` into one route."""
    seq = np.asarray([base] + [ctx.nb + x for x in route] + [base])
    a, b = seq[:-1], seq[1:]
    nodes = ctx.nb + np.asarray(tasks)
    delta = ctx.E[a[None, :], nodes[:, None]] + ctx.E[nodes[:, None], b[None, :]] - ctx.E[a, b][None, :]
    pos = np.argmin(delta, axis=1)
    cost = delta[np.arange(len(tasks)), pos] + ctx.link_pen[base, np.asarray(tasks)]
    return cost, pos


def _repair(op, ctx, rng, routes, bases, removed):
    """Greedy / regret-m insertion with a cost table updated only for the changed route."""
    pending = [int(t) for t in removed]
    rng.shuffle(pending)
    K = len(routes)
    cost = np.full((ctx.n, K), np.inf); pos = np.zeros((ctx.n, K), dtype=int)

    def refresh(k):
        if len(routes[k]) >= ctx.Q or not pending:
            cost[pending, k] = np.inf
            return
        c, p_ = _route_insertion(ctx, routes[k], bases[k], pending)
        cost[pending, k] = c; pos[pending, k] = p_

    for k in range(K):
        refresh(k)
    m = {"greedy": 1, "regret2": 2, "regret3": 3}[op]
    while pending:
        sub = cost[pending]                       # (len(pending), K)
        order = np.sort(sub, axis=1)
        if m == 1:
            idx = int(np.argmin(order[:, 0]))
        else:
            finite = np.where(np.isfinite(order), order, 1e18)
            regret = np.sum(finite[:, 1:m] - finite[:, :1], axis=1)
            regret = np.where(np.isfinite(order[:, 1]) if K > 1 else False, regret, np.inf)
            key = np.lexsort((order[:, 0], -regret))  # max regret, then min cost
            idx = int(key[0])
        t = pending[idx]
        k = int(np.argmin(cost[t]))
        routes[k].insert(int(pos[t, k]), t)
        pending.remove(t)
        cost[t, :] = np.inf
        refresh(k)
    return routes


DESTROY = ("random", "worst", "shaw", "route", "base")
REPAIR = ("greedy", "regret2", "regret3")


def standard_alns(problem, population_size=30, evaluation_budget=5000, seed=1, *, name="Standard ALNS",
                  time_limit_s: float | None = None):
    """time_limit_s: optional wall-clock limit for equal-runtime experiments (the
    evaluation budget then acts only as an upper bound)."""
    t_start = time.perf_counter()
    rng = np.random.default_rng(seed)
    ctx = _Ctx(problem)
    population = grounded_initial_population(problem, rng, population_size)
    sols = [evaluate_state(problem, s) for s in population]
    evaluations = population_size
    i0 = min(range(population_size), key=lambda i: quality_key(problem, sols[i]))
    cur_state, cur = population[i0], sols[i0]
    best_state, best = cur_state, cur
    history = [best.objective]
    w_d = np.ones(len(DESTROY)); w_r = np.ones(len(REPAIR))
    s_d = np.zeros(len(DESTROY)); n_d = np.zeros(len(DESTROY))
    s_r = np.zeros(len(REPAIR)); n_r = np.zeros(len(REPAIR))
    # the constant terms 7.5K + 0.35|B| are removed before setting T0 (they are
    # identical for every state and would otherwise inflate the temperature)
    variable = max(cur.objective - 8.35 * ctx.K, 1e-6)
    T0 = -0.05 * variable / math.log(0.5)
    iters_total = max(1, evaluation_budget - evaluations)
    cooling = (0.002) ** (1.0 / iters_total)
    T = T0
    q_hi = max(4, min(int(0.4 * ctx.n), 60))
    it = 0
    seen = set()
    while evaluations < evaluation_budget:
        if time_limit_s is not None and time.perf_counter() - t_start >= time_limit_s:
            break
        it += 1
        d = int(rng.choice(len(DESTROY), p=w_d / w_d.sum()))
        r = int(rng.choice(len(REPAIR), p=w_r / w_r.sum()))
        q = int(rng.integers(4, q_hi + 1)) if q_hi > 4 else 4
        q = min(q, ctx.n)
        routes, bases, removed = _destroy(DESTROY[d], ctx, rng, cur_state.routes, cur_state.bases, q)
        routes = _repair(REPAIR[r], ctx, rng, routes, bases, removed)
        cand_state = canonical_state(routes, bases)
        cand = evaluate_state(problem, cand_state)
        evaluations += 1
        score = 0.0
        if is_better(problem, cand, best):
            best_state, best = cand_state, cand
            score = SIGMA[0]
        if is_better(problem, cand, cur):
            if score == 0.0:
                score = SIGMA[1]
            cur_state, cur = cand_state, cand
        else:
            delta = cand.objective - cur.objective
            if rng.random() < math.exp(-max(delta, 0.0) / max(T, 1e-12)):
                if cand_state not in seen and score == 0.0:
                    score = SIGMA[2]
                cur_state, cur = cand_state, cand
        seen.add(cand_state)
        s_d[d] += score; n_d[d] += 1; s_r[r] += score; n_r[r] += 1
        if it % SEGMENT == 0:
            for w, s_, n_ in ((w_d, s_d, n_d), (w_r, s_r, n_r)):
                mask = n_ > 0
                w[mask] = (1 - REACTION) * w[mask] + REACTION * s_[mask] / n_[mask]
                w[:] = np.maximum(w, 1e-3)
                s_[:] = 0; n_[:] = 0
        T *= cooling
        history.append(best.objective)
    return DiscreteResult(name=name, best_state=best_state, best_solution=best, history=np.asarray(history),
                          feasible_history=np.asarray([]), evaluations=evaluations,
                          operator_attempts={}, operator_successes={}, vnd_evaluations=0)
