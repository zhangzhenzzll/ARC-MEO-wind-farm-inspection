#!/usr/bin/env python3
"""Authoritative revision run under evaluator v3 (see protocol/REVISION_RUN_V3_PROTOCOL.md).

    python python/revision_runner_v3.py --check            # Part 1: hashes, all v3 instances, certificate, timing
    python python/revision_runner_v3.py --quick            # smoke test (3 % budgets, a few blocks)
    python python/revision_runner_v3.py --workers 8        # Part 2: S1-S6 and S8 (resume-safe)
    python python/revision_runner_v3.py --resume --workers 8

Algorithms, seeds, budgets and methods are those of the evaluator-v2 run; only the cost
libraries change (python/evaluator_v3.py).  Additions registered before any v3 run:
  * every block saves the final plan of every method (support points and ordered routes);
  * every in-process method records its best-so-far trace (evaluation index, wall-clock
    time), used for time-to-target and equal-time analyses (no extra optimisation);
  * S2 instances are screened before optimisation by evaluator rule R4 and by the
    algorithm-independent certificate (python/instance_certificate.py);
  * S4 adds two harder events (Three-Base Outage, Severe Combined) and a warm-started
    Standard ALNS; S5 adds three conditions; S8 is a new constraint-tightness ladder with
    10x-budget best-known references (R4-12).
"""
from __future__ import annotations

import os
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import argparse
import contextlib
import csv
import dataclasses
import hashlib
import io
import json
import multiprocessing as mp
import platform
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
ROOT = HERE.parent

import evaluator_v3  # noqa: E402
evaluator_v3.install()
import revision_runner as R  # noqa: E402

# The output folder is passed to spawned worker processes through the environment.
OUT = Path(os.environ.get("ARC_V3_OUT", str(ROOT / "results" / "revision_run_v3")))
R.OUT = OUT

SENSITIVITY_V3 = dict(R.SENSITIVITY)
SENSITIVITY_V3.update({
    "path-loss exponents +5%": {"radio_overrides": {"pathloss_exponent_los": 2.2575, "pathloss_exponent_nlos": 2.8875}},
    "payload 400 MB": {"payload_MB": 400.0},
    "wind 12 m/s": {"wind_speed": 12.0},
})
EVENTS = evaluator_v3.EVENTS_V3
TIGHTNESS = {"L0 nominal": 1.00, "L1 x0.80": 0.80, "L2 x0.70": 0.70, "L3 x0.65": 0.65}
TIGHT_SPECS = [(n, lv, r) for n in (104, 156) for lv in TIGHTNESS for r in range(1, 6)]
REFERENCE_RUNS = (1, 2, 3)          # 10x-budget best-known references are run for these seeds only
V3_FILES = ["python/evaluator_v3.py", "python/safe_geometry.py", "python/terrain_candidate.py",
            "python/ortools_isolated_v3.py", "python/instance_certificate.py", "python/revision_runner_v3.py",
            "python/analyze_v3.py", "python/exact_cardinality_v3.py", "python/ortools_pickle_child.py"]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def quiet():
    return contextlib.redirect_stdout(io.StringIO())


def plan_json(state) -> str:
    return json.dumps({"b": [int(b) for b in state.bases], "r": [[int(t) for t in r] for r in state.routes]},
                      separators=(",", ":"))


# ------------------------------------------------------------------ tracing
class Tracer:
    """Counts every call of the common evaluator; records improvements of the best-so-far plan."""

    def __init__(self):
        import discrete_meo as F
        self.orig = F.evaluate_state
        self.reset()

    def reset(self):
        self.n = 0; self.best = None; self.t0 = time.perf_counter(); self.points = []

    def __call__(self, problem, state, *a, **k):
        from discrete_meo import quality_key
        sol = self.orig(problem, state, *a, **k)
        self.n += 1
        q = quality_key(problem, sol)
        if self.best is None or q < self.best:
            self.best = q
            self.points.append((self.n, round(time.perf_counter() - self.t0, 4), float(sol.objective), int(sol.feasible)))
        return sol

    def install(self):
        for mod in list(sys.modules.values()):
            if mod is not None and getattr(mod, "evaluate_state", None) is self.orig:
                setattr(mod, "evaluate_state", self)


def _write_rows(path: Path, rows: list[dict]):
    keys = list(dict.fromkeys(k for r in rows for k in r))
    tmp = path.with_suffix(".tmp")
    with open(tmp, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)
    tmp.replace(path)


def _trace_path(path: Path) -> Path:
    t = OUT / "traces" / path.parent.name
    t.mkdir(parents=True, exist_ok=True)
    return t / path.name


def _run_traced(tr, name, p, budget, seed, t_ref, keys, traces):
    from revision_methods import run_method
    tr.reset(); tr.install()
    r, dt = run_method(name, p, budget, seed, t_ref)
    traces += [{**keys, "method": name, "eval_call": k, "time_s": t, "best_objective": o, "best_feasible": f}
               for (k, t, o, f) in tr.points]
    traces.append({**keys, "method": name, "eval_call": tr.n, "time_s": round(dt, 4),
                   "best_objective": r.best_solution.objective, "best_feasible": int(r.best_solution.feasible),
                   "final": 1})
    return r, dt


# --------------------------------------------------------------- S1 / S2 / S6
def block_comparison_v3(task):
    stage, spec, seed, path, methods, frac = task
    from revision_methods import row_from
    import init_guard
    with quiet():
        if stage == "S2":
            from site_instances import build_site_problem
            zone, zi, views, layout, run = spec
            p, meta = build_site_problem(zone, views, layout)
            keys = {"site": zone.split("__")[0], "zone": zone, "views": views, "task_count": meta["task_count"],
                    "uav_count_K": meta["fleet_size"], "layout_variant": layout, "run": run}
        else:
            from scaled_instances import build_scaled_problem
            n, layout, run = spec
            site = "locust_ridge" if stage == "S1" else "bear_creek"
            p = build_scaled_problem(n, layout, site_key=site)[3]
            keys = {"site": site, "task_count": n, "layout_variant": layout, "run": run}
    budget = max(31, int(round(frac * 100 * p.n_tasks)))
    rows, traces, t_ref = [], [], None
    tr = Tracer()
    for name in methods:
        trig0 = sum(init_guard.TRIGGERED.values())
        try:
            if name.startswith("OR-Tools"):
                import ortools_isolated
                r, dt = ortools_isolated.run_ortools_isolated(stage, spec, seed, t_ref, p)
            else:
                r, dt = _run_traced(tr, name, p, budget, seed, t_ref, {"stage": stage, **keys, "seed": seed}, traces)
        except Exception as exc:  # noqa: BLE001 - only the OR-Tools child may fail without discarding the block
            if not name.startswith("OR-Tools"):
                raise
            rows.append({**rows[0], "method": name, "objective": float("nan"), "feasible": 0, "runtime_s": float("nan"),
                         "evaluations": 0, "error": repr(exc)[:300], "init_fallback": float("nan"), "plan": ""})
            continue
        if name == "ARC-MEO v5":
            t_ref = dt
        row = row_from(r, dt, stage=stage, seed=seed, method=name, budget=budget, evaluator="v3", **keys)
        row["max_battery_util"] = float(r.best_solution.route_energy_J.max() / p.uav.usable_energy_J)
        row["max_time_frac"] = float(r.best_solution.route_time_s.max() / p.mission.max_sortie_time_s)
        row["error"] = ("path=" + "+".join(sorted(r.operator_attempts))) if name.startswith("OR-Tools") else ""
        row["init_fallback"] = getattr(r, "init_fallback", 0) if name.startswith("OR-Tools") else \
            sum(init_guard.TRIGGERED.values()) - trig0
        row["plan"] = plan_json(r.best_state)
        rows.append(row)
    _write_rows(_trace_path(path), traces)
    _write_rows(path, rows)
    return path.name


# ------------------------------------------------------------------------ S4
def _standard_alns_warm(problem, previous_state, population, budget, seed):
    """Standard ALNS whose initial population contains the repaired previous plan (as for v5)."""
    import standard_alns as SA
    from revision_methods import repair_plan
    original = SA.grounded_initial_population

    def seeded(problem_, rng, size):
        pop = original(problem_, rng, size)
        if previous_state is not None:
            pop[-1] = repair_plan(previous_state, problem_)
        return pop
    SA.grounded_initial_population = seeded
    try:
        return SA.standard_alns(problem, population, budget, seed)
    finally:
        SA.grounded_initial_population = original


def block_dynamic_v3(task):
    run, path, frac = task
    from revision_methods import arc_meo_v5_warm, row_from, run_method
    import run_dynamic_replanning as D
    rows, prev_v5, prev_alns = [], None, None
    budget = max(31, int(round(frac * 5200)))
    seed = 930_000 + run
    for ei, ev in enumerate(EVENTS):
        with quiet():
            p, meta = D.event_problem(ev)
        common = dict(stage="S4", event=ev, event_index=ei, run=run, seed=seed, budget=budget, evaluator="v3",
                      unavailable_bases=" ".join(map(str, meta["unavailable_bases"])))

        def add(r, dt, method):
            row = row_from(r, dt, method=method, **common)
            row["max_battery_util"] = float(r.best_solution.route_energy_J.max() / p.uav.usable_energy_J)
            row["max_time_frac"] = float(r.best_solution.route_time_s.max() / p.mission.max_sortie_time_s)
            row["plan"] = plan_json(r.best_state)
            rows.append(row)
        t = time.perf_counter(); r = arc_meo_v5_warm(p, prev_v5, 30, budget, seed); add(r, time.perf_counter() - t, "ARC-MEO v5 (warm start)")
        new_v5 = r.best_state
        t = time.perf_counter(); r = _standard_alns_warm(p, prev_alns, 30, budget, seed); add(r, time.perf_counter() - t, "Standard ALNS (warm start)")
        new_alns = r.best_state
        t_ref = None
        for name in ("ARC-MEO v5", "Standard ALNS (equal FE)", "Standard ALNS (equal time)", "Grounded Memetic GA-VND",
                     "ANS (native operators)"):
            rr, dt = run_method(name, p, budget, seed, t_ref)
            if name == "ARC-MEO v5":
                t_ref = dt
            add(rr, dt, name + " (cold start)" if name == "ARC-MEO v5" else name)
        prev_v5, prev_alns = new_v5, new_alns
    _write_rows(path, rows)
    return path.name


# ------------------------------------------------------------------------ S5
def block_sensitivity_v3(task):
    cond, run, path, frac, skip_or = task
    from revision_methods import WeightedProblem, build_variant_problem, row_from, run_method
    cfg = dict(SENSITIVITY_V3[cond]); weights = cfg.pop("weights", None)
    with quiet():
        p = build_variant_problem(104, 0, **cfg)
    if weights:
        p = WeightedProblem(p, *weights)
    seed = 970_000 + run
    budget = max(31, int(round(frac * 100 * p.n_tasks)))
    rows, t_ref = [], None
    for name in ("ARC-MEO v5", "Standard ALNS (equal FE)", "Standard ALNS (equal time)", "Grounded Memetic GA-VND"):
        r, dt = run_method(name, p, budget, seed, t_ref)
        if name == "ARC-MEO v5":
            t_ref = dt
        st = r.best_state
        row = row_from(r, dt, stage="S5", condition=cond, run=run, seed=seed, method=name, budget=budget, evaluator="v3",
                       bases=" ".join(map(str, st.bases)), assignment=" ".join(f"{t}:{k}" for k, rt in enumerate(st.routes) for t in rt))
        row["max_battery_util"] = float(r.best_solution.route_energy_J.max() / p.uav.usable_energy_J)
        row["plan"] = plan_json(st)
        rows.append(row)
    _write_rows(path, rows)
    return path.name


# ------------------------------------------------------------------------ S8
def tightened(problem, factor):
    """Usable battery energy and sortie-time limit both scaled by `factor` (objective unchanged)."""
    from windfarm_model import JointMissionProblem
    uav = dataclasses.replace(problem.uav, usable_fraction=problem.uav.usable_fraction * factor)
    mission = dataclasses.replace(problem.mission, max_sortie_time_s=problem.mission.max_sortie_time_s * factor)
    return JointMissionProblem(problem.scene, problem.library, uav, mission, unavailable_bases=problem.unavailable_bases,
                               communication_rate_Mbps=problem.communication_rate_Mbps,
                               base_link_available=problem.base_link_available)


def block_tightness_v3(task):
    n, level, run, path, frac, skip_or = task
    from revision_methods import row_from, run_method
    from instance_certificate import certificate
    with quiet():
        from scaled_instances import build_scaled_problem
        base = build_scaled_problem(n, 0, site_key="locust_ridge")[3]
    p = tightened(base, TIGHTNESS[level])
    cert = certificate(p)
    seed = 990_000 + 100 * n + 20 * list(TIGHTNESS).index(level) + run
    budget = max(31, int(round(frac * 100 * p.n_tasks)))
    methods = ["ARC-MEO v5", "Standard ALNS (equal FE)", "Standard ALNS (equal time)", "ANS (native operators)",
               "Grounded Memetic GA-VND"]
    if run in REFERENCE_RUNS:
        methods += ["ARC-MEO v5 (10x budget)", "Standard ALNS (10x budget)"]
    rows, t_ref = [], None
    for name in methods:
        if name.endswith("(10x budget)"):
            base_name = "ARC-MEO v5" if name.startswith("ARC") else "Standard ALNS (equal FE)"
            r, dt = run_method(base_name, p, 10 * budget, seed + 500_000)
        else:
            r, dt = run_method(name, p, budget, seed, t_ref)
        if name == "ARC-MEO v5":
            t_ref = dt
        row = row_from(r, dt, stage="S8", site="locust_ridge", task_count=n, tightness=level, factor=TIGHTNESS[level],
                       run=run, seed=seed, method=name, budget=budget, evaluator="v3",
                       certificate=cert["status"], plan=plan_json(r.best_state))
        row["max_battery_util"] = float(r.best_solution.route_energy_J.max() / p.uav.usable_energy_J)
        row["max_time_frac"] = float(r.best_solution.route_time_s.max() / p.mission.max_sortie_time_s)
        rows.append(row)
    if not skip_or:
        try:
            r, dt = ortools_on_problem(p, max(1.0, t_ref), seed)
            rows.append(row_from(r, dt, stage="S8", site="locust_ridge", task_count=n, tightness=level,
                                 factor=TIGHTNESS[level], run=run, seed=seed, method="OR-Tools two-stage (equal time)",
                                 budget=budget, evaluator="v3", certificate=cert["status"], plan=plan_json(r.best_state)))
        except Exception as exc:  # noqa: BLE001
            rows.append({**rows[0], "method": "OR-Tools two-stage (equal time)", "objective": float("nan"), "feasible": 0,
                         "error": repr(exc)[:300], "plan": ""})
    _write_rows(path, rows)
    return path.name


def ortools_on_problem(problem, time_limit_s, seed):
    """OR-Tools two-stage on an arbitrary problem object, in a child process (a native abort cannot
    kill the worker; amendment 2).  The problem is passed as a pickle file."""
    import pickle
    import subprocess
    import tempfile
    from discrete_meo import DiscreteResult, canonical_state, evaluate_state
    import numpy as np
    with tempfile.NamedTemporaryFile(suffix=".pkl", delete=False) as fh:
        pickle.dump(problem, fh)
        pk = fh.name
    try:
        cp = subprocess.run([sys.executable, str(HERE / "ortools_pickle_child.py"), pk, str(time_limit_s), str(seed)],
                            capture_output=True, text=True, timeout=max(240.0, 4.0 * time_limit_s + 120.0),
                            cwd=str(ROOT), env=dict(os.environ))
    finally:
        os.unlink(pk)
    lines = [ln for ln in cp.stdout.splitlines() if ln.startswith("{")]
    if cp.returncode != 0 or not lines:
        tail = (cp.stderr or "").strip().splitlines()[-1:] or [""]
        raise RuntimeError(f"OR-Tools child failed (exit {cp.returncode}): {tail[0][:200]}")
    out = json.loads(lines[-1])
    state = canonical_state(out["routes"], out["bases"])
    sol = evaluate_state(problem, state)
    res = DiscreteResult(name="OR-Tools two-stage", best_state=state, best_solution=sol, history=np.asarray([sol.objective]),
                         feasible_history=np.asarray([]), evaluations=1, operator_attempts=out["path"],
                         operator_successes={}, vnd_evaluations=0)
    return res, float(out["runtime_s"])


def task_path(item):
    fn, task = item
    if fn is block_dynamic_v3:
        return task[1]
    if fn is block_sensitivity_v3:
        return task[2]
    if fn is block_tightness_v3:
        return task[3]
    return task[3]


R.task_path = task_path          # run_pool resolves output paths through this name


# --------------------------------------------------------------------- Part 1
def zone_keys():
    import site_zones
    reg = json.loads((ROOT / "config" / "new_sites_registration.json").read_text())
    z = []
    for site in sorted(reg["sites"]):
        z += site_zones.make_zones(site)
    return z


def check(args):
    """Hashes, every v3 instance, rule-R4 exclusions, certificate screening, library build times."""
    from instance_certificate import certificate
    (OUT / "logs").mkdir(parents=True, exist_ok=True)
    bad = [f for f, h in R.FROZEN.items() if sha(ROOT / f) != h]
    man2 = json.loads((ROOT / "config" / "evaluator_v2_manifest.json").read_text())
    bad += [f for f, h in man2["sha256"].items() if sha(ROOT / f) != h]
    reg = json.loads((ROOT / "config" / "new_sites_registration.json").read_text())
    for site, files in reg["sites"].items():
        for name, h in files.items():
            if sha(ROOT / "data" / "sites" / site / name) != h:
                bad.append(f"data/sites/{site}/{name}")
    man3 = ROOT / "config" / "evaluator_v3_manifest.json"
    if man3.exists():
        bad += [f for f, h in json.loads(man3.read_text())["sha256"].items() if sha(ROOT / f) != h]
    elif not args.quick:
        raise SystemExit("config/evaluator_v3_manifest.json missing: run REGISTER_V3.bat first")
    if bad:
        raise SystemExit(f"changed files: {bad}")
    import numpy, scipy
    info = {"utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "python": sys.version, "platform": platform.platform(),
            "processor": platform.processor(), "cpu_count": os.cpu_count(), "workers": args.workers,
            "numpy": numpy.__version__, "scipy": scipy.__version__, "evaluator": "v3",
            "thread_env": {k: os.environ.get(k) for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")}}
    try:
        import ortools
        info["ortools"] = ortools.__version__
    except ImportError:
        info["ortools"] = None
    (OUT / "RUN_METADATA.json").write_text(json.dumps(info, indent=1))
    rows, included = [], []
    print("Part 1: building every evaluator-v3 instance (sequential, cold in-memory caches)", flush=True)
    jobs = [("S1", ("locust_ridge", n, l)) for n in (52, 104, 156) for l in (0, 1, 2)]
    jobs += [("S6", ("bear_creek", n, l)) for n in (96, 144, 192) for l in (0, 1, 2)]
    zk = zone_keys()
    jobs += [("S2", (z, zi, v, l)) for zi, z in enumerate(zk) for v in (4, 8) for l in (0, 1, 2)]
    if args.quick:
        jobs = jobs[:2] + [j for j in jobs if j[0] == "S2"][:3]
    for stage, spec in jobs:
        evaluator_v3.TC.clear_memory_caches()
        rec = {"stage": stage}
        t = time.perf_counter()
        try:
            with quiet():
                if stage == "S2":
                    z, zi, v, l = spec
                    from site_instances import build_site_problem
                    p, meta = build_site_problem(z, v, l)
                    rec.update(zone=z, zone_index=zi, views=v, layout_variant=l)
                else:
                    site, n, l = spec
                    from scaled_instances import build_scaled_problem
                    _, _, _, p, meta = build_scaled_problem(n, l, site_key=site)
                    rec.update(zone=site, views=meta["views_per_turbine"], layout_variant=l)
            rec["build_s"] = round(time.perf_counter() - t, 3)
            for k in ("task_count", "fleet_size", "support_candidates", "unavailable_supports", "viewpoints_rejected",
                      "access_paths_repaired", "local_moves", "local_moves_repaired", "local_moves_via_anchor",
                      "grid_edges_blocked_by_turbines", "viewpoint_s", "terrain_library_s", "radio_library_s",
                      "total_library_s", "dropped_turbines", "obstacle_turbines"):
                if k in meta:
                    rec[k] = json.dumps(meta[k]) if isinstance(meta[k], (list, dict)) else meta[k]
            t = time.perf_counter(); c = certificate(p); rec["certificate_s"] = round(time.perf_counter() - t, 3)
            rec.update({f"cert_{k}": v for k, v in c.items()})
            rec["status"] = "included" if c["status"] != "proven infeasible" else f"excluded: proven infeasible ({c['reason']})"
        except evaluator_v3.InstanceExcluded as e:
            rec["status"] = f"excluded: rule R4 ({e})"
        except ValueError as e:
            rec["status"] = f"not instantiated: {e}"
        rows.append(rec)
        if stage == "S2" and rec["status"] == "included":
            included.append(spec)
        print(f"  {stage} {spec}: {rec['status'][:90]} ({rec.get('build_s', '-')} s)", flush=True)
    _write_rows(OUT / "instances_v3.csv", rows)
    s1bad = [r for r in rows if r["stage"] != "S2" and r["status"] != "included"]
    if s1bad:
        print(f"WARNING: S1/S6 instances not included: {s1bad}", flush=True)
    # S4 events and S5 conditions must be constructible
    import run_dynamic_replanning as D
    from revision_methods import build_variant_problem
    for ev in (EVENTS[:2] if args.quick else EVENTS):
        with quiet():
            D.event_problem(ev)
    for c in (list(SENSITIVITY_V3)[:2] if args.quick else SENSITIVITY_V3):
        cfg = {k: v for k, v in SENSITIVITY_V3[c].items() if k != "weights"}
        with quiet():
            build_variant_problem(104, 0, **cfg)
    print("Part 1 check finished: results/revision_run_v3/instances_v3.csv", flush=True)
    return included


def s2_instances():
    f = OUT / "instances_v3.csv"
    if not f.exists():
        raise SystemExit("run the Part 1 check first (RUN_V3_PART1_CHECK.bat)")
    with open(f) as fh:
        rows = list(csv.DictReader(fh))
    groups = {}
    for r in rows:
        # only included instances carry zone_index/views (amendment V3-1: rows that were not
        # instantiated or were excluded are skipped before parsing)
        if r["stage"] == "S2" and r["status"] == "included":
            groups.setdefault((r["zone"], int(r["zone_index"]), int(r["views"])), []).append(r)
    out = []
    for (z, zi, v), rs in sorted(groups.items(), key=lambda x: (x[0][1], x[0][2])):
        for r in sorted(rs, key=lambda r: int(r["layout_variant"])):
            if r["status"] == "included":
                out.append((z, zi, v, int(r["layout_variant"])))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=max(1, min(8, (os.cpu_count() or 2) - 2)))
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--check", action="store_true", help="Part 1 only")
    ap.add_argument("--skip-ortools", action="store_true")
    ap.add_argument("--stages", default="S1,S2,S3,S4,S5,S6,S8,S7")
    args = ap.parse_args()
    global OUT
    if args.quick:
        OUT = ROOT / "results" / "revision_run_v3_quick"
    os.environ["ARC_V3_OUT"] = str(OUT)
    R.OUT = OUT
    OUT.mkdir(parents=True, exist_ok=True); (OUT / "logs").mkdir(exist_ok=True)
    if args.check or args.quick:
        check(args)
        if args.check:
            return
    if not args.quick and OUT.exists() and not args.resume and any(OUT.glob("S*/*.csv")):
        raise SystemExit(f"{OUT} already contains results; use --resume")
    stages = args.stages.split(",")
    frac = 0.03 if args.quick else 1.0
    methods = list(__import__("revision_methods").FULL)
    if args.skip_ortools:
        methods.remove("OR-Tools two-stage (equal time)")
    tasks = []
    if "S1" in stages:
        (OUT / "S1").mkdir(exist_ok=True)
        for n, v, r in (R.LOCUST[:2] if args.quick else R.LOCUST):
            path = OUT / "S1" / f"N{n}_l{v}_r{r:02d}.csv"
            tasks.append((block_comparison_v3, ("S1", (n, v, r), 820_000 + 100 * n + 20 * v + r, path, methods, frac)))
    if "S2" in stages:
        (OUT / "S2").mkdir(exist_ok=True)
        inst = s2_instances()
        for z, zi, views, v in (inst[:2] if args.quick else inst):
            for r in ((1,) if args.quick else (1, 2, 3)):
                path = OUT / "S2" / f"{z}_v{views}_l{v}_r{r}.csv"
                tasks.append((block_comparison_v3, ("S2", (z, zi, views, v, r), 860_000 + 1000 * zi + 100 * views + 20 * v + r,
                                                    path, methods, frac)))
    if "S4" in stages:
        (OUT / "S4").mkdir(exist_ok=True)
        for r in ((1,) if args.quick else range(1, 11)):
            tasks.append((block_dynamic_v3, (r, OUT / "S4" / f"run{r:02d}.csv", frac)))
    if "S5" in stages:
        (OUT / "S5").mkdir(exist_ok=True)
        for c in (list(SENSITIVITY_V3)[:2] if args.quick else SENSITIVITY_V3):
            for r in ((1,) if args.quick else range(1, 11)):
                name = c.replace(" ", "_").replace("%", "pct").replace("/", "").replace("+", "plus").replace("-", "minus")
                tasks.append((block_sensitivity_v3, (c, r, OUT / "S5" / f"{name}_r{r:02d}.csv", frac, args.skip_ortools)))
    if "S6" in stages:
        (OUT / "S6").mkdir(exist_ok=True)
        for n, v, r in (R.DEV[:1] if args.quick else R.DEV):
            path = OUT / "S6" / f"N{n}_l{v}_r{r}.csv"
            tasks.append((block_comparison_v3, ("S6", (n, v, r), 650_000 + 100 * n + 20 * v + r, path, methods, frac)))
    if "S8" in stages:
        (OUT / "S8").mkdir(exist_ok=True)
        for n, lv, r in (TIGHT_SPECS[:1] if args.quick else TIGHT_SPECS):
            path = OUT / "S8" / f"N{n}_{lv.split()[0]}_r{r:02d}.csv"
            tasks.append((block_tightness_v3, (n, lv, r, path, frac, args.skip_ortools)))
    tasks = [t for t in tasks if not task_path(t).exists()]

    def weight(t):
        fn, task = t
        if fn is block_dynamic_v3:
            return 900
        if fn is block_tightness_v3:
            return 40 * task[0]
        if fn is block_sensitivity_v3:
            return 104
        spec = task[1]
        return spec[0] if isinstance(spec[0], int) else 12 * spec[2]
    tasks.sort(key=lambda t: -weight(t))
    if tasks:
        R.run_pool(tasks, args.workers, "v3 " + "/".join(s for s in stages if s not in ("S3", "S7")))
    if "S3" in stages:
        print("S3: exact validation (evaluator v3)", flush=True)
        import run_exact_revision
        run_exact_revision.feasible_exact_problem = evaluator_v3.feasible_exact_problem_v3
        if not (OUT / "S3" / "exact_runs.csv").exists():
            run_exact_revision.main(OUT / "S3", quick=args.quick)
        import exact_cardinality_v3
        exact_cardinality_v3.main(OUT / "S3", quick=args.quick)
    if "S7" in stages:
        print("S7: analysis", flush=True)
        import analyze_v3
        analyze_v3.main(OUT)
    print(f"finished; results in {OUT}", flush=True)


if __name__ == "__main__":
    mp.freeze_support()
    main()
