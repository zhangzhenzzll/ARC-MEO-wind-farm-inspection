#!/usr/bin/env python3
"""Short functional test; not manuscript evidence."""

from __future__ import annotations

import json
import time

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from experiment_paths import OUTPUT_ROOT
from run_external_validation import methods, verify_freeze
from scaled_instances import build_scaled_problem


def main() -> None:
    freeze = verify_freeze()
    out = OUTPUT_ROOT / "quick_smoke_test"
    out.mkdir(parents=True, exist_ok=True)
    _, _, _, problem, metadata = build_scaled_problem(
        52,
        0,
        site_key="locust_ridge",
    )
    budget = 300
    seed = 999_001
    rows = []
    selected = methods()
    for name in ("ALNS", "Grounded-Memetic-GA-VND", "ARC-MEO"):
        start = time.perf_counter()
        result = selected[name](problem, 30, budget, seed)
        elapsed = time.perf_counter() - start
        if result.evaluations != budget:
            raise RuntimeError(f"{name} FE mismatch")
        rows.append(
            {
                "algorithm": name,
                "objective": result.best_solution.objective,
                "feasible": int(result.best_solution.feasible),
                "runtime_s": elapsed,
                "evaluations": result.evaluations,
            }
        )
    frame = pd.DataFrame(rows)
    if not np.isfinite(frame[["objective", "runtime_s"]].to_numpy()).all():
        raise RuntimeError("Smoke test produced a nonfinite value")
    frame.to_csv(out / "quick_smoke_results.csv", index=False)

    fig, ax = plt.subplots(figsize=(7.2, 4.2))
    colors = ["#59A14F", "#B07AA1", "#0072B2"]
    ax.bar(frame.algorithm, frame.objective, color=colors)
    ax.set_ylabel("Mission objective")
    ax.set_title("Quick Functional Test (Not Manuscript Evidence)")
    ax.tick_params(axis="x", rotation=12)
    fig.tight_layout()
    for suffix in ("png", "pdf", "eps"):
        fig.savefig(out / f"quick_smoke.{suffix}", dpi=300, bbox_inches="tight")
    plt.close(fig)
    payload = {
        "status": "PASS_QUICK",
        "purpose": "functional smoke test only; not paper evidence",
        "task_count": 52,
        "physical_turbines": metadata["physical_turbines"],
        "seed": seed,
        "evaluation_budget": budget,
        "algorithm_sha256": freeze["discrete_meo_sha256"],
    }
    (out / "quick_smoke_report.json").write_text(
        json.dumps(payload, indent=2), encoding="utf-8"
    )
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
