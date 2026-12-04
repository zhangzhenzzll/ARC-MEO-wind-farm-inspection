#!/usr/bin/env python3
"""End-to-end integrity checks for the ARC-MEO AE revision package."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image

from experiment_paths import FREEZE_MANIFEST, OUTPUT_ROOT
from windfarm_model import ROOT


BASE = OUTPUT_ROOT


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def _complete_blocks(frame: pd.DataFrame, index: list[str], algorithms: int) -> bool:
    return bool(frame.groupby(index).algorithm.nunique().eq(algorithms).all())


def _finite(frame: pd.DataFrame, columns: list[str]) -> bool:
    return bool(np.isfinite(frame[columns].to_numpy(dtype=float)).all())


def main() -> None:
    checks: dict[str, object] = {}
    observations: dict[str, object] = {}
    freeze = json.loads(FREEZE_MANIFEST.read_text(encoding="utf-8"))
    observed_hash = sha256(ROOT / "python" / "discrete_meo.py")
    require(
        observed_hash == freeze["discrete_meo_sha256"],
        "Frozen algorithm digest differs from the declared source hash",
    )
    checks["algorithm_freeze_sha256"] = observed_hash

    development = pd.read_csv(
        BASE / "development" / "development_selection_fair_runs.csv"
    )
    require(len(development) == 240, "Development suite must contain 240 rows")
    require(
        _complete_blocks(
            development,
            ["task_count", "layout_variant", "run"],
            8,
        ),
        "Development paired blocks are incomplete",
    )
    require(
        np.all(development.evaluations == 100 * development.task_count),
        "Development objective-evaluation budget mismatch",
    )
    checks["development_rows"] = len(development)

    external = pd.read_csv(
        BASE / "external_validation" / "external_validation_runs.csv"
    )
    require(len(external) == 450, "Cross-site suite must contain 450 rows")
    require(
        _complete_blocks(
            external,
            ["task_count", "layout_variant", "run"],
            5,
        ),
        "Cross-site paired blocks are incomplete",
    )
    require(
        not external.duplicated(
            ["task_count", "layout_variant", "run", "algorithm"]
        ).any(),
        "Duplicate cross-site rows detected",
    )
    require(
        np.all(external.evaluations == 100 * external.task_count),
        "Cross-site objective-evaluation budget mismatch",
    )
    require(
        external.algorithm_sha256.nunique() == 1
        and external.algorithm_sha256.iloc[0] == observed_hash,
        "Cross-site rows were not produced by the declared frozen source",
    )
    require(
        _finite(
            external,
            ["objective", "energy_kJ", "makespan_min", "runtime_s"],
        ),
        "Cross-site results contain nonfinite values",
    )
    overall = pd.read_csv(
        BASE / "external_validation" / "external_validation_overall.csv"
    )
    tests = pd.read_csv(
        BASE / "external_validation" / "paired_statistical_tests.csv"
    )
    require(
        "wilcoxon_p_two_sided" in tests.columns,
        "Primary two-sided Wilcoxon statistics are missing",
    )
    checks["external_rows"] = len(external)
    checks["external_paired_blocks"] = 90
    observations["external_best_mean_rank_algorithm"] = str(
        overall.sort_values("mean_rank").algorithm.iloc[0]
    )
    observations["arc_external_mean_rank"] = float(
        overall.loc[overall.algorithm == "ARC-MEO", "mean_rank"].iloc[0]
    )
    observations["arc_external_feasible_rate"] = float(
        external.loc[external.algorithm == "ARC-MEO", "feasible"].mean()
    )
    primary = tests[tests.scale == "all_scales"]
    observations["all_scale_holm_significant_comparisons"] = int(
        primary.holm_adjusted_p.lt(0.05).sum()
    )
    observations["all_scale_comparisons"] = int(len(primary))

    exact = pd.read_csv(BASE / "exact_validation" / "exact_small_runs.csv")
    require(len(exact) == 100, "Exact suite must contain 100 result rows")
    require(
        _complete_blocks(exact, ["site", "instance"], 5),
        "Exact-validation blocks are incomplete",
    )
    arc_exact = exact[exact.algorithm == "ARC-MEO"]
    checks["exact_rows"] = len(exact)
    checks["exact_instances"] = 20
    observations["arc_exact_hits"] = int(np.sum(arc_exact.gap_pct < 1e-9))

    dynamic = pd.read_csv(
        BASE / "dynamic_replanning" / "dynamic_replanning_runs.csv"
    )
    require(len(dynamic) == 180, "Dynamic suite must contain 180 rows")
    require(
        _complete_blocks(dynamic, ["event", "run"], 3),
        "Dynamic paired blocks are incomplete",
    )
    require(np.all(dynamic.evaluations == 5_200), "Dynamic FE budget mismatch")
    arc_dynamic = dynamic[dynamic.algorithm == "ARC-MEO"]
    checks["dynamic_rows"] = len(dynamic)
    observations["arc_combined_disturbance_feasible_rate"] = float(
        arc_dynamic.loc[
            arc_dynamic.event == "Combined Disturbance", "feasible"
        ].mean()
    )

    stress = pd.read_csv(BASE / "stress_16uav" / "stress_16uav_runs.csv")
    require(len(stress) == 30, "16-UAV stress suite must contain 30 rows")
    require(
        _complete_blocks(stress, ["layout_variant", "run"], 3),
        "Stress paired blocks are incomplete",
    )
    require(np.all(stress.evaluations == 19_200), "Stress FE budget mismatch")
    stress_summary = pd.read_csv(
        BASE / "stress_16uav" / "stress_16uav_summary.csv"
    )
    checks["stress_rows"] = len(stress)
    checks["stress_paired_blocks"] = 10
    checks["stress_uavs"] = int(stress.uav_count.max())
    observations["stress_best_mean_rank_algorithm"] = str(
        stress_summary.sort_values("mean_rank").algorithm.iloc[0]
    )

    convergence = pd.read_csv(
        BASE / "convergence" / "convergence_trace_runs.csv"
    )
    convergence_final = pd.read_csv(
        BASE / "convergence" / "convergence_final_runs.csv"
    )
    require(
        len(convergence) == 30_150,
        "Convergence trace must contain 30150 common-checkpoint rows",
    )
    require(
        _complete_blocks(
            convergence,
            ["layout_variant", "run", "evaluation"],
            5,
        ),
        "Convergence trace blocks are incomplete",
    )
    require(
        len(convergence_final) == 150,
        "Convergence suite must contain 150 full optimizer runs",
    )
    require(
        _complete_blocks(convergence_final, ["layout_variant", "run"], 5),
        "Convergence endpoint blocks are incomplete",
    )
    require(
        np.all(convergence_final.evaluations == 10_400),
        "Convergence suite contains a full-evaluation budget mismatch",
    )
    require(
        convergence.algorithm_sha256.nunique() == 1
        and convergence.algorithm_sha256.iloc[0] == observed_hash,
        "Convergence rows were not produced by the declared frozen source",
    )
    checks["convergence_trace_rows"] = len(convergence)
    checks["convergence_full_runs"] = len(convergence_final)
    checks["total_optimizer_result_rows"] = int(
        len(development) + len(external) + len(exact) + len(dynamic)
        + len(stress) + len(convergence_final)
    )

    figures = sorted((BASE / "figures").glob("Fig*.png"))
    require(len(figures) == 16, "Expected 16 submission PNG figures")
    for path in figures:
        with Image.open(path) as image:
            image.verify()
        for suffix in (".pdf", ".eps"):
            companion = path.with_suffix(suffix)
            require(
                companion.exists() and companion.stat().st_size > 5_000,
                f"Missing or invalid figure {companion}",
            )
    checks["figures_each_png_pdf_eps"] = len(figures)

    tables = sorted((BASE / "tables").glob("Table*.csv"))
    require(len(tables) == 7, "Expected seven manuscript table CSV files")
    require(all(path.stat().st_size > 20 for path in tables), "Empty table file")
    checks["manuscript_tables"] = len(tables)

    payload = {
        "status": "PASS",
        "status_meaning": (
            "PASS certifies source identity, completeness, paired design, "
            "evaluation budgets, finite values, and artifact readability. "
            "It does not require ARC-MEO to win or guarantee journal acceptance."
        ),
        "checks": checks,
        "observed_outcomes_not_pass_conditions": observations,
        "truthfulness": {
            "real_layers": (
                "USWTDB turbine anchors, USGS 3DEP DEM, OpenStreetMap roads"
            ),
            "derived_candidates": (
                "Road- and slope-derived planning candidates; not certified "
                "airfields or field-verified support stations"
            ),
            "semi_synthetic_layer": (
                "N greater than physical turbine count uses deterministic "
                "multi-view inspection tasks anchored to real turbines"
            ),
            "communication_and_events": (
                "Model-based communication and simulated disturbances; not "
                "field RF measurements or operational incident logs"
            ),
            "cross_site_wording": freeze["claim_boundary"],
            "reported_numerics": (
                "Use the raw CSV files from this author execution; do not "
                "substitute reference or MATLAB values selectively"
            ),
        },
    }
    (BASE / "validation_report.json").write_text(
        json.dumps(payload, indent=2),
        encoding="utf-8",
    )
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
