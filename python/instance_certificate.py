"""Algorithm-independent infeasibility certificate for one mission instance (revision; S2 screening).

A plan needs K distinct available support points that (C1) form a connected support graph and
(C2) admit an assignment of every task to a selected support with uplink rate >= R_min and at most
Q = N/K tasks per support.  For every K-subset S of the available supports these two conditions are
checked exactly (graph search; maximum flow).  For the subsets that pass, two necessary resource
conditions are checked with lower bounds that hold for ANY routes (no triangle inequality assumed):
every node of a route cycle has exactly one incoming arc, so
    total energy >= sum_t min_{u in S u T, u != t} E[u, t] + sum_{b in S} min_t E[t, b]
                    + N * E_ins + sum_t min_{b in S, admissible} overrun(b, t) * P_ins
must not exceed K * E_max (C3), and the same bound with times must not exceed K * T_max (C4).
If no K-subset passes C1-C4 the instance is PROVEN INFEASIBLE.  Otherwise it is 'not proven'
(a feasible plan may or may not exist).  Nothing here uses an optimiser or a random number.
"""
from __future__ import annotations

import itertools
import math

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components, maximum_flow

MAX_SUBSETS = 300_000


def _connected(L, S):
    sub = L[np.ix_(S, S)].astype(int)
    n, _ = connected_components(csr_matrix(sub), directed=False)
    return n == 1


def _assignable(ok, S, Q):
    """Max flow source -> supports (cap Q) -> admissible tasks (cap 1) -> sink (cap 1)."""
    K, N = len(S), ok.shape[1]
    src, sink = 0, 1 + K + N
    rows, cols, caps = [], [], []
    for i, b in enumerate(S):
        rows.append(src); cols.append(1 + i); caps.append(Q)
        for t in np.flatnonzero(ok[b]):
            rows.append(1 + i); cols.append(1 + K + t); caps.append(1)
    for t in range(N):
        rows.append(1 + K + t); cols.append(sink); caps.append(1)
    g = csr_matrix((np.asarray(caps, np.int32), (rows, cols)), shape=(sink + 1, sink + 1))
    return maximum_flow(g, src, sink).flow_value == N


def certificate(problem) -> dict:
    m, u = problem.mission, problem.uav
    K, N, nb = m.min_uavs, problem.n_tasks, problem.n_bases
    Q = N // K
    avail = [b for b in range(nb) if b not in problem.unavailable_bases]
    R = problem.communication_rate_Mbps
    ok = np.ones((nb, N), bool) if R is None else (R + 1e-12 >= m.min_uplink_rate_Mbps)
    L = np.ones((nb, nb), bool) if problem.base_link_available is None else problem.base_link_available
    E, T = problem.library.energy_J, problem.library.time_s
    out = {"available_supports": len(avail), "K": K, "N": N, "Q": Q,
           "tasks_without_admissible_available_support": int((~ok[avail].any(axis=0)).sum())}
    if out["tasks_without_admissible_available_support"]:
        return {**out, "status": "proven infeasible", "reason": "task without admissible support"}
    total = math.comb(len(avail), K)
    out["subsets"] = total
    if total > MAX_SUBSETS:
        return {**out, "status": "not proven", "reason": f"too many subsets ({total})"}
    upload = np.zeros((nb, N))
    if R is not None and m.task_data_MB > 0:
        upload = np.maximum(8.0 * m.task_data_MB / np.maximum(R, 1e-6) - m.inspection_time_s, 0.0)
    tn = nb + np.arange(N)
    Ett, Ttt = E[np.ix_(tn, tn)].copy(), T[np.ix_(tn, tn)].copy()
    np.fill_diagonal(Ett, np.inf); np.fill_diagonal(Ttt, np.inf)
    in_tt_E, in_tt_T = Ett.min(axis=0), Ttt.min(axis=0)
    e_max, t_max = u.usable_energy_J, m.max_sortie_time_s
    counts = {"C1_disconnected": 0, "C2_unassignable": 0, "C3_energy_bound": 0, "C4_time_bound": 0}
    slack_E = slack_T = -math.inf
    passed = 0
    for S in itertools.combinations(avail, K):
        S = list(S)
        if not _connected(L, S):
            counts["C1_disconnected"] += 1; continue
        if not _assignable(ok, S, Q):
            counts["C2_unassignable"] += 1; continue
        inE = np.minimum(in_tt_E, E[np.ix_(S, tn)].min(axis=0))
        inT = np.minimum(in_tt_T, T[np.ix_(S, tn)].min(axis=0))
        retE = E[np.ix_(tn, S)].min(axis=0).sum(); retT = T[np.ix_(tn, S)].min(axis=0).sum()
        upl = np.where(ok[S], upload[S], np.inf).min(axis=0)
        lbE = inE.sum() + retE + N * m.inspection_time_s * m.inspection_power_W + (upl * m.inspection_power_W).sum()
        lbT = inT.sum() + retT + N * m.inspection_time_s + upl.sum()
        slack_E = max(slack_E, (K * e_max - lbE) / (K * e_max)); slack_T = max(slack_T, (K * t_max - lbT) / (K * t_max))
        if lbE > K * e_max:
            counts["C3_energy_bound"] += 1; continue
        if lbT > K * t_max:
            counts["C4_time_bound"] += 1; continue
        passed += 1
    out.update(counts)
    out["subsets_passing_all_conditions"] = passed
    out["best_energy_slack_of_bound"] = slack_E if slack_E > -math.inf else None
    out["best_time_slack_of_bound"] = slack_T if slack_T > -math.inf else None
    if passed == 0:
        main = max(counts, key=counts.get)
        return {**out, "status": "proven infeasible", "reason": f"no K-subset passes C1-C4 (most frequent: {main})"}
    return {**out, "status": "not proven", "reason": f"{passed} K-subsets pass the necessary conditions"}
