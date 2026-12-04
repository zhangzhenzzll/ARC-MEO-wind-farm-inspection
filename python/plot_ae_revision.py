#!/usr/bin/env python3
"""Publication-quality figures for the ARC-MEO AE revision experiments."""

from __future__ import annotations

import json
import logging
from pathlib import Path
import warnings

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LightSource
from matplotlib.lines import Line2D
import numpy as np
import pandas as pd
from scipy.interpolate import RegularGridInterpolator
import seaborn as sns

from experiment_paths import OUTPUT_ROOT
from scaled_instances import build_scaled_problem
from windfarm_model import MissionParameters, ROOT, load_scene


warnings.filterwarnings(
    "ignore",
    message="Passing `palette` without assigning `hue`.*",
    category=FutureWarning,
)
warnings.filterwarnings(
    "ignore",
    message="set_ticklabels\\(\\) should only be used.*",
    category=UserWarning,
)
logging.getLogger("matplotlib.backends.backend_ps").setLevel(logging.ERROR)


BASE = OUTPUT_ROOT
FIGURES = BASE / "figures"
EXTERNAL = BASE / "external_validation"
EXACT = BASE / "exact_validation"
DYNAMIC = BASE / "dynamic_replanning"
STRESS = BASE / "stress_16uav"
DEVELOPMENT = BASE / "development"
CONVERGENCE = BASE / "convergence"

ORDER = [
    "DGA",
    "ALNS",
    "Memetic-GA-VND",
    "Grounded-Memetic-GA-VND",
    "ARC-MEO",
]
SHORT = {
    "DGA": "DGA",
    "ALNS": "ALNS",
    "Memetic-GA-VND": "Memetic",
    "Grounded-Memetic-GA-VND": "Grounded Memetic",
    "ARC-MEO": "ARC-MEO",
}
COLORS = {
    "DGA": "#9C755F",
    "ALNS": "#59A14F",
    "Memetic-GA-VND": "#E15759",
    "Grounded-Memetic-GA-VND": "#B07AA1",
    "ARC-MEO": "#0072B2",
}
ROUTE_COLORS = list(plt.get_cmap("tab20").colors[:16])


def configure() -> None:
    sns.set_theme(style="whitegrid", context="paper")
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 9.5,
            "axes.titlesize": 11,
            "axes.labelsize": 10,
            "legend.fontsize": 8,
            "figure.dpi": 140,
            "savefig.dpi": 360,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
        }
    )
    FIGURES.mkdir(parents=True, exist_ok=True)


def save(fig, name):
    fig.savefig(FIGURES / f"{name}.png", bbox_inches="tight", facecolor="white")
    fig.savefig(FIGURES / f"{name}.pdf", bbox_inches="tight", facecolor="white")
    fig.savefig(
        FIGURES / f"{name}.eps",
        bbox_inches="tight",
        facecolor="white",
        format="eps",
    )
    plt.close(fig)


def roads(scene):
    grouped = {}
    for item in scene.roads:
        grouped.setdefault(item["road_id"], []).append(
            (
                int(item["sequence"]),
                float(item["x_m"]),
                float(item["y_m"]),
            )
        )
    return [
        np.asarray(
            [[item[1], item[2]] for item in sorted(values)],
            dtype=float,
        )
        for values in grouped.values()
    ]


def terrain_interpolator(scene):
    return RegularGridInterpolator(
        (scene.dem_y, scene.dem_x),
        scene.dem_z,
        bounds_error=False,
        fill_value=np.nan,
    )


def draw_terrain(ax, scene, alpha=0.88):
    xx, yy = np.meshgrid(scene.dem_x, scene.dem_y)
    light = LightSource(azdeg=315, altdeg=40)
    rgb = light.shade(
        scene.dem_z,
        cmap=plt.get_cmap("terrain"),
        vert_exag=1.0,
        blend_mode="soft",
    )
    ax.plot_surface(
        xx,
        yy,
        scene.dem_z,
        facecolors=rgb,
        rstride=2,
        cstride=2,
        linewidth=0,
        antialiased=True,
        shade=False,
        alpha=alpha,
    )


def physical_scene(site_key, candidate_count=10):
    return load_scene(
        MissionParameters(candidate_count=candidate_count),
        data_directory=ROOT / "data" / "sites" / site_key,
    )


def figure_two_site_gis():
    fig, axes = plt.subplots(1, 2, figsize=(13.8, 5.5))
    for ax, site, title in zip(
        axes,
        ("bear_creek", "locust_ridge"),
        ("Bear Creek development site", "Locust Ridge external site"),
    ):
        scene = physical_scene(site)
        ax.contourf(
            scene.dem_x,
            scene.dem_y,
            scene.dem_z,
            levels=28,
            cmap="terrain",
            alpha=0.90,
        )
        for line in roads(scene):
            ax.plot(line[:, 0], line[:, 1], color="white", lw=1.15, alpha=0.86)
            ax.plot(line[:, 0], line[:, 1], color="#434343", lw=0.45, alpha=0.7)
        ax.scatter(
            scene.turbine_xy[:, 0],
            scene.turbine_xy[:, 1],
            marker="^",
            s=48,
            color="#D62728",
            edgecolor="white",
            linewidth=0.6,
            zorder=5,
            label=f"{len(scene.turbine_ids)} USWTDB turbines",
        )
        ax.scatter(
            scene.candidate_xy[:, 0],
            scene.candidate_xy[:, 1],
            marker="*",
            s=105,
            color="#FFD166",
            edgecolor="#222222",
            linewidth=0.7,
            zorder=6,
            label=f"{len(scene.candidate_ids)} road-screened candidates",
        )
        ax.set_aspect("equal")
        ax.set(title=title, xlabel="Local east (m)", ylabel="Local north (m)")
        ax.legend(loc="best", frameon=True)
    fig.suptitle(
        "Two Independent Real-GIS Wind-Farm Sites",
        fontsize=14,
        weight="bold",
        y=1.01,
    )
    fig.text(
        0.5,
        -0.01,
        "Official public layers: USWTDB turbine coordinates · USGS 3DEP DEM · OpenStreetMap roads",
        ha="center",
        color="#404040",
    )
    fig.tight_layout()
    save(fig, "Fig01_two_site_real_GIS")


def figure_two_site_terrain_3d():
    fig = plt.figure(figsize=(14.4, 6.4))
    for panel, (site, title) in enumerate(
        (
            ("bear_creek", "Bear Creek · development only"),
            ("locust_ridge", "Locust Ridge · cross-site evaluation"),
        ),
        start=1,
    ):
        scene = physical_scene(site)
        ax = fig.add_subplot(1, 2, panel, projection="3d")
        draw_terrain(ax, scene, alpha=0.92)
        hub = np.asarray(
            [float(item["t_hh"]) for item in scene.turbine_attributes]
        )
        for xy, ground, height in zip(
            scene.turbine_xy,
            scene.turbine_elevation_m,
            hub,
        ):
            ax.plot(
                [xy[0], xy[0]],
                [xy[1], xy[1]],
                [ground, ground + height],
                color="#2A2A2A",
                lw=1.5,
            )
            ax.scatter(
                xy[0],
                xy[1],
                ground + height,
                s=15,
                color="#D62728",
                depthshade=False,
            )
        ax.scatter(
            scene.candidate_xy[:, 0],
            scene.candidate_xy[:, 1],
            scene.candidate_elevation_m + 3.0,
            marker="*",
            s=80,
            color="#FFD166",
            edgecolor="#222222",
            linewidth=0.6,
            depthshade=False,
        )
        ax.set(
            title=title,
            xlabel="East (m)",
            ylabel="North (m)",
            zlabel="Elevation (m)",
        )
        ax.view_init(elev=28, azim=-58)
        ax.set_box_aspect((1.25, 1.0, 0.58))
    fig.suptitle(
        "Terrain, Turbine Hubs and Road-Accessible Support Candidates",
        y=0.99,
        fontsize=14,
        weight="bold",
    )
    fig.tight_layout()
    save(fig, "Fig02_two_site_terrain_3D")


def external_frame():
    frame = pd.read_csv(EXTERNAL / "external_validation_runs.csv")
    block = ["task_count", "layout_variant", "run"]
    minimum = frame.groupby(block).objective.transform("min")
    frame["gap_to_block_best_pct"] = 100.0 * (
        frame.objective - minimum
    ) / minimum
    return frame


def figure_external_quality(frame):
    fig, axes = plt.subplots(1, 3, figsize=(14.2, 4.6), sharey=False)
    for ax, task_count in zip(axes, (52, 104, 156)):
        subset = frame[frame.task_count == task_count]
        sns.boxplot(
            data=subset,
            y="algorithm",
            x="gap_to_block_best_pct",
            order=ORDER,
            palette=COLORS,
            width=0.62,
            linewidth=0.8,
            fliersize=2,
            ax=ax,
        )
        sns.stripplot(
            data=subset,
            y="algorithm",
            x="gap_to_block_best_pct",
            order=ORDER,
            color="#111111",
            alpha=0.27,
            size=2.2,
            jitter=0.18,
            ax=ax,
        )
        ax.set_title(f"N={task_count} · K={int(subset.uav_count.iloc[0])}")
        ax.set_xlabel("Gap to paired-block best (%)")
        ax.set_ylabel("")
        ax.set_yticklabels([SHORT[item] for item in ORDER])
        ax.grid(axis="x", alpha=0.28)
    fig.suptitle(
        "Cross-Site Solution Quality Under Equal Evaluation Budgets",
        y=1.02,
        fontsize=14,
        weight="bold",
    )
    fig.tight_layout()
    save(fig, "Fig03_external_quality_distributions")


def figure_external_ranks(frame):
    ranks = frame.copy()
    ranks["rank"] = ranks.groupby(
        ["task_count", "layout_variant", "run"]
    ).objective.transform(
        lambda values: values.rank(method="average")
    )
    mean = ranks.groupby(["algorithm", "task_count"])["rank"].mean().unstack()
    overall = ranks.groupby("algorithm")["rank"].mean().reindex(ORDER)
    fig, axes = plt.subplots(
        1,
        2,
        figsize=(12.2, 4.5),
        gridspec_kw={"width_ratios": [0.9, 1.25]},
    )
    axes[0].barh(
        np.arange(len(overall)),
        overall,
        color=[COLORS[item] for item in overall.index],
        edgecolor="white",
    )
    axes[0].set_yticks(
        np.arange(len(overall)),
        [SHORT[item] for item in overall.index],
    )
    axes[0].invert_yaxis()
    axes[0].set_xlabel("Mean paired rank (lower is better)")
    axes[0].set_title("All 90 cross-site blocks")
    for index, value in enumerate(overall):
        axes[0].text(value + 0.05, index, f"{value:.2f}", va="center")
    sns.heatmap(
        mean.reindex(ORDER),
        annot=True,
        fmt=".2f",
        cmap="YlGnBu_r",
        vmin=1,
        vmax=len(ORDER),
        linewidths=0.6,
        cbar_kws={"label": "Mean rank"},
        ax=axes[1],
    )
    axes[1].set_yticklabels([SHORT[item] for item in ORDER], rotation=0)
    axes[1].set_xlabel("Inspection tasks")
    axes[1].set_ylabel("")
    axes[1].set_title("Rank stability by cross-site scale")
    fig.suptitle(
        "Paired Algorithm Ranks on the Locust Ridge Cross-Site Suite",
        y=1.02,
        fontsize=14,
        weight="bold",
    )
    fig.tight_layout()
    save(fig, "Fig04_external_paired_ranks")


def figure_effects():
    tests = pd.read_csv(EXTERNAL / "paired_statistical_tests.csv")
    tests = tests[tests.scale == "all_scales"].copy()
    tests["baseline"] = tests.comparison.str.replace(
        "ARC-MEO vs ", "", regex=False
    )
    tests = tests.set_index("baseline").loc[
        ["ALNS", "DGA", "Grounded-Memetic-GA-VND", "Memetic-GA-VND"]
    ].reset_index()
    y = np.arange(len(tests))
    mean = tests.mean_comparator_minus_arc.to_numpy()
    low = mean - tests.bootstrap_95_low.to_numpy()
    high = tests.bootstrap_95_high.to_numpy() - mean
    fig, axes = plt.subplots(1, 2, figsize=(12.4, 4.5))
    axes[0].errorbar(
        mean,
        y,
        xerr=np.vstack((low, high)),
        fmt="o",
        color=COLORS["ARC-MEO"],
        ecolor="#4A4A4A",
        capsize=4,
    )
    axes[0].axvline(0.0, color="#333333", lw=1.0)
    axes[0].set_yticks(y, [SHORT.get(item, item) for item in tests.baseline])
    axes[0].invert_yaxis()
    axes[0].set_xlabel("Comparator objective − ARC objective (95% bootstrap CI)")
    axes[0].set_title("Paired mean improvement")
    axes[1].barh(
        y,
        tests.paired_rank_biserial,
        color=COLORS["ARC-MEO"],
        alpha=0.88,
    )
    axes[1].set_yticks(y, [SHORT.get(item, item) for item in tests.baseline])
    axes[1].invert_yaxis()
    axes[1].set_xlim(0, 1.05)
    axes[1].set_xlabel("Paired rank-biserial effect (positive favors ARC)")
    axes[1].set_title("Effect size after 90 paired blocks")
    for index, row in tests.iterrows():
        axes[1].text(
            row.paired_rank_biserial + 0.02,
            index,
            f"{row.paired_rank_biserial:.2f}",
            va="center",
        )
    fig.suptitle(
        "Cross-Site Statistical Evidence with Holm-Corrected Significance",
        y=1.02,
        fontsize=14,
        weight="bold",
    )
    fig.tight_layout()
    save(fig, "Fig05_external_effect_sizes")


def figure_feasibility_runtime(frame):
    rates = (
        frame.groupby(["algorithm", "task_count"]).feasible.mean().unstack()
        * 100.0
    )
    runtime = (
        frame.groupby(["algorithm", "task_count"]).runtime_s.mean().unstack()
    )
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 4.8))
    sns.heatmap(
        rates.reindex(ORDER),
        annot=True,
        fmt=".0f",
        cmap="RdYlGn",
        vmin=90,
        vmax=100,
        linewidths=0.6,
        cbar_kws={"label": "Feasible missions (%)"},
        ax=axes[0],
    )
    axes[0].set_yticklabels([SHORT[item] for item in ORDER], rotation=0)
    axes[0].set(title="Constraint feasibility", xlabel="Inspection tasks", ylabel="")
    for algorithm in ORDER:
        axes[1].plot(
            runtime.columns,
            runtime.loc[algorithm],
            marker="o",
            lw=2.2 if algorithm == "ARC-MEO" else 1.25,
            color=COLORS[algorithm],
            label=SHORT[algorithm],
        )
    axes[1].set(
        title="Measured computational scalability",
        xlabel="Inspection tasks",
        ylabel="Mean runtime (s)",
    )
    axes[1].grid(alpha=0.28)
    axes[1].legend(frameon=True, ncol=2)
    fig.suptitle(
        "Feasibility and Runtime on the External Site",
        y=1.02,
        fontsize=14,
        weight="bold",
    )
    fig.tight_layout()
    save(fig, "Fig06_external_feasibility_runtime")


def figure_exact():
    frame = pd.read_csv(EXACT / "exact_small_runs.csv")
    heuristic = frame[frame.algorithm != "Exact enumeration"].copy()
    order = ["DGA", "ALNS", "Grounded-Memetic-GA-VND", "ARC-MEO"]
    hits = (
        heuristic.assign(hit=heuristic.gap_pct < 1e-9)
        .groupby("algorithm")
        .hit.sum()
        .reindex(order)
    )
    fig, axes = plt.subplots(1, 2, figsize=(11.8, 4.4))
    sns.boxplot(
        data=heuristic,
        x="algorithm",
        y="gap_pct",
        order=order,
        palette=COLORS,
        width=0.62,
        ax=axes[0],
    )
    axes[0].set_yscale("symlog", linthresh=1e-6)
    axes[0].set_xticklabels([SHORT[item] for item in order], rotation=20)
    axes[0].set(xlabel="", ylabel="Exact optimality gap (%)", title="Gap distribution")
    axes[1].bar(
        np.arange(len(order)),
        hits,
        color=[COLORS[item] for item in order],
    )
    axes[1].set_xticks(
        np.arange(len(order)),
        [SHORT[item] for item in order],
        rotation=20,
    )
    axes[1].set_ylim(0, 21)
    axes[1].set(ylabel="Exact-optimum hits (out of 20)", title="Global-optimum recovery")
    for index, value in enumerate(hits):
        axes[1].text(index, value + 0.5, f"{int(value)}/20", ha="center")
    fig.suptitle(
        "Exact Validation on Real-GIS 8-Task Micro-Instances",
        y=1.02,
        fontsize=14,
        weight="bold",
    )
    fig.tight_layout()
    save(fig, "Fig07_exact_optimality_validation")


def figure_dynamic():
    frame = pd.read_csv(DYNAMIC / "dynamic_replanning_runs.csv")
    summary = pd.read_csv(DYNAMIC / "dynamic_replanning_summary.csv")
    fig, axes = plt.subplots(2, 1, figsize=(12.8, 7.4), sharex=True)
    for algorithm in ("ALNS", "Grounded-Memetic-GA-VND", "ARC-MEO"):
        subset = summary[summary.algorithm == algorithm].sort_values("event_index")
        axes[0].plot(
            subset.event_index,
            subset.degradation_mean_pct,
            marker="o",
            lw=2.3 if algorithm == "ARC-MEO" else 1.4,
            color=COLORS[algorithm],
            label=SHORT[algorithm],
        )
        axes[1].plot(
            subset.event_index,
            100.0 * subset.feasible_rate,
            marker="s",
            lw=2.3 if algorithm == "ARC-MEO" else 1.4,
            color=COLORS[algorithm],
            label=SHORT[algorithm],
        )
    axes[0].set_ylabel("Objective degradation from nominal (%)")
    axes[0].set_title("Operational cost response")
    axes[1].set_ylabel("Feasible replans (%)")
    axes[1].set_xlabel("Event sequence")
    axes[1].set_ylim(75, 102)
    axes[1].set_xticks(
        range(len(EVENT_LABELS)),
        EVENT_LABELS,
        rotation=18,
        ha="right",
    )
    for ax in axes:
        ax.grid(alpha=0.28)
    axes[0].legend(frameon=True, ncol=3)
    fig.suptitle(
        "Event-Triggered Replanning on Locust Ridge (N=104, K=8)",
        y=1.01,
        fontsize=14,
        weight="bold",
    )
    fig.tight_layout()
    save(fig, "Fig08_dynamic_replanning_response")


EVENT_LABELS = [
    "Nominal",
    "RF shadow",
    "2-base outage",
    "Data surge",
    "Combined",
    "Recovery",
]


def figure_dynamic_churn():
    summary = pd.read_csv(DYNAMIC / "dynamic_replanning_summary.csv")
    arc = summary[summary.algorithm == "ARC-MEO"].sort_values("event_index")
    x = np.arange(len(arc))
    fig, ax = plt.subplots(figsize=(11.4, 4.5))
    width = 0.36
    ax.bar(
        x - width / 2,
        100.0 * arc.task_churn_mean,
        width,
        color="#4E79A7",
        label="Task assignment changed",
    )
    ax.bar(
        x + width / 2,
        arc.base_churn_mean,
        width,
        color="#F28E2B",
        label="Base-set symmetric difference",
    )
    ax.set_xticks(x, EVENT_LABELS, rotation=18, ha="right")
    ax.set_ylabel("Change magnitude (% tasks / number of bases)")
    ax.set_title("ARC-MEO Plan Adaptation Across Consecutive Events")
    ax.legend(frameon=True, ncol=2)
    ax.grid(axis="y", alpha=0.28)
    fig.tight_layout()
    save(fig, "Fig09_dynamic_plan_churn")


def load_stress():
    payload = json.loads((STRESS / "best_arc_16uav.json").read_text())
    scene, library, _, _, _ = build_scaled_problem(
        192,
        int(payload["layout_variant"]),
        site_key="bear_creek",
    )
    return payload, scene, library


def route_xyz(payload, scene, library, route_index):
    route = payload["routes"][route_index]
    base = payload["bases"][route_index]
    nodes = [
        base,
        *[scene.candidate_xy.shape[0] + task for task in route],
        base,
    ]
    return np.column_stack(
        (
            library.node_xy[nodes],
            library.node_elevation_m[nodes] + 8.0,
        )
    )


def figure_stress_3d():
    payload, scene, library = load_stress()
    physical = physical_scene("bear_creek", candidate_count=20)
    interpolate = terrain_interpolator(scene)
    fig = plt.figure(figsize=(15.2, 8.6))
    ax = fig.add_subplot(111, projection="3d")
    draw_terrain(ax, scene, alpha=0.66)
    for line in roads(scene):
        z = interpolate(np.column_stack((line[:, 1], line[:, 0]))) + 1.5
        ax.plot(line[:, 0], line[:, 1], z, color="white", lw=0.7, alpha=0.65)
    hub = np.asarray(
        [float(item["t_hh"]) for item in physical.turbine_attributes]
    )
    for index, (xy, ground, height) in enumerate(
        zip(
            physical.turbine_xy,
            physical.turbine_elevation_m,
            hub,
        )
    ):
        ax.plot(
            [xy[0], xy[0]],
            [xy[1], xy[1]],
            [ground, ground + height],
            color="#252525",
            lw=1.5,
        )
        ax.text(
            xy[0],
            xy[1],
            ground + height + 10,
            f"T{index + 1}",
            fontsize=6.5,
            ha="center",
        )
    handles = []
    for index in range(16):
        xyz = route_xyz(payload, scene, library, index)
        color = ROUTE_COLORS[index]
        ax.plot(
            xyz[:, 0],
            xyz[:, 1],
            xyz[:, 2],
            color=color,
            lw=2.0,
            marker="o",
            markersize=2.1,
            alpha=0.94,
            zorder=8,
        )
        ax.scatter(
            *xyz[0],
            marker="*",
            s=105,
            color=[color],
            edgecolor="#111111",
            linewidth=0.6,
            depthshade=False,
        )
        handles.append(
            Line2D(
                [0],
                [0],
                color=color,
                lw=2,
                label=(
                    f"UAV {index + 1:02d} · "
                    f"{payload['route_energy_kJ'][index]:.0f} kJ"
                ),
            )
        )
    ax.set(
        xlabel="Local east (m)",
        ylabel="Local north (m)",
        zlabel="Elevation / flight height (m)",
    )
    ax.view_init(elev=27, azim=-58)
    ax.set_box_aspect((1.35, 1.0, 0.64), zoom=1.28)
    ax.legend(
        handles=handles,
        loc="upper right",
        bbox_to_anchor=(0.995, 0.99),
        ncol=2,
        frameon=True,
        title="ARC-MEO routes",
        fontsize=7.2,
    )
    fig.suptitle(
        (
            "ARC-MEO 16-UAV Stress Mission on Bear Creek Real Terrain\n"
            f"N=192 viewpoints · 20 candidates · J={payload['objective']:.3f} · "
            f"E={sum(payload['route_energy_kJ']):.0f} kJ · "
            f"Makespan={max(payload['route_time_min']):.1f} min"
        ),
        y=0.98,
        fontsize=14,
        weight="bold",
    )
    ax.set_position([0.015, 0.015, 0.97, 0.84])
    save(fig, "Fig10_ARC_MEO_16UAV_routes_3D")


def figure_stress_2d():
    payload, scene, library = load_stress()
    fig, ax = plt.subplots(figsize=(12.4, 8.5))
    light = LightSource(azdeg=315, altdeg=40)
    shade = light.shade(scene.dem_z, cmap=plt.get_cmap("terrain"), blend_mode="soft")
    ax.imshow(
        shade,
        extent=[
            scene.dem_x.min(),
            scene.dem_x.max(),
            scene.dem_y.min(),
            scene.dem_y.max(),
        ],
        origin="lower",
        alpha=0.92,
    )
    for line in roads(scene):
        ax.plot(line[:, 0], line[:, 1], color="white", lw=1.0, alpha=0.72)
    for index in range(16):
        xyz = route_xyz(payload, scene, library, index)
        color = ROUTE_COLORS[index]
        ax.plot(
            xyz[:, 0],
            xyz[:, 1],
            color=color,
            lw=2.0,
            marker="o",
            markersize=2.4,
            alpha=0.92,
        )
        ax.scatter(
            xyz[0, 0],
            xyz[0, 1],
            marker="*",
            s=105,
            color=[color],
            edgecolor="#111111",
            linewidth=0.6,
            zorder=8,
        )
    ax.set_aspect("equal")
    ax.set(
        xlabel="Local east (m)",
        ylabel="Local north (m)",
        title="Sixteen ARC-MEO Routes Over USGS Terrain and OSM Roads",
    )
    ax.text(
        0.01,
        0.01,
        "12 real turbine anchors; 192 deterministic blade/nacelle viewpoints",
        transform=ax.transAxes,
        bbox={"facecolor": "white", "alpha": 0.82, "edgecolor": "none"},
    )
    fig.tight_layout()
    save(fig, "Fig11_ARC_MEO_16UAV_routes_2D")


def figure_stress_balance():
    payload, _, _ = load_stress()
    energy = np.asarray(payload["route_energy_kJ"])
    elapsed = np.asarray(payload["route_time_min"])
    x = np.arange(1, 17)
    fig, ax = plt.subplots(figsize=(12.0, 4.8))
    bars = ax.bar(
        x,
        energy,
        color=ROUTE_COLORS,
        edgecolor="white",
    )
    ax.set(
        xlabel="UAV",
        ylabel="Route energy (kJ)",
        title="Load Balance of the Best 16-UAV ARC-MEO Mission",
    )
    ax.set_xticks(x)
    ax2 = ax.twinx()
    ax2.plot(
        x,
        elapsed,
        color="#222222",
        marker="D",
        lw=1.6,
        label="Route time",
    )
    ax2.set_ylabel("Route time (min)")
    ax2.spines["top"].set_visible(False)
    ax2.legend(loc="upper right", frameon=True)
    for bar, value in zip(bars, energy):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            value + 4,
            f"{value:.0f}",
            ha="center",
            va="bottom",
            fontsize=6.7,
            rotation=90,
        )
    fig.tight_layout()
    save(fig, "Fig12_16UAV_energy_time_balance")


def figure_stress_summary():
    frame = pd.read_csv(STRESS / "stress_16uav_runs.csv")
    fig, axes = plt.subplots(1, 2, figsize=(11.8, 4.3))
    sns.boxplot(
        data=frame,
        x="algorithm",
        y="objective",
        order=["ALNS", "Grounded-Memetic-GA-VND", "ARC-MEO"],
        palette=COLORS,
        ax=axes[0],
    )
    axes[0].set_xticklabels(["ALNS", "Grounded Memetic", "ARC-MEO"], rotation=15)
    axes[0].set(xlabel="", ylabel="Mission objective", title="N=192 quality")
    mean_rank = frame.groupby("algorithm")["rank"].mean().reindex(
        ["ALNS", "Grounded-Memetic-GA-VND", "ARC-MEO"]
    )
    axes[1].barh(
        np.arange(3),
        mean_rank,
        color=[COLORS[item] for item in mean_rank.index],
    )
    axes[1].set_yticks(
        np.arange(3),
        ["ALNS", "Grounded Memetic", "ARC-MEO"],
    )
    axes[1].invert_yaxis()
    axes[1].set(xlabel="Mean rank (lower is better)", title="10 paired stress blocks")
    for index, value in enumerate(mean_rank):
        axes[1].text(value + 0.03, index, f"{value:.1f}", va="center")
    fig.suptitle(
        "Sixteen-UAV Scalability Stress Test",
        y=1.02,
        fontsize=14,
        weight="bold",
    )
    fig.tight_layout()
    save(fig, "Fig13_16UAV_stress_statistics")


def figure_development():
    frame = pd.read_csv(DEVELOPMENT / "development_selection_fair_runs.csv")
    selected = []
    for row in frame.itertuples():
        if row.algorithm in (
            "ALNS",
            "Memetic-GA-VND",
            "Memetic-GA-VND-Grounded",
            "ARC-NoGrounding",
        ):
            selected.append(row._asdict())
        elif row.task_count == 48 and row.algorithm == "ARC-MEO":
            payload = row._asdict()
            payload["algorithm"] = "ARC-Frozen"
            selected.append(payload)
        elif row.task_count == 96 and row.algorithm == "ARC-Experimental":
            payload = row._asdict()
            payload["algorithm"] = "ARC-Frozen"
            selected.append(payload)
    data = pd.DataFrame(selected)
    order = [
        "ALNS",
        "Memetic-GA-VND",
        "Memetic-GA-VND-Grounded",
        "ARC-NoGrounding",
        "ARC-Frozen",
    ]
    data["rank"] = data.groupby(
        ["task_count", "layout_variant", "run"]
    ).objective.transform("rank")
    ranks = (
        data.groupby(["algorithm", "task_count"])["rank"]
        .mean()
        .unstack()
    )
    fig, ax = plt.subplots(figsize=(9.0, 4.8))
    sns.heatmap(
        ranks.reindex(order),
        annot=True,
        fmt=".2f",
        cmap="YlGnBu_r",
        vmin=1,
        vmax=len(order),
        linewidths=0.6,
        cbar_kws={"label": "Development mean rank"},
        ax=ax,
    )
    ax.set_yticklabels(
        [
            "ALNS",
            "Memetic",
            "Grounded Memetic",
            "ARC w/o grounding",
            "Frozen scale-aware ARC",
        ],
        rotation=0,
    )
    ax.set(
        title="Development-Only Profile Selection and Grounding Ablation",
        xlabel="Inspection tasks",
        ylabel="",
    )
    fig.tight_layout()
    save(fig, "Fig14_development_ablation")


def figure_budget_audit(frame):
    audit = (
        frame.groupby(["algorithm", "task_count"])
        .agg(
            objective_evaluations=("evaluations", "mean"),
            vnd_evaluations=("vnd_evaluations", "mean"),
        )
        .reset_index()
    )
    audit["vnd_share_pct"] = (
        100.0 * audit.vnd_evaluations / audit.objective_evaluations
    )
    fig, axes = plt.subplots(1, 2, figsize=(12.3, 4.4))
    for algorithm in ORDER:
        subset = audit[audit.algorithm == algorithm]
        axes[0].plot(
            subset.task_count,
            subset.objective_evaluations,
            marker="o",
            color=COLORS[algorithm],
            label=SHORT[algorithm],
        )
        axes[1].plot(
            subset.task_count,
            subset.vnd_share_pct,
            marker="o",
            color=COLORS[algorithm],
            label=SHORT[algorithm],
        )
    axes[0].set(
        title="Identical total evaluation budgets",
        xlabel="Inspection tasks",
        ylabel="Objective evaluations",
    )
    axes[1].set(
        title="Counted local-search share",
        xlabel="Inspection tasks",
        ylabel="VND evaluations / total (%)",
        ylim=(-0.5, 10.5),
    )
    for ax in axes:
        ax.grid(alpha=0.28)
    axes[0].legend(ncol=2, frameon=True)
    fig.suptitle(
        "Fair-Budget Audit: No Hidden Local-Search Advantage",
        y=1.02,
        fontsize=14,
        weight="bold",
    )
    fig.tight_layout()
    save(fig, "Fig15_evaluation_budget_audit")


def figure_convergence_budget():
    summary = pd.read_csv(CONVERGENCE / "convergence_trace_summary.csv")
    fig, axes = plt.subplots(1, 2, figsize=(12.3, 4.5))
    for algorithm in ORDER:
        subset = summary[summary.algorithm == algorithm].sort_values(
            "evaluation"
        )
        x = subset.evaluation.to_numpy(dtype=float)
        display_floor = 1e-4
        median = np.maximum(
            subset.gap_median_pct.to_numpy(dtype=float), display_floor
        )
        q25 = np.maximum(
            subset.gap_q25_pct.to_numpy(dtype=float), display_floor
        )
        q75 = np.maximum(
            subset.gap_q75_pct.to_numpy(dtype=float), display_floor
        )
        axes[0].plot(
            x,
            median,
            marker="o",
            markevery=max(1, len(x) // 10),
            linewidth=2.1 if algorithm == "ARC-MEO" else 1.5,
            color=COLORS[algorithm],
            label=SHORT[algorithm],
        )
        axes[0].fill_between(
            x,
            q25,
            q75,
            color=COLORS[algorithm],
            alpha=0.10 if algorithm != "ARC-MEO" else 0.18,
            linewidth=0,
        )
        axes[1].plot(
            x,
            subset.mean_rank.to_numpy(dtype=float),
            marker="o",
            markevery=max(1, len(x) // 10),
            linewidth=2.1 if algorithm == "ARC-MEO" else 1.5,
            color=COLORS[algorithm],
            label=SHORT[algorithm],
        )
    axes[0].set(
        title="Anytime solution quality",
        xlabel="Full objective evaluations",
        ylabel="Gap to paired best observed (%)",
    )
    axes[1].set(
        title="Paired rank evolution",
        xlabel="Full objective evaluations",
        ylabel="Mean rank (lower is better)",
        ylim=(0.8, len(ORDER) + 0.2),
    )
    axes[0].set_xscale("log")
    axes[0].set_yscale("log")
    axes[1].set_xscale("log")
    for ax in axes:
        ax.grid(alpha=0.28)
    axes[0].legend(ncol=2, frameon=True)
    fig.suptitle(
        "Best-So-Far Convergence at Equal Full Evaluations (Locust Ridge, N=104)",
        y=1.02,
        fontsize=14,
        weight="bold",
    )
    fig.tight_layout()
    save(fig, "Fig16_equal_FE_convergence")


def main():
    configure()
    frame = external_frame()
    figure_two_site_gis()
    figure_two_site_terrain_3d()
    figure_external_quality(frame)
    figure_external_ranks(frame)
    figure_effects()
    figure_feasibility_runtime(frame)
    figure_exact()
    figure_dynamic()
    figure_dynamic_churn()
    figure_stress_3d()
    figure_stress_2d()
    figure_stress_balance()
    figure_stress_summary()
    figure_development()
    figure_budget_audit(frame)
    figure_convergence_budget()
    rows = []
    for path in sorted(FIGURES.glob("Fig*.png")):
        rows.append(
            {
                "figure": path.stem,
                "png": str(path.relative_to(ROOT)),
                "pdf": str(
                    path.with_suffix(".pdf").relative_to(ROOT)
                ),
                "eps": str(
                    path.with_suffix(".eps").relative_to(ROOT)
                ),
            }
        )
    pd.DataFrame(rows).to_csv(BASE / "figure_index.csv", index=False)
    print(f"Created {len(rows)} figures in PNG/PDF/EPS in {FIGURES}")


if __name__ == "__main__":
    main()
