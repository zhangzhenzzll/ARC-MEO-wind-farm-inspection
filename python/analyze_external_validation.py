#!/usr/bin/env python3
"""Paired inferential statistics for the frozen external validation."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
from scipy.stats import friedmanchisquare, wilcoxon

from experiment_paths import OUTPUT_ROOT


OUT = OUTPUT_ROOT / "external_validation"
ARC = "ARC-MEO"


def holm(p_values: list[float]) -> list[float]:
    order = np.argsort(p_values)
    adjusted = np.empty(len(p_values), dtype=float)
    running = 0.0
    count = len(p_values)
    for position, index in enumerate(order):
        value = min(1.0, (count - position) * p_values[index])
        running = max(running, value)
        adjusted[index] = running
    return adjusted.tolist()


def paired_rank_biserial(difference: np.ndarray) -> float:
    nonzero = difference[np.abs(difference) > 1e-12]
    if len(nonzero) == 0:
        return 0.0
    ranks = pd.Series(np.abs(nonzero)).rank(method="average").to_numpy()
    positive = float(np.sum(ranks[nonzero > 0]))
    negative = float(np.sum(ranks[nonzero < 0]))
    return (positive - negative) / max(positive + negative, 1e-12)


def bootstrap_ci(
    values: np.ndarray,
    seed: int,
    repetitions: int = 10_000,
) -> tuple[float, float]:
    rng = np.random.default_rng(seed)
    sample = rng.choice(
        values,
        size=(repetitions, len(values)),
        replace=True,
    )
    means = np.mean(sample, axis=1)
    return tuple(np.percentile(means, [2.5, 97.5]).tolist())


def comparison_rows(frame: pd.DataFrame, scale: str) -> list[dict]:
    index = ["task_count", "layout_variant", "run"]
    pivot = frame.pivot(index=index, columns="algorithm", values="objective")
    rows = []
    raw_p = []
    names = [name for name in pivot.columns if name != ARC]
    for comparison_index, name in enumerate(names):
        # Positive difference means the comparator is worse than ARC.
        difference = (pivot[name] - pivot[ARC]).to_numpy()
        nonzero = difference[np.abs(difference) > 1e-12]
        if len(nonzero) == 0:
            p_two_sided = 1.0
            p_greater = 1.0
        else:
            p_two_sided = float(
                wilcoxon(
                    nonzero,
                    alternative="two-sided",
                    zero_method="wilcox",
                    method="auto",
                ).pvalue
            )
            p_greater = float(
                wilcoxon(
                    nonzero,
                    alternative="greater",
                    zero_method="wilcox",
                    method="auto",
                ).pvalue
            )
        lower, upper = bootstrap_ci(
            difference,
            9_100 + comparison_index + len(frame),
        )
        relative = difference / np.maximum(
            np.abs(pivot[name].to_numpy()),
            1e-12,
        )
        rows.append(
            {
                "scale": scale,
                "comparison": f"{ARC} vs {name}",
                "blocks": len(difference),
                "arc_wins": int(np.sum(difference > 1e-12)),
                "ties": int(np.sum(np.abs(difference) <= 1e-12)),
                "arc_losses": int(np.sum(difference < -1e-12)),
                "mean_comparator_minus_arc": float(np.mean(difference)),
                "mean_relative_improvement_pct": float(
                    100.0 * np.mean(relative)
                ),
                "bootstrap_95_low": lower,
                "bootstrap_95_high": upper,
                "wilcoxon_p_two_sided": p_two_sided,
                "wilcoxon_p_one_sided_greater_secondary": p_greater,
                "paired_rank_biserial": paired_rank_biserial(difference),
            }
        )
        raw_p.append(p_two_sided)
    adjusted = holm(raw_p)
    for row, value in zip(rows, adjusted):
        row["holm_adjusted_p"] = value
        row["significant_0_05"] = int(value < 0.05)
    return rows


def main() -> None:
    frame = pd.read_csv(OUT / "external_validation_runs.csv")
    expected_rows = 3 * 3 * 10 * 5
    if len(frame) != expected_rows:
        raise RuntimeError(f"Expected {expected_rows} rows; found {len(frame)}")
    block_columns = ["task_count", "layout_variant", "run"]
    if frame.groupby(block_columns).algorithm.nunique().min() != 5:
        raise RuntimeError("Incomplete paired blocks")

    comparison: list[dict] = []
    friedman_rows: list[dict] = []
    for task_count, group in frame.groupby("task_count"):
        comparison.extend(comparison_rows(group, f"N={task_count}"))
        pivot = group.pivot(
            index=block_columns,
            columns="algorithm",
            values="objective",
        )
        statistic, p_value = friedmanchisquare(
            *[pivot[column].to_numpy() for column in pivot]
        )
        friedman_rows.append(
            {
                "scale": f"N={task_count}",
                "blocks": len(pivot),
                "statistic": statistic,
                "p_value": p_value,
            }
        )
    comparison.extend(comparison_rows(frame, "all_scales"))
    pivot = frame.pivot(
        index=block_columns,
        columns="algorithm",
        values="objective",
    )
    statistic, p_value = friedmanchisquare(
        *[pivot[column].to_numpy() for column in pivot]
    )
    friedman_rows.append(
        {
            "scale": "all_scales",
            "blocks": len(pivot),
            "statistic": statistic,
            "p_value": p_value,
        }
    )
    comparison_frame = pd.DataFrame(comparison)
    friedman_frame = pd.DataFrame(friedman_rows)
    comparison_frame.to_csv(OUT / "paired_statistical_tests.csv", index=False)
    friedman_frame.to_csv(OUT / "friedman_tests.csv", index=False)
    audit = {
        "rows": len(frame),
        "paired_blocks": len(pivot),
        "algorithms": sorted(frame.algorithm.unique().tolist()),
        "all_evaluation_budgets_correct": bool(
            np.all(frame.evaluations == 100 * frame.task_count)
        ),
        "arc_feasible_rate": float(
            frame.loc[frame.algorithm == ARC, "feasible"].mean()
        ),
        "algorithm_hash_unique": frame.algorithm_sha256.unique().tolist(),
        "primary_test": (
            "two-sided paired Wilcoxon on comparator minus ARC, "
            "Holm-corrected within each scale"
        ),
        "secondary_directional_test": (
            "one-sided greater test is reported descriptively and is not "
            "the primary significance claim"
        ),
        "effect_size": (
            "paired rank-biserial; positive means ARC is better"
        ),
    }
    (OUT / "external_validation_audit.json").write_text(
        json.dumps(audit, indent=2),
        encoding="utf-8",
    )
    print(comparison_frame.to_string(index=False))
    print(friedman_frame.to_string(index=False))


if __name__ == "__main__":
    main()
