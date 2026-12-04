"""Two-stage industrial baseline (revision; R2-7, R3-2, R4-1, R4-10).

Stage 1 - support selection: capacitated p-median MILP solved with HiGHS
          (scipy.optimize.milp).  Choose exactly K admissible support points;
          each task is served by one selected point with an admissible uplink;
          at most Q tasks per point; cost = round-trip energy support<->task.
          Support connectivity is enforced lazily: a disconnected optimum is cut
          off with a no-good constraint and the MILP is re-solved.
Stage 2 - assignment and routing: multi-depot capacitated vehicle routing with
          OR-Tools (one vehicle per selected support point, start = end = that
          point; each vehicle visits exactly Q tasks; arc cost = directed energy;
          energy and duration dimensions with soft upper bounds at the battery
          and sortie limits), PATH_CHEAPEST_ARC + GUIDED_LOCAL_SEARCH.
The final plan is scored with the same complete mission evaluator as every
other method.  OR-Tools runs compiled C++, so this baseline is compared only
under equal wall-clock time (``time_limit_s``); stage 1 may use up to 10 % of it.

Requires: pip install ortools  (Windows / Python 3.12 wheels are available).
Self-test (development site only):  python python\\ortools_two_stage.py --selftest
"""
from __future__ import annotations

import time

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import lil_matrix

from discrete_meo import DiscreteResult, canonical_state, evaluate_state, _available_bases

PENALTY_PER_J = 100      # soft-limit penalty in the OR-Tools objective (per J over the battery)
PENALTY_PER_S = 20000    # per second over the sortie limit


def select_supports(problem, time_limit_s: float = 30.0, max_cuts: int = 60):
    K = problem.mission.min_uavs
    N = problem.n_tasks
    Q = N // K
    nb = problem.n_bases
    avail = _available_bases(problem)
    tn = nb + np.arange(N)
    E = problem.library.energy_J
    cost = E[:nb, tn] + E[tn, :nb].T
    rates = problem.communication_rate_Mbps
    ok = np.ones((nb, N), bool) if rates is None else rates + 1e-12 >= problem.mission.min_uplink_rate_Mbps
    for b in range(nb):
        if b not in avail:
            ok[b, :] = False
    pairs = [(b, t) for b in avail for t in range(N) if ok[b, t]]
    nB, nX = len(avail), len(pairs)
    yi = {b: i for i, b in enumerate(avail)}
    c = np.concatenate((np.zeros(nB), np.asarray([cost[b, t] for b, t in pairs]) / 1e5))
    rows = []
    A = lil_matrix((N + nB + 1 + nX, nB + nX)); lb = []; ub = []
    r = 0
    for t in range(N):                                   # every task served once
        for j, (b, tt) in enumerate(pairs):
            if tt == t:
                A[r, nB + j] = 1
        lb.append(1); ub.append(1); r += 1
    for b in avail:                                      # capacity Q per selected point
        A[r, yi[b]] = -Q
        for j, (bb, _) in enumerate(pairs):
            if bb == b:
                A[r, nB + j] = 1
        lb.append(-np.inf); ub.append(0); r += 1
    for i in range(nB):                                  # exactly K points
        A[r, i] = 1
    lb.append(K); ub.append(K); r += 1
    for j, (b, _) in enumerate(pairs):                   # x_bt <= y_b
        A[r, nB + j] = 1; A[r, yi[b]] = -1
        lb.append(-np.inf); ub.append(0); r += 1
    cuts = []
    # binary assignment: the stage-1 solution is also a capacity- and uplink-feasible
    # task allocation (exactly Q tasks per selected point) used to start stage 2
    integrality = np.ones(nB + nX)
    t0 = time.perf_counter()
    for _ in range(max_cuts + 1):
        cons = [LinearConstraint(A.tocsr(), lb, ub)]
        for S in cuts:
            row = np.zeros(nB + nX); row[[yi[b] for b in S]] = 1
            cons.append(LinearConstraint(row, -np.inf, K - 1))
        left = max(1.0, time_limit_s - (time.perf_counter() - t0))
        res = milp(c, constraints=cons, integrality=integrality, bounds=Bounds(0, 1),
                   options={"time_limit": left, "disp": False})
        if res.x is None:
            break
        chosen = sorted(b for b in avail if res.x[yi[b]] > 0.5)
        if problem._communication_components(chosen) <= 1:
            alloc = {b: [] for b in chosen}
            for j, (b, t) in enumerate(pairs):
                if res.x[nB + j] > 0.5:
                    alloc[b].append(t)
            return chosen, alloc
        cuts.append(chosen)
        if time.perf_counter() - t0 > time_limit_s:
            break
    raise RuntimeError("stage 1 found no connected support set within its limits")


def _nearest_neighbour(problem, base, tasks):
    E, nb = problem.library.energy_J, problem.n_bases
    route, cur, left = [], base, list(tasks)
    while left:
        nxt = min(left, key=lambda t: E[cur, nb + t])
        route.append(nxt); left.remove(nxt); cur = nb + nxt
    return route


def route_with_ortools(problem, supports, time_limit_s: float, seed: int = 1, initial_routes=None):
    from ortools.constraint_solver import pywrapcp, routing_enums_pb2

    K = len(supports); N = problem.n_tasks; Q = N // K; nb = problem.n_bases
    E = problem.library.energy_J; T = problem.library.time_s
    m = problem.mission; uav = problem.uav
    graph = list(supports) + [nb + t for t in range(N)]          # routing node -> library node
    rates = problem.communication_rate_Mbps
    manager = pywrapcp.RoutingIndexManager(len(graph), K, list(range(K)), list(range(K)))
    routing = pywrapcp.RoutingModel(manager)

    def lib(i):
        return graph[manager.IndexToNode(i)]

    def is_task(i):
        return manager.IndexToNode(i) >= K

    def arc_energy(i, j):
        e = E[lib(i), lib(j)] + (m.inspection_energy_J if is_task(i) else 0.0)
        return int(round(e))

    def arc_time(i, j):
        return int(round(T[lib(i), lib(j)] + (m.inspection_time_s if is_task(i) else 0.0)))

    e_cb = routing.RegisterTransitCallback(arc_energy)
    t_cb = routing.RegisterTransitCallback(arc_time)
    routing.SetArcCostEvaluatorOfAllVehicles(e_cb)
    count_cb = routing.RegisterUnaryTransitCallback(lambda i: 1 if is_task(i) else 0)
    routing.AddDimensionWithVehicleCapacity(count_cb, 0, [Q] * K, True, "Count")
    routing.AddDimension(e_cb, 0, 10 ** 9, True, "Energy")
    routing.AddDimension(t_cb, 0, 10 ** 7, True, "Time")
    energy = routing.GetDimensionOrDie("Energy"); duration = routing.GetDimensionOrDie("Time")
    for v in range(K):
        end = routing.End(v)
        energy.SetCumulVarSoftUpperBound(end, int(uav.usable_energy_J), PENALTY_PER_J)
        duration.SetCumulVarSoftUpperBound(end, int(m.max_sortie_time_s), PENALTY_PER_S)
    if rates is not None:                                    # forbid inadmissible task uplinks
        for t in range(N):
            index = manager.NodeToIndex(K + t)
            allowed = [v for v, b in enumerate(supports) if rates[b, t] + 1e-12 >= m.min_uplink_rate_Mbps]
            if allowed and len(allowed) < K:
                routing.VehicleVar(index).SetValues(allowed + [-1])
    params = pywrapcp.DefaultRoutingSearchParameters()
    params.first_solution_strategy = routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
    params.local_search_metaheuristic = routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
    params.time_limit.FromMilliseconds(max(1000, int(1000 * time_limit_s)))
    path = "cold"
    solution = None
    if initial_routes is not None:
        start = routing.ReadAssignmentFromRoutes(
            [[manager.NodeToIndex(K + t) for t in r] for r in initial_routes], True)
        if start is not None:
            path = "warm"
            solution = routing.SolveFromAssignmentWithParameters(start, params)
    if solution is None and path == "cold":
        solution = routing.SolveWithParameters(params)
    if solution is None:
        if initial_routes is None:
            raise RuntimeError("OR-Tools found no routing solution")
        return [list(r) for r in initial_routes], path + "-no-improvement"
    routes = []
    for v in range(K):
        i = routing.Start(v); r = []
        while not routing.IsEnd(i):
            node = manager.IndexToNode(i)
            if node >= K:
                r.append(node - K)
            i = solution.Value(routing.NextVar(i))
        routes.append(r)
    return routes, path


def ortools_two_stage(problem, population_size=30, evaluation_budget=None, seed=1, *, time_limit_s: float,
                      name="OR-Tools two-stage"):
    """Signature mirrors the other methods; only ``time_limit_s`` is used.

    Stage 1 (MILP) returns the support points and a feasible allocation that seeds
    stage 2.  If the MILP finds no connected solution within its share of the time,
    the best grounded constructive plan (the initial plan every other method starts
    from) seeds stage 2 instead.  If OR-Tools does not return an improved plan, the
    seed plan is returned.  ``operator_attempts`` records which path was taken."""
    t0 = time.perf_counter()
    path = {}
    try:
        supports, alloc = select_supports(problem, time_limit_s=max(2.0, 0.1 * time_limit_s))
        init = [_nearest_neighbour(problem, b, alloc[b]) for b in supports]
        path["stage1_milp"] = 1
    except Exception:  # noqa: BLE001 - documented fallback
        from discrete_meo import evaluate_state as ev, grounded_initial_population, quality_key
        pop = grounded_initial_population(problem, np.random.default_rng(seed), population_size)
        best = min(pop, key=lambda st: quality_key(problem, ev(problem, st)))
        supports, init = list(best.bases), [list(r) for r in best.routes]
        path["stage1_fallback_grounded"] = 1
    left = max(1.0, time_limit_s - (time.perf_counter() - t0))
    routes, p2 = route_with_ortools(problem, supports, left, seed, initial_routes=init)
    path[f"stage2_{p2}"] = 1
    state = canonical_state(routes, supports)
    sol = evaluate_state(problem, state)
    return DiscreteResult(name=name, best_state=state, best_solution=sol, history=np.asarray([sol.objective]),
                          feasible_history=np.asarray([]), evaluations=1, operator_attempts=path,
                          operator_successes={}, vnd_evaluations=0)


if __name__ == "__main__":
    import contextlib
    import io
    import sys
    if "--selftest" in sys.argv:
        from scaled_instances import build_scaled_problem
        ok = True
        for site, n, limit in (("bear_creek", 96, 2.0), ("locust_ridge", 52, 2.0), ("bear_creek", 96, 15.0)):
            with contextlib.redirect_stdout(io.StringIO()):
                _, _, _, p, _ = build_scaled_problem(n, 0, site_key=site)
            r = ortools_two_stage(p, time_limit_s=limit)
            s = r.best_solution
            sizes = sorted({len(x) for x in s.assignments})
            print({"site": site, "N": n, "time_limit_s": limit, "objective": round(s.objective, 4),
                   "feasible": s.feasible, "route_sizes": sizes, "path": r.operator_attempts})
            ok &= sizes == [n // p.mission.min_uavs]
        print("OR-Tools self-test", "PASSED" if ok else "FAILED")
        sys.exit(0 if ok else 1)
