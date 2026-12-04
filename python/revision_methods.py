"""Method registry and helpers for the revision experiments (no frozen file is modified).

Methods (all scored by the same complete evaluator, population 30, budget 100N unless stated):
  ARC-MEO v5                       frozen python/arc_meo_v5.py
  v5 without current               same, current=False (ablation)
  Standard ALNS (equal FE)         python/standard_alns.py
  Standard ALNS (equal time)       wall-clock limit = ARC-MEO v5 runtime of the same block
  OR-Tools two-stage (equal time)  python/ortools_two_stage.py, same limit
  ANS (native operators)           the 'ALNS' of the original submission, renamed
  Grounded Memetic GA-VND, Memetic GA-VND, DGA   original baselines
  ARC-MEO v5 @10% / v5 without current @10%      low-budget current ablation
Helpers: warm-start wrapper for event-triggered replanning, weighted objective for the
weight-sensitivity analysis, and a scaled-instance builder with physical/radio overrides.
"""
from __future__ import annotations

import contextlib
import dataclasses
import hashlib
import io
import json
import time

import numpy as np

import arc_meo_v5 as V5
from arc_meo_v5 import arc_meo_v5
from communication_model import RadioParameters, build_communication_library
from discrete_meo import alns, canonical_state, discrete_ga, memetic_ga_vnd, _available_bases
from scaled_instances import FLEET_BY_TASK_COUNT, expand_energy_library, expand_viewpoint_scene
from standard_alns import standard_alns
from windfarm_model import ROOT, JointMissionProblem, MissionParameters, UAVParameters, build_energy_library, load_scene

import init_guard  # amendment 4: termination guard for the population initialisers
init_guard.install()

FULL = ["ARC-MEO v5", "v5 without current", "Standard ALNS (equal FE)", "Standard ALNS (equal time)",
        "OR-Tools two-stage (equal time)", "ANS (native operators)", "Grounded Memetic GA-VND",
        "Memetic GA-VND", "DGA", "ARC-MEO v5 @10%", "v5 without current @10%"]


def run_method(name, problem, budget, seed, t_ref=None, population=30):
    """Return (result, runtime_s). ``t_ref`` is the ARC-MEO v5 runtime of the block."""
    t = time.perf_counter()
    if name == "ARC-MEO v5":
        r = arc_meo_v5(problem, population, budget, seed)
    elif name == "v5 without current":
        r = arc_meo_v5(problem, population, budget, seed, current=False)
    elif name == "ARC-MEO v5 @10%":
        r = arc_meo_v5(problem, population, max(population + 1, budget // 10), seed)
    elif name == "v5 without current @10%":
        r = arc_meo_v5(problem, population, max(population + 1, budget // 10), seed, current=False)
    elif name == "Standard ALNS (equal FE)":
        r = standard_alns(problem, population, budget, seed)
    elif name == "Standard ALNS (equal time)":
        r = standard_alns(problem, population, 10 ** 9, seed, time_limit_s=t_ref)
    elif name == "OR-Tools two-stage (equal time)":
        from ortools_two_stage import ortools_two_stage
        r = ortools_two_stage(problem, time_limit_s=max(1.0, t_ref), seed=seed)
    elif name == "ANS (native operators)":
        r = alns(problem, population, budget, seed, name=name)
    elif name == "Grounded Memetic GA-VND":
        r = memetic_ga_vnd(problem, population, budget, seed, name=name, grounded_initialization=True)
    elif name == "Memetic GA-VND":
        r = memetic_ga_vnd(problem, population, budget, seed, name=name, grounded_initialization=False)
    elif name == "DGA":
        r = discrete_ga(problem, population, budget, seed, name=name)
    else:
        raise ValueError(name)
    return r, time.perf_counter() - t


def row_from(result, runtime, **keys):
    s = result.best_solution
    return {**keys, "objective": s.objective, "feasible": int(s.feasible), "energy_kJ": s.total_energy_J / 1000,
            "makespan_min": s.makespan_s / 60, "balance_cv": s.balance_cv, "upload_s": s.total_upload_time_s,
            "upload_overrun_s": getattr(s, "upload_overrun_s", 0.0), "uav_count": s.uav_count,
            "violation_energy_J": s.energy_violation_J, "violation_time_s": s.time_violation_s,
            "uplink_violations": s.uplink_violation_count, "support_components": s.communication_components,
            "runtime_s": runtime, "evaluations": result.evaluations}


# ------------------------------------------------------------------ warm start
def repair_plan(state, problem):
    """Previous plan adapted to the new event: routes whose support point became
    unavailable move to the nearest (energy) unused available point."""
    routes = [list(r) for r in state.routes]; bases = list(state.bases)
    avail = _available_bases(problem)
    E = problem.library.energy_J; nb = problem.n_bases
    for k, b in enumerate(bases):
        if b in problem.unavailable_bases:
            free = [x for x in avail if x not in bases]
            if free:
                tasks = nb + np.asarray(routes[k], dtype=int)
                bases[k] = min(free, key=lambda x: float(E[x, tasks].sum() + E[tasks, x].sum()))
    return canonical_state(routes, bases)


def arc_meo_v5_warm(problem, previous_state, population, budget, seed):
    """ARC-MEO v5 whose initial population contains the repaired previous plan
    (replacing the last grounded member).  The frozen v5 code is not modified: the
    initialiser it calls is wrapped for the duration of this call only."""
    original = V5.grounded_initial_population

    def seeded(problem_, rng, size):
        pop = original(problem_, rng, size)
        if previous_state is not None:
            pop[-1] = repair_plan(previous_state, problem_)
        return pop
    V5.grounded_initial_population = seeded
    try:
        return arc_meo_v5(problem, population, budget, seed, name="ARC-MEO v5 (warm start)")
    finally:
        V5.grounded_initial_population = original


# ----------------------------------------------------------- weighted objective
class WeightedProblem(JointMissionProblem):
    """Objective with scaled weights on energy, makespan, balance and upload terms;
    constraints and the feasibility rule are unchanged."""

    def __init__(self, base: JointMissionProblem, w_energy=1.0, w_makespan=1.0, w_balance=1.0, w_upload=1.0):
        self.__dict__.update(base.__dict__)
        self.w = (w_energy, w_makespan, w_balance, w_upload)

    def decode(self, x):
        s = super().decode(x)
        v = (s.energy_violation_J / self.uav.usable_energy_J + s.time_violation_s / self.mission.max_sortie_time_s
             + s.capacity_violation + s.duplicate_base_violation + max(0, s.communication_components - 1)
             + s.uplink_violation_count)
        we, wm, wb, wu = self.w
        obj = (1000.0 * v + 7.5 * s.uav_count + 0.35 * s.unique_bases + we * s.total_energy_J / 1e6
               + wm * 0.55 * s.makespan_s / 1800.0 + wb * 0.65 * s.balance_cv + wu * 0.08 * s.total_upload_time_s / 60.0)
        return dataclasses.replace(s, objective=float(obj))


# ------------------------------------------------- builder with model overrides
def build_variant_problem(task_count, layout_variant=0, site_key="locust_ridge", *, wind_speed=5.0, wind_from=270.0,
                          uav_overrides=None, radio_overrides=None, payload_MB=20.0, min_rate=5.0):
    """Same construction as scaled_instances.build_scaled_problem, with overrides.
    The terrain library cache tag includes a hash of the UAV parameters, so a
    nominal library is never reused for altered physics."""
    fleet = FLEET_BY_TASK_COUNT[task_count]
    cand = max(10, fleet + 4)
    uav = dataclasses.replace(UAVParameters(), **(uav_overrides or {}))
    radio = dataclasses.replace(RadioParameters(), **(radio_overrides or {}))
    tag_hash = hashlib.sha256(json.dumps(dataclasses.asdict(uav), sort_keys=True).encode()).hexdigest()[:8]
    data_dir = ROOT / "data" / "sites" / site_key
    if not data_dir.exists() and site_key == "bear_creek":
        data_dir = ROOT / "data"
    mphys = MissionParameters(candidate_count=cand, wind_speed_mps=wind_speed, wind_from_deg=wind_from)
    with contextlib.redirect_stdout(io.StringIO()):
        scene = load_scene(mphys, data_directory=data_dir)
        lib = build_energy_library(scene, uav, mphys, wind_speed_mps=wind_speed, wind_from_deg=wind_from,
                                   keep_paths=False, cache_tag=f"{site_key}_c{cand}_u{tag_hash}")
    ex, parents, offsets = expand_viewpoint_scene(scene, task_count, layout_variant, wind_from_deg=wind_from)
    library = expand_energy_library(scene, lib, ex, parents, offsets, wind_from_deg=wind_from)
    comm = build_communication_library(ex, radio)
    mission = MissionParameters(inspection_time_s=30.0, inspection_power_W=610.0, max_sortie_time_s=1800.0,
                                min_uavs=fleet, max_uavs=fleet, candidate_count=len(ex.candidate_ids),
                                wind_speed_mps=wind_speed, wind_from_deg=wind_from,
                                max_tasks_per_uav=task_count // fleet, unique_base_per_uav=True,
                                min_uplink_rate_Mbps=min_rate, task_data_MB=payload_MB)
    return JointMissionProblem(ex, library, uav, mission, communication_rate_Mbps=comm.task_rate_Mbps,
                               base_link_available=comm.base_link_available)
