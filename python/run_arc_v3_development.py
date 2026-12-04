#!/usr/bin/env python3
"""Development-only mechanism study for ARC-MEO v3.

Only Bear Creek layouts are used by this declared development script. Locust
Ridge is handled by the separate cross-site script. The manuscript should call
that site an independent holdout only when the authors can document the full
experiment chronology.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import time

import numpy as np
import pandas as pd
from scipy.stats import rankdata

from discrete_meo import (
    alns,
    arc_meo_v3,
    arc_meo_v3_experimental,
    memetic_ga_vnd,
)
from scaled_instances import BUDGET_BY_TASK_COUNT, build_scaled_problem
from experiment_paths import OUTPUT_ROOT


OUT = OUTPUT_ROOT / "development"


def algorithms():
    return {
        "ALNS": lambda problem, population, budget, seed: alns(
            problem,
            population,
            budget,
            seed,
            name="ALNS",
        ),
        "Memetic-GA-VND": lambda problem, population, budget, seed: (
            memetic_ga_vnd(
                problem,
                population,
                budget,
                seed,
                name="Memetic-GA-VND",
            )
        ),
        "Memetic-GA-VND-Grounded": (
            lambda problem, population, budget, seed: memetic_ga_vnd(
                problem,
                population,
                budget,
                seed,
                name="Memetic-GA-VND-Grounded",
                grounded_initialization=True,
            )
        ),
        "ARC-NoCurrent": lambda problem, population, budget, seed: (
            arc_meo_v3(
                problem,
                population,
                budget,
                seed,
                current_guidance=False,
                name="ARC-NoCurrent",
            )
        ),
        "ARC-NoThermal": lambda problem, population, budget, seed: (
            arc_meo_v3(
                problem,
                population,
                budget,
                seed,
                thermal_perturbation=False,
                name="ARC-NoThermal",
            )
        ),
        "ARC-NoGrounding": lambda problem, population, budget, seed: (
            arc_meo_v3(
                problem,
                population,
                budget,
                seed,
                grounded_initialization=False,
                name="ARC-NoGrounding",
            )
        ),
        "ARC-Experimental": lambda problem, population, budget, seed: (
            arc_meo_v3_experimental(
                problem,
                population,
                budget,
                seed,
                use_current_rewire=False,
                name="ARC-Experimental",
            )
        ),
        "ARC-MEO": lambda problem, population, budget, seed: arc_meo_v3(
            problem,
            population,
            budget,
            seed,
            name="ARC-MEO",
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=int, default=10)
    parser.add_argument(
        "--task-counts",
        default="12,48,96",
        help="Comma-separated Bear Creek task counts",
    )
    parser.add_argument(
        "--variants",
        default="0,1,2",
        help="Comma-separated development layout variants",
    )
    parser.add_argument("--population", type=int, default=30)
    parser.add_argument("--budget-factor", type=float, default=1.0)
    parser.add_argument("--tag", default="full")
    arguments = parser.parse_args()

    task_counts = [
        int(value)
        for value in arguments.task_counts.split(",")
        if value.strip()
    ]
    variants = [
        int(value)
        for value in arguments.variants.split(",")
        if value.strip()
    ]
    methods = algorithms()
    OUT.mkdir(parents=True, exist_ok=True)
    checkpoint = OUT / f"development_{arguments.tag}_runs.csv"
    completed: set[tuple] = set()
    rows: list[dict] = []
    if checkpoint.exists():
        previous = pd.read_csv(checkpoint)
        rows = previous.to_dict("records")
        completed = {
            (
                int(row["task_count"]),
                int(row["layout_variant"]),
                int(row["run"]),
                str(row["algorithm"]),
            )
            for row in rows
        }

    for task_count in task_counts:
        selected_variants = [0] if task_count == 12 else variants
        for variant in selected_variants:
            _, _, _, problem, _ = build_scaled_problem(
                task_count,
                variant,
                site_key="bear_creek",
            )
            budget = max(
                arguments.population,
                int(
                    BUDGET_BY_TASK_COUNT[task_count]
                    * arguments.budget_factor
                ),
            )
            for run in range(1, arguments.runs + 1):
                seed = 710_000 + task_count * 100 + variant * 20 + run
                for name, method in methods.items():
                    key = (task_count, variant, run, name)
                    if key in completed:
                        continue
                    start = time.perf_counter()
                    result = method(
                        problem,
                        arguments.population,
                        budget,
                        seed,
                    )
                    elapsed = time.perf_counter() - start
                    if result.evaluations != budget:
                        raise RuntimeError(
                            f"{name} used {result.evaluations}, expected {budget}"
                        )
                    solution = result.best_solution
                    rows.append(
                        {
                            "site": "bear_creek",
                            "task_count": task_count,
                            "layout_variant": variant,
                            "run": run,
                            "seed": seed,
                            "algorithm": name,
                            "objective": solution.objective,
                            "feasible": int(solution.feasible),
                            "total_energy_kJ": solution.total_energy_J / 1000.0,
                            "makespan_min": solution.makespan_s / 60.0,
                            "balance_cv": solution.balance_cv,
                            "runtime_s": elapsed,
                            "evaluations": result.evaluations,
                            "vnd_evaluations": result.vnd_evaluations,
                        }
                    )
                    pd.DataFrame(rows).to_csv(checkpoint, index=False)
                    print(
                        f"N={task_count:3d} v={variant} r={run:02d} "
                        f"{name:21s} J={solution.objective:.6f} "
                        f"f={int(solution.feasible)} t={elapsed:.2f}s",
                        flush=True,
                    )

    frame = pd.DataFrame(rows)
    block_columns = ["task_count", "layout_variant", "run"]
    frame["rank"] = frame.groupby(block_columns)["objective"].transform(
        lambda values: rankdata(values, method="average")
    )
    summary = (
        frame.groupby(["task_count", "algorithm"])
        .agg(
            runs=("objective", "size"),
            objective_mean=("objective", "mean"),
            objective_std=("objective", "std"),
            mean_rank=("rank", "mean"),
            feasible_rate=("feasible", "mean"),
            runtime_mean_s=("runtime_s", "mean"),
            vnd_evaluations_mean=("vnd_evaluations", "mean"),
        )
        .reset_index()
    )
    overall = (
        frame.groupby("algorithm")
        .agg(
            objective_blocks=("objective", "size"),
            mean_rank=("rank", "mean"),
            feasible_rate=("feasible", "mean"),
            runtime_mean_s=("runtime_s", "mean"),
        )
        .sort_values("mean_rank")
        .reset_index()
    )
    summary.to_csv(
        OUT / f"development_{arguments.tag}_summary.csv",
        index=False,
    )
    overall.to_csv(
        OUT / f"development_{arguments.tag}_overall_ranks.csv",
        index=False,
    )
    manifest = {
        "role": "development only; not external evidence",
        "site": "bear_creek",
        "task_counts": task_counts,
        "layout_variants": variants,
        "runs": arguments.runs,
        "population": arguments.population,
        "budget_factor": arguments.budget_factor,
        "algorithms": list(methods),
    }
    (OUT / f"development_{arguments.tag}_manifest.json").write_text(
        json.dumps(manifest, indent=2),
        encoding="utf-8",
    )
    print(overall.to_string(index=False))


if __name__ == "__main__":
    main()
