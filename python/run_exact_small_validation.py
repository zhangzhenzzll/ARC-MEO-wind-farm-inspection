#!/usr/bin/env python3
"""Exact small-instance validation on real Bear Creek and Locust Ridge data."""

from __future__ import annotations

from dataclasses import replace
import itertools
import math
import json
import time

import numpy as np
import pandas as pd

from communication_model import build_communication_library
from scaled_instances import expand_viewpoint_scene, expand_energy_library
from arc_meo_v4 import arc_meo_v4
from discrete_meo import (
    alns,
    arc_meo_v3,
    canonical_state,
    discrete_ga,
    evaluate_state,
    memetic_ga_vnd,
)
from experiment_paths import OUTPUT_ROOT
from windfarm_model import (
    ROOT,
    EnergyLibrary,
    JointMissionProblem,
    MissionParameters,
    UAVParameters,
    build_energy_library,
    load_scene,
)


OUT = OUTPUT_ROOT / "exact_validation"


def exact_problem(site_key: str, instance: int, attempt: int = 0) -> JointMissionProblem:
    # attempt 0 reproduces the original draw; later attempts are used only when
    # the exhaustive optimum of the drawn instance is infeasible (see feasible_exact_problem)
    rng = np.random.default_rng(33_000 + instance + 1_000 * attempt)
    mission = MissionParameters(candidate_count=6)
    data_directory = ROOT / "data" / "sites" / site_key
    scene = load_scene(mission, data_directory=data_directory)
    uav = UAVParameters()
    library = build_energy_library(
        scene,
        uav,
        mission,
        wind_speed_mps=5.0,
        wind_from_deg=270.0,
        keep_paths=False,
        cache_tag=f"{site_key}_exact_c6",
    )
    tasks = np.sort(rng.choice(len(scene.turbine_ids), size=8, replace=False))
    bases = np.sort(rng.choice(len(scene.candidate_ids), size=4, replace=False))
    old_nodes = np.concatenate((bases, len(scene.candidate_ids) + tasks))
    scene = replace(
        scene,
        turbine_ids=[scene.turbine_ids[index] for index in tasks],
        turbine_lonlat=scene.turbine_lonlat[tasks],
        turbine_xy=scene.turbine_xy[tasks],
        turbine_elevation_m=scene.turbine_elevation_m[tasks],
        turbine_attributes=[scene.turbine_attributes[index] for index in tasks],
        candidate_ids=[scene.candidate_ids[index] for index in bases],
        candidate_lonlat=scene.candidate_lonlat[bases],
        candidate_xy=scene.candidate_xy[bases],
        candidate_elevation_m=scene.candidate_elevation_m[bases],
        candidate_slope_deg=scene.candidate_slope_deg[bases],
        candidate_road_id=[scene.candidate_road_id[index] for index in bases],
    )
    library = EnergyLibrary(
        energy_J=library.energy_J[np.ix_(old_nodes, old_nodes)],
        distance_m=library.distance_m[np.ix_(old_nodes, old_nodes)],
        time_s=library.time_s[np.ix_(old_nodes, old_nodes)],
        paths={},
        node_ids=scene.candidate_ids + scene.turbine_ids,
        node_xy=np.vstack((scene.candidate_xy, scene.turbine_xy)),
        node_elevation_m=np.concatenate(
            (
                scene.candidate_elevation_m,
                scene.turbine_elevation_m
                + np.asarray(
                    [float(item["t_hh"]) for item in scene.turbine_attributes]
                ),
            )
        ),
        wind_speed_mps=5.0,
        wind_from_deg=270.0,
    )
    # Evaluator v2: a task is one safe inspection viewpoint of the selected
    # turbine (not the hub centre), reached without crossing the rotor disk.
    physical_scene, physical_library = scene, library
    scene, parents, offsets = expand_viewpoint_scene(physical_scene, views_per_turbine=1)
    library = expand_energy_library(physical_scene, physical_library, scene, parents, offsets)
    communication = build_communication_library(scene)
    exact_mission = MissionParameters(
        inspection_time_s=30.0,
        inspection_power_W=610.0,
        max_sortie_time_s=1_800.0,
        min_uavs=2,
        max_uavs=2,
        candidate_count=4,
        wind_speed_mps=5.0,
        wind_from_deg=270.0,
        max_tasks_per_uav=4,
        unique_base_per_uav=True,
        # Communication feasibility is validated in the full external and
        # dynamic tests.  The exact benchmark isolates combinatorial solution
        # quality, so every selected real task remains admissible here.
        min_uplink_rate_Mbps=0.0,
        task_data_MB=20.0,
    )
    return JointMissionProblem(
        scene,
        library,
        uav,
        exact_mission,
        communication_rate_Mbps=communication.task_rate_Mbps,
        # The exact test isolates assignment/routing/base quality.  A complete
        # four-terminal support backbone avoids a degenerate one-pair
        # connectivity graph that would leave too few distinct initial states
        # for population algorithms on this deliberately tiny instance.
        base_link_available=np.ones((4, 4), dtype=bool),
    )


def feasible_exact_problem(site_key: str, instance: int, max_attempts: int = 20):
    """Pre-specified rule (revision): redraw with a deterministic sub-seed until the
    exhaustive optimum is feasible, so that every benchmark instance can be solved
    feasibly.  Returns (problem, optimum_state, optimum_solution, states_checked, attempt)."""
    for attempt in range(max_attempts):
        problem = exact_problem(site_key, instance, attempt)
        state, solution, checked = exact_solve(problem)
        if solution.feasible:
            return problem, state, solution, checked, attempt
    raise RuntimeError(f"no feasible instance for {site_key} #{instance}")


def _route_tables(problem, base, subset):
    """Energy and time of every visit order of ``subset`` from ``base`` (as in decode)."""
    orders = list(itertools.permutations(subset))
    lib, nb, m = problem.library, problem.n_bases, problem.mission
    seq = np.asarray([[base] + [nb + t for t in o] + [base] for o in orders])
    flight_e = lib.energy_J[seq[:, :-1], seq[:, 1:]].sum(axis=1)
    flight_t = lib.time_s[seq[:, :-1], seq[:, 1:]].sum(axis=1)
    overrun = 0.0
    if problem.communication_rate_Mbps is not None and m.task_data_MB > 0:
        up = 8.0 * m.task_data_MB / np.maximum(problem.communication_rate_Mbps[base, list(subset)], 1e-6)
        overrun = float(np.sum(np.maximum(up - m.inspection_time_s, 0.0)))
    energy = flight_e + len(subset) * m.inspection_energy_J + overrun * m.inspection_power_W
    time_s = flight_t + len(subset) * m.inspection_time_s + overrun
    return orders, energy, time_s


def exact_solve(problem: JointMissionProblem):
    """Exhaustive optimum over ordered base pairs, balanced partitions and all
    visit orders of both routes, scored with the complete objective.

    Revision: the previous version fixed each route to its minimum-energy order,
    which ignores the makespan and balance terms.  Here all 24 x 24 order pairs
    are scored; the vectorised score is cross-checked against the full decoder.
    """
    tasks = tuple(range(problem.n_tasks))
    uav, m = problem.uav, problem.mission
    cache = {}
    best = (math.inf, None)
    checked = 0
    for b1, b2 in itertools.permutations(range(problem.n_bases), 2):
        for first in itertools.combinations(tasks, 4):
            second = tuple(t for t in tasks if t not in set(first))
            o1, e1, t1 = cache.setdefault((b1, first), _route_tables(problem, b1, first))
            o2, e2, t2 = cache.setdefault((b2, second), _route_tables(problem, b2, second))
            # order-independent part from one decode (capacity, bases, links, uplink count/time)
            ref = evaluate_state(problem, canonical_state([list(o1[0]), list(o2[0])], [b1, b2]))
            E1, E2 = e1[:, None], e2[None, :]
            T1, T2 = t1[:, None], t2[None, :]
            viol_et = (np.maximum(E1 - uav.usable_energy_J, 0) + np.maximum(E2 - uav.usable_energy_J, 0)) / uav.usable_energy_J \
                + (np.maximum(T1 - m.max_sortie_time_s, 0) + np.maximum(T2 - m.max_sortie_time_s, 0)) / m.max_sortie_time_s
            other_viol = (ref.capacity_violation + ref.duplicate_base_violation
                          + max(0, ref.communication_components - 1) + ref.uplink_violation_count)
            mean = (E1 + E2) / 2.0
            cv = (np.abs(E1 - E2) / 2.0) / np.maximum(mean, 1e-9)
            score = (1000.0 * (viol_et + other_viol) + 7.5 * 2 + 0.35 * len({b1, b2}) + (E1 + E2) / 1e6
                     + 0.55 * np.maximum(T1, T2) / 1800.0 + 0.65 * cv + 0.08 * ref.total_upload_time_s / 60.0)
            k = np.unravel_index(int(np.argmin(score)), score.shape)
            checked += score.size
            if score[k] < best[0] - 1e-12:
                best = (float(score[k]), (b1, b2, o1[k[0]], o2[k[1]]))
    b1, b2, r1, r2 = best[1]
    state = canonical_state([list(r1), list(r2)], [b1, b2])
    solution = evaluate_state(problem, state)
    if abs(solution.objective - best[0]) > 1e-7:
        raise RuntimeError(f"vectorised score {best[0]} != decoder {solution.objective}")
    return state, solution, checked


def run_algorithm(name, problem, budget, seed):
    # With four bases and two UAVs there are only six unordered constructive
    # base sets.  Population 20 keeps the constructive uniqueness quota at
    # five, then fills the remainder with randomized states.
    population = 20
    if name == "DGA":
        return discrete_ga(problem, population, budget, seed, name=name)
    if name == "ALNS":
        return alns(problem, population, budget, seed, name=name)
    if name == "Grounded-Memetic-GA-VND":
        return memetic_ga_vnd(
            problem,
            population,
            budget,
            seed,
            name=name,
            grounded_initialization=True,
        )
    # Revision: the frozen ARC-MEO v4 has a single branch for every N (no compact branch).
    return arc_meo_v4(problem, population, budget, seed, name=name)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    algorithms = ("DGA", "ALNS", "Grounded-Memetic-GA-VND", "ARC-MEO")
    budget = 2_000
    for site_key in ("bear_creek", "locust_ridge"):
        for instance in range(1, 11):
            start = time.perf_counter()
            problem, _, optimum, states_checked, attempt = feasible_exact_problem(site_key, instance)
            exact_time = time.perf_counter() - start
            rows.append(
                {
                    "site": site_key,
                    "instance": instance,
                    "algorithm": "Exact enumeration",
                    "objective": optimum.objective,
                    "gap_pct": 0.0,
                    "feasible": int(optimum.feasible),
                    "runtime_s": exact_time,
                    "evaluations": states_checked,
                    "instance_draw_attempt": attempt,
                }
            )
            seed = 390_000 + instance
            for name in algorithms:
                start = time.perf_counter()
                result = run_algorithm(name, problem, budget, seed)
                elapsed = time.perf_counter() - start
                solution = result.best_solution
                gap = (
                    100.0
                    * (solution.objective - optimum.objective)
                    / abs(optimum.objective)
                )
                rows.append(
                    {
                        "site": site_key,
                        "instance": instance,
                        "algorithm": name,
                        "objective": solution.objective,
                        "gap_pct": gap,
                        "feasible": int(solution.feasible),
                        "runtime_s": elapsed,
                        "evaluations": result.evaluations,
                        "instance_draw_attempt": attempt,
                    }
                )
            print(
                f"exact {site_key} instance={instance:02d} "
                f"J*={optimum.objective:.6f} states={states_checked}",
                flush=True,
            )
    frame = pd.DataFrame(rows)
    frame.to_csv(OUT / "exact_small_runs.csv", index=False)
    summary = (
        frame.groupby("algorithm")
        .agg(
            instances=("gap_pct", "size"),
            mean_gap_pct=("gap_pct", "mean"),
            median_gap_pct=("gap_pct", "median"),
            max_gap_pct=("gap_pct", "max"),
            optimal_hits=("gap_pct", lambda values: int(np.sum(values < 1e-9))),
            feasible_rate=("feasible", "mean"),
            runtime_mean_s=("runtime_s", "mean"),
        )
        .reset_index()
    )
    summary.to_csv(OUT / "exact_small_summary.csv", index=False)
    (OUT / "exact_protocol.json").write_text(
        json.dumps(
            {
                "sites": ["Bear Creek", "Locust Ridge"],
                "instances_per_site": 10,
                "tasks": 8,
                "uavs": 2,
                "candidate_bases": 4,
                "exact_method": (
                    "complete enumeration of ordered base pairs and "
                    "capacity-balanced task partitions, with exact route "
                    "permutation minimization"
                ),
                "heuristic_budget": budget,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(summary.to_string(index=False))


if __name__ == "__main__":
    main()
