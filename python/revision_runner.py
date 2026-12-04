#!/usr/bin/env python3
"""One-command revision experiments (ARC-MEO v5, evaluator v2).

    python python/revision_runner.py --workers 8              # full run
    python python/revision_runner.py --resume --workers 8      # continue after interruption
    python python/revision_runner.py --quick --skip-ortools    # smoke test (minutes)

Stages (see protocol/REVISION_RUN_PROTOCOL.md):
  S0 checks: frozen hashes, OR-Tools, thread pinning, machine info, zone derivation,
     instance list and exclusions, terrain-library build times (sequential)
  S1 Locust Ridge cross-site: N = 52/104/156, layouts 0-2, runs 1-10 (90 blocks, original seeds)
  S2 new sites: every admissible zone x {4, 8} views, layouts 0-2, runs 1-3
  S3 exact validation (exhaustive optimum, 20 instances)
  S4 event-triggered replanning: cold start vs warm start (Locust Ridge N = 104)
  S5 sensitivity: wind, energy, radio, payload and objective weights (Locust Ridge N = 104)
  S6 development replication: Bear Creek N = 96/144/192 (27 blocks, Phase-1 seeds)
  S7 analysis: tables in results/revision_run/analysis
Each block runs its methods sequentially in one worker process (needed for the
equal-time comparisons); blocks run in parallel.  Every finished block is written
to its own CSV, so --resume skips completed blocks.
"""
from __future__ import annotations

import os
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import argparse
import contextlib
import csv
import hashlib
import io
import json
import multiprocessing as mp
import platform
import sys
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
ROOT = HERE.parent
OUT = ROOT / "results" / "revision_run"

LOCUST = [(n, v, r) for n in (52, 104, 156) for v in (0, 1, 2) for r in range(1, 11)]
DEV = [(n, v, r) for n in (96, 144, 192) for v in (0, 1, 2) for r in range(1, 4)]
EVENTS = ["Nominal", "RF Shadow", "Two-Base Outage", "Data Surge", "Combined Disturbance", "Recovery"]
SENSITIVITY = {
    "nominal": {},
    "wind 0 m/s": {"wind_speed": 0.0}, "wind 10 m/s": {"wind_speed": 10.0},
    "wind from 180 deg": {"wind_from": 180.0}, "wind from 90 deg": {"wind_from": 90.0},
    "hover power -20%": {"uav_overrides": {"hover_power_sea_level_W": 456.0}},
    "hover power +20%": {"uav_overrides": {"hover_power_sea_level_W": 684.0}},
    "drag coefficient -20%": {"uav_overrides": {"drag_coefficient": 0.64}},
    "drag coefficient +20%": {"uav_overrides": {"drag_coefficient": 0.96}},
    "path-loss exponents -10%": {"radio_overrides": {"pathloss_exponent_los": 1.935, "pathloss_exponent_nlos": 2.475}},
    "path-loss exponents +10%": {"radio_overrides": {"pathloss_exponent_los": 2.365, "pathloss_exponent_nlos": 3.025}},
    "NLOS penalty 10 dB": {"radio_overrides": {"terrain_nlos_penalty_dB": 10.0}},
    "NLOS penalty 18 dB": {"radio_overrides": {"terrain_nlos_penalty_dB": 18.0}},
    "payload 80 MB": {"payload_MB": 80.0}, "payload 200 MB": {"payload_MB": 200.0},
    "energy weight x0.5": {"weights": (0.5, 1, 1, 1)}, "energy weight x2": {"weights": (2, 1, 1, 1)},
    "makespan weight x0.5": {"weights": (1, 0.5, 1, 1)}, "makespan weight x2": {"weights": (1, 2, 1, 1)},
    "balance weight x0.5": {"weights": (1, 1, 0.5, 1)}, "balance weight x2": {"weights": (1, 1, 2, 1)},
}
FROZEN = {"python/arc_meo_v5.py": "e53d14e8de8d1420a8b49d4d5450a687c7b09deaebf12b64066f4821d6725fd6",
          "python/standard_alns.py": "169b8f7d7ed7ccbc0990358e29017bfe9bf22c98bf9ca4db8f57e101a1794340",
          "python/arc_meo_v4.py": "437cd9816477bfa2be36cec00252cf6c922a8766380a2b18983b964288db6363",
          "python/discrete_meo.py": "f18640309283bbe7c90f4ecceaebf452e1610f065062de0dfefee9fcff136284"}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def quiet():
    return contextlib.redirect_stdout(io.StringIO())


# ----------------------------------------------------------------- S0 checks
def stage0(args):
    (OUT / "logs").mkdir(parents=True, exist_ok=True)
    bad = [f for f, h in FROZEN.items() if sha(ROOT / f) != h]
    manifest = json.loads((ROOT / "config" / "evaluator_v2_manifest.json").read_text())
    bad += [f for f, h in manifest["sha256"].items() if sha(ROOT / f) != h]
    if bad:
        raise SystemExit(f"frozen file changed: {bad}")
    reg = json.loads((ROOT / "config" / "new_sites_registration.json").read_text())
    for site, files in reg["sites"].items():
        for name, h in files.items():
            if sha(ROOT / "data" / "sites" / site / name) != h:
                raise SystemExit(f"registered site data changed: {site}/{name}")
    if not args.skip_ortools:
        try:
            import ortools  # noqa: F401
        except ImportError:
            raise SystemExit("OR-Tools missing: run  python -m pip install ortools  (or use --skip-ortools)")
    import numpy, scipy
    info = {"utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "python": sys.version, "platform": platform.platform(),
            "processor": platform.processor(), "cpu_count": os.cpu_count(), "workers": args.workers,
            "numpy": numpy.__version__, "scipy": scipy.__version__, "thread_env": {k: os.environ.get(k) for k in
            ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")}, "quick": args.quick,
            "frozen_sha256": FROZEN, "evaluator_v2_manifest": manifest["sha256"],
            "new_sites_registration_sha256": reg["registration_sha256"]}
    try:
        import ortools
        info["ortools"] = ortools.__version__
    except ImportError:
        info["ortools"] = None
    (OUT / "RUN_METADATA.json").write_text(json.dumps(info, indent=1))
    # zones (deterministic derivation from registered data)
    import site_zones
    zone_keys = []
    for site in sorted(reg["sites"]):
        zone_keys += site_zones.make_zones(site)
    # instance list with the pre-specified exclusions, and library build times
    from site_instances import build_site_problem
    import numpy as np
    rows, instances = [], []
    for zi, z in enumerate(zone_keys):
        for views in (4, 8):
            rec = {"zone": z, "zone_index": zi, "views": views}
            try:
                t = time.perf_counter()
                with quiet():
                    p, meta = build_site_problem(z, views)
                rec.update(meta); rec["build_s"] = round(time.perf_counter() - t, 2)
                unreachable = int((~(p.communication_rate_Mbps >= p.mission.min_uplink_rate_Mbps).any(axis=0)).sum())
                rec["tasks_without_admissible_support"] = unreachable
                rec["status"] = "excluded: structurally infeasible (task without admissible support)" if unreachable else "included"
            except ValueError as e:
                rec["status"] = f"not instantiated: {e}"
            rows.append(rec)
            if rec["status"] == "included":
                instances.append((z, zi, views))
            print(f"  S0 {z} v={views}: {rec['status']}", flush=True)
    with open(OUT / "new_site_instances.csv", "w", newline="") as f:
        keys = sorted({k for r in rows for k in r})
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); [w.writerow({k: (json.dumps(v) if isinstance(v, list) else v) for k, v in r.items()}) for r in rows]
    # Locust / Bear Creek libraries (sequential build avoids cache races)
    from scaled_instances import build_scaled_problem
    for site, ns in (("locust_ridge", (52, 104, 156)), ("bear_creek", (96, 144, 192))):
        for n in ns:
            with quiet():
                build_scaled_problem(n, 0, site_key=site)
    for name, cfg in SENSITIVITY.items():
        if any(k in cfg for k in ("wind_speed", "wind_from", "uav_overrides")):
            from revision_methods import build_variant_problem
            build_variant_problem(104, 0, **{k: v for k, v in cfg.items() if k != "weights"})
    return instances


# ------------------------------------------------------------- block workers
def _write(path: Path, rows: list[dict]):
    tmp = path.with_suffix(".tmp")
    with open(tmp, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    tmp.replace(path)


def _methods(args):
    from revision_methods import FULL
    m = list(FULL)
    if args.skip_ortools:
        m.remove("OR-Tools two-stage (equal time)")
    return m


def block_comparison(task):
    """S1 / S2 / S6 block: every method on one instance and seed."""
    stage, spec, seed, path, methods, frac = task
    from revision_methods import row_from, run_method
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
            _, _, _, p, _ = build_scaled_problem(n, layout, site_key=site)
            keys = {"site": site, "task_count": n, "layout_variant": layout, "run": run}
    budget = max(31, int(round(frac * 100 * p.n_tasks)))
    rows, t_ref = [], None
    import init_guard
    for name in methods:
        trig0 = sum(init_guard.TRIGGERED.values())
        try:
            if name.startswith("OR-Tools"):
                from ortools_isolated import run_ortools_isolated
                r, dt = run_ortools_isolated(stage, spec, seed, t_ref, p)
            else:
                r, dt = run_method(name, p, budget, seed, t_ref)
        except Exception as exc:  # noqa: BLE001 - a failing baseline must not discard the block
            if not name.startswith("OR-Tools"):
                raise
            rows.append({**rows[0], "method": name, "objective": float("nan"), "feasible": 0,
                         "runtime_s": float("nan"), "evaluations": 0, "error": repr(exc)[:300],
                         "init_fallback": float("nan")})
            continue
        if name == "ARC-MEO v5":
            t_ref = dt
        row = row_from(r, dt, stage=stage, seed=seed, method=name, budget=budget, **keys)
        if name.startswith("OR-Tools"):
            row["error"] = "path=" + "+".join(sorted(r.operator_attempts))
            row["init_fallback"] = getattr(r, "init_fallback", 0)
        else:
            row["init_fallback"] = sum(init_guard.TRIGGERED.values()) - trig0
        rows.append(row)
    for r in rows:
        r.setdefault("error", "")
        r.setdefault("init_fallback", 0)
    _write(path, rows)
    return path.name


def block_dynamic(task):
    """S4: one run = the whole event sequence for one seed (warm start needs the previous plan)."""
    run, path, frac = task
    sys.path.insert(0, str(HERE))
    from revision_methods import arc_meo_v5_warm, row_from, run_method
    import run_dynamic_replanning as D
    import numpy as np
    rows, prev = [], None
    for ei, ev in enumerate(EVENTS):
        with quiet():
            p, _ = D.event_problem(ev)
        budget = max(31, int(round(frac * 5200)))
        seed = 930_000 + run
        t = time.perf_counter(); r = arc_meo_v5_warm(p, prev, 30, budget, seed); dtw = time.perf_counter() - t
        rows.append(row_from(r, dtw, stage="S4", event=ev, event_index=ei, run=run, seed=seed, method="ARC-MEO v5 (warm start)", budget=budget))
        prev_new = r.best_state
        t_ref = None
        for name in ("ARC-MEO v5", "Standard ALNS (equal FE)", "Standard ALNS (equal time)", "Grounded Memetic GA-VND", "ANS (native operators)"):
            rr, dt = run_method(name, p, budget, seed, t_ref)
            if name == "ARC-MEO v5":
                t_ref = dt
            rows.append(row_from(rr, dt, stage="S4", event=ev, event_index=ei, run=run, seed=seed, method=name + " (cold start)" if name == "ARC-MEO v5" else name, budget=budget))
        prev = prev_new
    _write(path, rows)
    return path.name


def block_sensitivity(task):
    cond, run, path, frac, skip_or = task
    from revision_methods import WeightedProblem, build_variant_problem, row_from, run_method
    cfg = dict(SENSITIVITY[cond]); weights = cfg.pop("weights", None)
    with quiet():
        p = build_variant_problem(104, 0, **cfg)
    if weights:
        p = WeightedProblem(p, *weights)
    seed = 970_000 + run
    budget = max(31, int(round(frac * 100 * p.n_tasks)))
    rows, t_ref = [], None
    for name in ("ARC-MEO v5", "Standard ALNS (equal time)", "Grounded Memetic GA-VND"):
        r, dt = run_method(name, p, budget, seed, t_ref)
        if name == "ARC-MEO v5":
            t_ref = dt
        st = r.best_state
        rows.append(row_from(r, dt, stage="S5", condition=cond, run=run, seed=seed, method=name, budget=budget,
                             bases=" ".join(map(str, st.bases)), assignment=" ".join(f"{t}:{k}" for k, rt in enumerate(st.routes) for t in rt)))
    _write(path, rows)
    return path.name


def safe(fn, task):
    try:
        return fn(task)
    except Exception:  # noqa: BLE001 - keep the pool alive, log and continue
        err = OUT / "logs" / "errors.log"
        with open(err, "a") as f:
            f.write(f"{time.ctime()} {fn.__name__} {task[:2]}\n{traceback.format_exc()}\n")
        return None


def _call(x):
    return safe(*x)


def task_path(item):
    fn, task = item
    if fn is block_dynamic:
        return task[1]
    if fn is block_sensitivity:
        return task[2]
    return task[3]


HEARTBEAT_S = 600


def run_pool(tasks, workers, label, max_rounds=3):
    """Process pool that survives abrupt worker deaths (e.g. a native-library abort).
    If a worker dies, the pool is rebuilt and every block without an output file is
    resubmitted; after ``max_rounds`` rebuilds the remaining blocks are logged.
    Amendment 6: no max_tasks_per_child (worker recycling deadlocked the executor on
    Python 3.12 after 8 x 20 = 160 blocks); a heartbeat line is printed every 10 min."""
    from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
    from concurrent.futures.process import BrokenProcessPool
    pending = [t for t in tasks if not task_path(t).exists()]
    total = len(pending); done = 0; t0 = time.time(); rnd = 0
    print(f"[{label}] {total} blocks to run", flush=True)
    if total <= 10:
        for item in pending:
            print(f"[{label}]   pending: {task_path(item).parent.name}/{task_path(item).name}", flush=True)
    while pending and rnd < max_rounds:
        rnd += 1
        broken = False
        with ProcessPoolExecutor(max_workers=workers) as ex:
            futs = {ex.submit(_call, t): t for t in pending}
            left = set(futs)
            last_done = time.time()
            while left and not broken:
                finished, left = wait(left, timeout=HEARTBEAT_S, return_when=FIRST_COMPLETED)
                if not finished:
                    alive = sum(1 for pr in (getattr(ex, "_processes", None) or {}).values() if pr.is_alive())
                    print(f"[{label}] heartbeat {time.strftime('%H:%M')}: {done}/{total} done, {alive} worker processes alive, "
                          f"last block finished {(time.time() - last_done) / 60:.0f} min ago", flush=True)
                    continue
                for f in finished:
                    try:
                        f.result()
                    except BrokenProcessPool:
                        broken = True
                        continue
                    done += 1; last_done = time.time()
                    if done % max(1, total // 20) == 0 or done == total:
                        el = time.time() - t0
                        print(f"[{label}] {done}/{total} done, {el / 60:.1f} min elapsed, ~{el / done * (total - done) / 60:.0f} min left", flush=True)
            if broken:
                ex.shutdown(wait=False, cancel_futures=True)
        pending = [t for t in pending if not task_path(t).exists()]
        if broken:
            msg = f"{time.ctime()} worker died abruptly; pool rebuilt (round {rnd}); {len(pending)} blocks resubmitted\n"
            print("[" + label + "] " + msg.strip(), flush=True)
            with open(OUT / "logs" / "errors.log", "a") as fh:
                fh.write(msg)
            done = total - len(pending)
        elif pending:
            break
    if pending:
        with open(OUT / "logs" / "errors.log", "a") as fh:
            for t in pending:
                fh.write(f"{time.ctime()} block not completed: {task_path(t).name}\n")
        print(f"[{label}] {len(pending)} blocks could not be completed (see logs/errors.log)", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=max(1, min(8, (os.cpu_count() or 2) - 2)))
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--quick", action="store_true", help="tiny smoke test")
    ap.add_argument("--skip-ortools", action="store_true")
    ap.add_argument("--stages", default="S1,S2,S3,S4,S5,S6,S7")
    args = ap.parse_args()
    global OUT
    if args.quick:
        OUT = ROOT / "results" / "revision_quick"
    if OUT.exists() and not args.resume and any(OUT.glob("S*/*.csv")):
        raise SystemExit(f"{OUT} already contains results; use --resume or move the folder")
    stages = args.stages.split(",")
    frac = 0.03 if args.quick else 1.0
    print("S0: checks, zones, instance list, terrain libraries", flush=True)
    instances = stage0(args)
    methods = _methods(args)
    tasks = []
    if "S1" in stages:
        (OUT / "S1").mkdir(exist_ok=True)
        sel = LOCUST[:2] if args.quick else LOCUST
        for n, v, r in sel:
            path = OUT / "S1" / f"N{n}_l{v}_r{r:02d}.csv"
            if not path.exists():
                tasks.append((block_comparison, ("S1", (n, v, r), 820_000 + 100 * n + 20 * v + r, path, methods, frac)))
    if "S2" in stages:
        (OUT / "S2").mkdir(exist_ok=True)
        sel = instances[:2] if args.quick else instances
        for z, zi, views in sel:
            for v in ((0,) if args.quick else (0, 1, 2)):
                for r in ((1,) if args.quick else (1, 2, 3)):
                    path = OUT / "S2" / f"{z}_v{views}_l{v}_r{r}.csv"
                    if not path.exists():
                        tasks.append((block_comparison, ("S2", (z, zi, views, v, r), 860_000 + 1000 * zi + 100 * views + 20 * v + r, path, methods, frac)))
    if "S4" in stages:
        (OUT / "S4").mkdir(exist_ok=True)
        for r in ((1,) if args.quick else range(1, 11)):
            path = OUT / "S4" / f"run{r:02d}.csv"
            if not path.exists():
                tasks.append((block_dynamic, (r, path, frac)))
    if "S5" in stages:
        (OUT / "S5").mkdir(exist_ok=True)
        conds = list(SENSITIVITY)[:3] if args.quick else list(SENSITIVITY)
        for c in conds:
            for r in ((1,) if args.quick else range(1, 11)):
                path = OUT / "S5" / f"{c.replace(' ', '_').replace('%', 'pct').replace('/', '')}_r{r:02d}.csv"
                if not path.exists():
                    tasks.append((block_sensitivity, (c, r, path, frac, args.skip_ortools)))
    if "S6" in stages:
        (OUT / "S6").mkdir(exist_ok=True)
        sel = DEV[:1] if args.quick else DEV
        for n, v, r in sel:
            path = OUT / "S6" / f"N{n}_l{v}_r{r}.csv"
            if not path.exists():
                tasks.append((block_comparison, ("S6", (n, v, r), 650_000 + 100 * n + 20 * v + r, path, methods, frac)))
    # longest blocks first for better load balance
    def weight(t):
        fn, task = t
        if fn is block_dynamic:
            return 600
        if fn is block_sensitivity:
            return 104
        spec = task[1]
        return spec[0] if isinstance(spec[0], int) else 12 * spec[2]
    tasks.sort(key=lambda t: -weight(t))
    if tasks:
        run_pool(tasks, args.workers, "S1/S2/S4/S5/S6")
    if "S3" in stages:
        print("S3: exact validation", flush=True)
        import run_exact_revision
        run_exact_revision.main(OUT / "S3", quick=args.quick)
    if "S7" in stages:
        print("S7: analysis", flush=True)
        import revision_analysis
        revision_analysis.main(OUT)
    print(f"finished; results in {OUT}", flush=True)


if __name__ == "__main__":
    mp.freeze_support()
    main()
