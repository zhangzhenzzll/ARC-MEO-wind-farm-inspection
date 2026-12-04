#!/usr/bin/env python3
"""Record true best-so-far histories at common full-evaluation checkpoints.

The frozen source is not edited.  A transparent runtime hook wraps the common
mission evaluator, records the feasibility-first incumbent after every charged
objective call, and is removed immediately after each optimizer terminates.
The hook consumes no random numbers and does not alter candidate solutions.
"""

from __future__ import annotations

import argparse
import json
import time

import numpy as np
import pandas as pd
from scipy.stats import rankdata

import discrete_meo as dm
from experiment_paths import OUTPUT_ROOT
from run_external_validation import methods, verify_freeze
from scaled_instances import BUDGET_BY_TASK_COUNT, build_scaled_problem


OUT = OUTPUT_ROOT / "convergence"


class EvaluationRecorder:
    """Side-effect-free recorder around the frozen full evaluator."""

    def __init__(self, original):
        self.original = original
        self.best_solution = None
        self.objective_history: list[float] = []
        self.feasible_history: list[int] = []

    def __call__(self, problem, state):
        solution = self.original(problem, state)
        if (
            self.best_solution is None
            or dm.is_better(problem, solution, self.best_solution)
        ):
            self.best_solution = solution
        self.objective_history.append(float(self.best_solution.objective))
        self.feasible_history.append(int(self.best_solution.feasible))
        return solution


def traced_solve(method, problem, population, budget, seed):
    original = dm.evaluate_state
    recorder = EvaluationRecorder(original)
    dm.evaluate_state = recorder
    try:
        result = method(problem, population, budget, seed)
    finally:
        dm.evaluate_state = original
    if result.evaluations != budget:
        raise RuntimeError(
            f"{result.name} used {result.evaluations}; expected {budget}"
        )
    if len(recorder.objective_history) != budget:
        raise RuntimeError(
            f"{result.name} recorder captured {len(recorder.objective_history)} "
            f"full evaluations; expected {budget}"
        )
    if not np.isclose(
        recorder.objective_history[-1],
        result.best_solution.objective,
        rtol=0.0,
        atol=1e-10,
    ):
        raise RuntimeError(f"{result.name} trace endpoint differs from its result")
    return result, recorder


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--task-count", type=int, default=104)
    parser.add_argument("--variants", default="0,1,2")
    parser.add_argument("--runs", type=int, default=10)
    parser.add_argument("--population", type=int, default=30)
    parser.add_argument("--checkpoints", type=int, default=201)
    arguments = parser.parse_args()

    freeze = verify_freeze()
    task_count = arguments.task_count
    variants = [int(value) for value in arguments.variants.split(",")]
    budget = BUDGET_BY_TASK_COUNT[task_count]
    checkpoint_evaluations = np.unique(
        np.linspace(1, budget, arguments.checkpoints, dtype=int)
    )
    algorithms = methods()
    OUT.mkdir(parents=True, exist_ok=True)
    trace_file = OUT / "convergence_trace_runs.csv"
    final_file = OUT / "convergence_final_runs.csv"
    protocol_file = OUT / "convergence_protocol.json"
    if trace_file.exists() and final_file.exists() and protocol_file.exists():
        prior_trace = pd.read_csv(trace_file)
        prior_final = pd.read_csv(final_file)
        expected_final = len(variants) * arguments.runs * len(algorithms)
        expected_trace = expected_final * len(checkpoint_evaluations)
        if len(prior_trace) != expected_trace or len(prior_final) != expected_final:
            raise RuntimeError(
                "Existing convergence files are incomplete or use a different "
                "configuration; start a fresh author-run directory."
            )
        if (
            prior_trace.algorithm_sha256.nunique() != 1
            or prior_trace.algorithm_sha256.iloc[0]
            != freeze["discrete_meo_sha256"]
        ):
            raise RuntimeError("Existing convergence source hash mismatch")
        print(
            f"Convergence suite already complete ({expected_final} runs, "
            f"{expected_trace} trace rows); skipping.",
            flush=True,
        )
        return
    if trace_file.exists() or final_file.exists() or protocol_file.exists():
        raise RuntimeError(
            "Partial convergence output exists. Move it aside and rerun this "
            "phase; optimizer traces are committed atomically at phase end."
        )

    trace_rows: list[dict] = []
    final_rows: list[dict] = []
    for variant in variants:
        _, _, _, problem, metadata = build_scaled_problem(
            task_count,
            variant,
            site_key="locust_ridge",
        )
        for run in range(1, arguments.runs + 1):
            seed = 820_000 + task_count * 100 + variant * 20 + run
            for name, method in algorithms.items():
                start = time.perf_counter()
                result, recorder = traced_solve(
                    method,
                    problem,
                    arguments.population,
                    budget,
                    seed,
                )
                elapsed = time.perf_counter() - start
                solution = result.best_solution
                history = np.asarray(recorder.objective_history)
                feasible_history = np.asarray(recorder.feasible_history)
                for evaluation in checkpoint_evaluations:
                    index = int(evaluation) - 1
                    trace_rows.append(
                        {
                            "site": "locust_ridge",
                            "task_count": task_count,
                            "physical_turbines": metadata["physical_turbines"],
                            "layout_variant": variant,
                            "run": run,
                            "seed": seed,
                            "algorithm": name,
                            "evaluation": int(evaluation),
                            "evaluation_fraction": evaluation / budget,
                            "best_objective": history[index],
                            "incumbent_feasible": int(feasible_history[index]),
                            "full_budget": budget,
                            "algorithm_sha256": freeze["discrete_meo_sha256"],
                        }
                    )
                final_rows.append(
                    {
                        "site": "locust_ridge",
                        "task_count": task_count,
                        "layout_variant": variant,
                        "run": run,
                        "seed": seed,
                        "algorithm": name,
                        "objective": solution.objective,
                        "feasible": int(solution.feasible),
                        "runtime_with_trace_s": elapsed,
                        "evaluations": result.evaluations,
                        "algorithm_sha256": freeze["discrete_meo_sha256"],
                    }
                )
                print(
                    f"trace N={task_count} v={variant} r={run:02d} "
                    f"{name:24s} J={solution.objective:.6f} "
                    f"f={int(solution.feasible)} t={elapsed:.2f}s",
                    flush=True,
                )

    trace = pd.DataFrame(trace_rows)
    final = pd.DataFrame(final_rows)
    instance = ["layout_variant", "run"]
    final["observed_instance_best"] = final.groupby(instance)[
        "objective"
    ].transform("min")
    references = final.set_index(instance)["observed_instance_best"].to_dict()
    trace["observed_instance_best"] = [
        references[(row.layout_variant, row.run)]
        for row in trace.itertuples()
    ]
    trace["gap_to_observed_final_best_pct"] = 100.0 * (
        trace.best_objective - trace.observed_instance_best
    ) / np.maximum(np.abs(trace.observed_instance_best), 1e-12)
    trace["rank"] = trace.groupby(
        ["layout_variant", "run", "evaluation"]
    ).best_objective.transform(lambda values: rankdata(values, method="average"))
    trace.to_csv(trace_file, index=False)
    final.to_csv(final_file, index=False)

    summary = (
        trace.groupby(["task_count", "evaluation", "evaluation_fraction", "algorithm"])
        .agg(
            blocks=("best_objective", "size"),
            gap_median_pct=("gap_to_observed_final_best_pct", "median"),
            gap_q25_pct=(
                "gap_to_observed_final_best_pct",
                lambda values: values.quantile(0.25),
            ),
            gap_q75_pct=(
                "gap_to_observed_final_best_pct",
                lambda values: values.quantile(0.75),
            ),
            mean_rank=("rank", "mean"),
            feasible_incumbent_rate=("incumbent_feasible", "mean"),
        )
        .reset_index()
    )
    summary.to_csv(OUT / "convergence_trace_summary.csv", index=False)

    external_file = OUTPUT_ROOT / "external_validation" / "external_validation_runs.csv"
    consistency = {"checked_against_main_cross_site_rows": False}
    if external_file.exists():
        external = pd.read_csv(external_file)
        expected = external[external.task_count == task_count][
            ["layout_variant", "run", "seed", "algorithm", "objective", "feasible"]
        ]
        merged = final.merge(
            expected,
            on=["layout_variant", "run", "seed", "algorithm"],
            suffixes=("_trace", "_external"),
            validate="one_to_one",
        )
        maximum_difference = float(
            np.max(np.abs(merged.objective_trace - merged.objective_external))
        )
        if len(merged) != len(final) or maximum_difference > 1e-10:
            raise RuntimeError("Traced endpoints do not reproduce the main N=104 rows")
        consistency = {
            "checked_against_main_cross_site_rows": True,
            "matched_rows": len(merged),
            "maximum_absolute_objective_difference": maximum_difference,
            "feasibility_matches": bool(
                np.all(merged.feasible_trace == merged.feasible_external)
            ),
        }

    protocol = {
        "site": "Locust Ridge, Pennsylvania",
        "task_count": task_count,
        "layout_variants": variants,
        "paired_runs_per_layout": arguments.runs,
        "algorithms": list(algorithms),
        "population": arguments.population,
        "full_objective_evaluation_budget": budget,
        "stored_common_checkpoints": len(checkpoint_evaluations),
        "seed_rule": "820000 + task_count * 100 + layout_variant * 20 + run",
        "trace_method": (
            "runtime wrapper of the common frozen full evaluator; every charged "
            "evaluation recorded; wrapper consumes no random numbers and does "
            "not modify candidates or the frozen source file"
        ),
        "algorithm_sha256": freeze["discrete_meo_sha256"],
        "endpoint_consistency": consistency,
    }
    protocol_file.write_text(
        json.dumps(protocol, indent=2), encoding="utf-8"
    )
    print(summary.tail(15).to_string(index=False))


if __name__ == "__main__":
    main()
