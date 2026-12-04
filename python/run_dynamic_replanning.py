#!/usr/bin/env python3
"""Event-triggered rolling replanning on the real Locust Ridge GIS site."""

from __future__ import annotations

from dataclasses import replace
import json
import time

import numpy as np
import pandas as pd

from discrete_meo import (
    alns,
    arc_meo_v3,
    memetic_ga_vnd,
)
from scaled_instances import build_scaled_problem
from experiment_paths import OUTPUT_ROOT
from windfarm_model import JointMissionProblem


OUT = OUTPUT_ROOT / "dynamic_replanning"
ALGORITHMS = ("ALNS", "Grounded-Memetic-GA-VND", "ARC-MEO")
EVENTS = (
    "Nominal",
    "RF Shadow",
    "Two-Base Outage",
    "Data Surge",
    "Combined Disturbance",
    "Recovery",
)


def event_problem(event: str):
    scene, library, communication, nominal, metadata = build_scaled_problem(
        104,
        2,
        site_key="locust_ridge",
    )
    mission = nominal.mission
    rates = communication.task_rate_Mbps.copy()
    unavailable: tuple[int, ...] = ()
    affected = scene.turbine_xy[:, 0] > np.median(scene.turbine_xy[:, 0])
    if event == "RF Shadow":
        rates[:, affected] *= 0.62
    elif event == "Two-Base Outage":
        unavailable = (1, 6)
    elif event == "Data Surge":
        mission = replace(mission, task_data_MB=80.0)
    elif event == "Combined Disturbance":
        rates[:, affected] *= 0.68
        unavailable = (1, 6)
        mission = replace(mission, task_data_MB=60.0)
    elif event not in ("Nominal", "Recovery"):
        raise ValueError(event)
    problem = JointMissionProblem(
        scene,
        library,
        nominal.uav,
        mission,
        unavailable_bases=unavailable,
        communication_rate_Mbps=rates,
        base_link_available=communication.base_link_available,
    )
    return problem, {
        **metadata,
        "event": event,
        "unavailable_bases": list(unavailable),
        "rf_affected_tasks": int(np.sum(affected))
        if event in ("RF Shadow", "Combined Disturbance")
        else 0,
        "task_data_MB": mission.task_data_MB,
    }


def solve(name, problem, budget, seed):
    if name == "ALNS":
        return alns(problem, 30, budget, seed, name=name)
    if name == "Grounded-Memetic-GA-VND":
        return memetic_ga_vnd(
            problem,
            30,
            budget,
            seed,
            name=name,
            grounded_initialization=True,
        )
    return arc_meo_v3(problem, 30, budget, seed, name=name)


def assignment_vector(state, task_count):
    assignment = np.empty(task_count, dtype=int)
    for route_index, route in enumerate(state.routes):
        assignment[np.asarray(route, dtype=int)] = route_index
    return assignment


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    plans: dict[tuple[int, str], object] = {}
    metadata = []
    budget = 5_200
    for event_index, event in enumerate(EVENTS):
        problem, details = event_problem(event)
        # The scaled-instance metadata records the full external-validation
        # budget (100*N).  Dynamic replanning intentionally uses half of that
        # budget, so overwrite the inherited field to keep the protocol
        # self-consistent.
        details["objective_evaluation_budget"] = budget
        metadata.append(details)
        for run in range(1, 11):
            seed = 930_000 + run
            for algorithm in ALGORITHMS:
                start = time.perf_counter()
                result = solve(algorithm, problem, budget, seed)
                elapsed = time.perf_counter() - start
                solution = result.best_solution
                previous = plans.get((run, algorithm))
                if previous is None:
                    task_churn = 0.0
                    base_churn = 0
                else:
                    task_churn = float(
                        np.mean(
                            assignment_vector(previous, problem.n_tasks)
                            != assignment_vector(
                                result.best_state,
                                problem.n_tasks,
                            )
                        )
                    )
                    base_churn = len(
                        set(previous.bases) ^ set(result.best_state.bases)
                    )
                plans[(run, algorithm)] = result.best_state
                rows.append(
                    {
                        "event_index": event_index,
                        "event": event,
                        "run": run,
                        "seed": seed,
                        "algorithm": algorithm,
                        "objective": solution.objective,
                        "feasible": int(solution.feasible),
                        "energy_kJ": solution.total_energy_J / 1000.0,
                        "makespan_min": solution.makespan_s / 60.0,
                        "mean_uplink_rate_Mbps": (
                            solution.mean_uplink_rate_Mbps
                        ),
                        "replanning_time_s": elapsed,
                        "task_assignment_churn": task_churn,
                        "base_set_churn": base_churn,
                        "evaluations": result.evaluations,
                    }
                )
                print(
                    f"dynamic e={event_index} {event:20s} r={run:02d} "
                    f"{algorithm:24s} J={solution.objective:.6f} "
                    f"f={int(solution.feasible)} t={elapsed:.2f}s",
                    flush=True,
                )
    frame = pd.DataFrame(rows)
    frame.to_csv(OUT / "dynamic_replanning_runs.csv", index=False)
    nominal = (
        frame.loc[frame.event == "Nominal"]
        .set_index(["run", "algorithm"])["objective"]
    )
    frame["objective_degradation_pct"] = [
        100.0
        * (
            row.objective
            - nominal.loc[(row.run, row.algorithm)]
        )
        / abs(nominal.loc[(row.run, row.algorithm)])
        for row in frame.itertuples()
    ]
    frame.to_csv(OUT / "dynamic_replanning_runs.csv", index=False)
    summary = (
        frame.groupby(["event_index", "event", "algorithm"], sort=False)
        .agg(
            runs=("objective", "size"),
            objective_mean=("objective", "mean"),
            objective_std=("objective", "std"),
            feasible_rate=("feasible", "mean"),
            degradation_mean_pct=("objective_degradation_pct", "mean"),
            replanning_mean_s=("replanning_time_s", "mean"),
            task_churn_mean=("task_assignment_churn", "mean"),
            base_churn_mean=("base_set_churn", "mean"),
        )
        .reset_index()
    )
    summary.to_csv(OUT / "dynamic_replanning_summary.csv", index=False)
    (OUT / "dynamic_protocol.json").write_text(
        json.dumps(
            {
                "site": "Locust Ridge, Pennsylvania",
                "tasks": 104,
                "uavs": 8,
                "events": list(EVENTS),
                "runs_per_event": 10,
                "algorithms": list(ALGORITHMS),
                "objective_evaluation_budget": budget,
                "replanning": (
                    "event-triggered rolling re-optimization from scratch; "
                    "successive plan churn is measured but warm starts are "
                    "not used"
                ),
                "metadata": metadata,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(summary.to_string(index=False))


if __name__ == "__main__":
    main()
