#!/usr/bin/env python3
"""Sixteen-UAV, 192-viewpoint stress test on the real Bear Creek site."""

from __future__ import annotations

import json
import time

import numpy as np
import pandas as pd
from scipy.stats import rankdata

from discrete_meo import alns, arc_meo_v3, memetic_ga_vnd
from scaled_instances import BUDGET_BY_TASK_COUNT, build_scaled_problem
from experiment_paths import OUTPUT_ROOT


OUT = OUTPUT_ROOT / "stress_16uav"


def solve(name, problem, seed):
    population = 30
    budget = BUDGET_BY_TASK_COUNT[192]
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
    return arc_meo_v3(problem, population, budget, seed, name=name)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    algorithms = ("ALNS", "Grounded-Memetic-GA-VND", "ARC-MEO")
    rows = []
    best_arc = None
    best_payload = None
    for variant in (0, 1):
        scene, _, _, problem, metadata = build_scaled_problem(
            192,
            variant,
            site_key="bear_creek",
        )
        for run in range(1, 6):
            seed = 980_000 + variant * 20 + run
            for algorithm in algorithms:
                start = time.perf_counter()
                result = solve(algorithm, problem, seed)
                elapsed = time.perf_counter() - start
                solution = result.best_solution
                rows.append(
                    {
                        "site": "bear_creek",
                        "task_count": 192,
                        "physical_turbines": metadata["physical_turbines"],
                        "viewpoints_per_turbine": metadata[
                            "views_per_turbine"
                        ],
                        "uav_count": solution.uav_count,
                        "candidate_bases": problem.n_bases,
                        "layout_variant": variant,
                        "run": run,
                        "seed": seed,
                        "algorithm": algorithm,
                        "objective": solution.objective,
                        "feasible": int(solution.feasible),
                        "energy_kJ": solution.total_energy_J / 1000.0,
                        "makespan_min": solution.makespan_s / 60.0,
                        "runtime_s": elapsed,
                        "evaluations": result.evaluations,
                    }
                )
                if (
                    algorithm == "ARC-MEO"
                    and (best_arc is None or solution.objective < best_arc)
                ):
                    best_arc = solution.objective
                    best_payload = {
                        "layout_variant": variant,
                        "run": run,
                        "seed": seed,
                        "objective": solution.objective,
                        "bases": list(result.best_state.bases),
                        "routes": [
                            list(route) for route in result.best_state.routes
                        ],
                        "route_energy_kJ": (
                            solution.route_energy_J / 1000.0
                        ).tolist(),
                        "route_time_min": (
                            solution.route_time_s / 60.0
                        ).tolist(),
                    }
                print(
                    f"stress v={variant} r={run:02d} {algorithm:24s} "
                    f"J={solution.objective:.6f} f={int(solution.feasible)} "
                    f"t={elapsed:.2f}s",
                    flush=True,
                )
    frame = pd.DataFrame(rows)
    frame["rank"] = frame.groupby(["layout_variant", "run"])[
        "objective"
    ].transform(lambda values: rankdata(values, method="average"))
    frame.to_csv(OUT / "stress_16uav_runs.csv", index=False)
    summary = (
        frame.groupby("algorithm")
        .agg(
            blocks=("objective", "size"),
            objective_mean=("objective", "mean"),
            objective_std=("objective", "std"),
            mean_rank=("rank", "mean"),
            feasible_rate=("feasible", "mean"),
            runtime_mean_s=("runtime_s", "mean"),
        )
        .sort_values("mean_rank")
        .reset_index()
    )
    summary.to_csv(OUT / "stress_16uav_summary.csv", index=False)
    (OUT / "best_arc_16uav.json").write_text(
        json.dumps(best_payload, indent=2),
        encoding="utf-8",
    )
    (OUT / "stress_protocol.json").write_text(
        json.dumps(
            {
                "site": "Bear Creek, Pennsylvania",
                "real_turbines": 12,
                "semi_synthetic_viewpoints": 192,
                "viewpoints_per_real_turbine": 16,
                "uavs": 16,
                "candidate_bases": 20,
                "layout_variants": [0, 1],
                "paired_runs_per_layout": 5,
                "algorithms": list(algorithms),
                "objective_evaluation_budget": BUDGET_BY_TASK_COUNT[192],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(summary.to_string(index=False))


if __name__ == "__main__":
    main()
