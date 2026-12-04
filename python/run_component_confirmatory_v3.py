#!/usr/bin/env python3
"""S10: pre-registered single-component test of the two uses of the current at N >= 100 (evaluator v3).

Protocol: protocol/COMPONENT_CONFIRMATORY_S10_PROTOCOL.md (registered before any optimisation run).

    python python/run_component_confirmatory_v3.py --check        # hashes + instance list, no optimiser
    python python/run_component_confirmatory_v3.py --workers 8    # run (resume-safe)
    python python/run_component_confirmatory_v3.py --quick        # smoke test (separate folder)

Per block and budget (0.1F primary, F secondary; same seed for all variants, common random numbers), the
ablation copy of ARC-MEO v5 (python/arc_meo_v5_ablation.py, verified to reproduce ARC-MEO v5 in all 234
block-budget pairs of the component ablation) with:
    v5 copy | no CRR current | no branch current | no current (both)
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
import platform
import sys
import time
import traceback
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

VARIANTS = {"v5 copy": {}, "no CRR current": {"crr_current": False}, "no branch current": {"branch_current": False},
            "no current (both)": {"crr_current": False, "branch_current": False}}
BUDGETS = (("10%", 0.1), ("100%", 1.0))
SEED_BASE = 1_410_000
# Fixed instance list (protocol section 3).  Held-out zones: 12 viewpoints per turbine, rotor phases not used before;
# zones proven infeasible by the certificate are listed and not optimised.
ZONES = ["beech_ridge__z3", "beech_ridge__z5", "beech_ridge__z7", "bingham__z8", "north_sky_river__z2",
         "north_sky_river__z4", "north_sky_river__z5", "north_sky_river__z6", "north_sky_river__z7",
         "north_sky_river__z8", "north_sky_river__z9"]
ZONE_LAYOUTS = (5, 6)          # rotor phases 85 and 102 deg: not used in any earlier run
ZONE_RUNS = (1, 2)
LR_SIZES = (104, 156)
LR_LAYOUTS = (6, 7)            # 102 and 119 deg
LR_RUNS = (1, 2, 3, 4, 5, 6)
# Hard check: the algorithm/evaluator/geometry files must equal the versions frozen for the v3 revision run
# (revision_runner.FROZEN, config/evaluator_v2_manifest.json, config/evaluator_v3_manifest.json), and the S10
# files must equal config/component_confirmatory_s10_manifest.json.  Soft check (hash recorded, warning only):
# helper modules that are not in any earlier manifest; they are the copies used for the v3 revision run.
S9_FILES = ["python/run_component_confirmatory_v3.py", "python/analyze_component_confirmatory_v3.py",
            "protocol/COMPONENT_CONFIRMATORY_S10_PROTOCOL.md", "python/arc_meo_v5_ablation.py"]
SOFT_FILES = ["python/revision_methods.py", "python/site_zones.py"]
NOT_USED = {"python/revision_runner_v3.py", "python/analyze_v3.py"}     # not imported by S10
MANIFEST = ROOT / "config" / "component_confirmatory_s10_manifest.json"


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def instances():
    """[(instance_id, kind, site, views_or_N, layout)] in registered order."""
    out = []
    for z in ZONES:
        for l in ZONE_LAYOUTS:
            out.append((len(out), "zone", z, 12, l))
    for n in LR_SIZES:
        for l in LR_LAYOUTS:
            out.append((len(out), "scaled", "locust_ridge", n, l))
    return out


def blocks():
    out = []
    for iid, kind, site, v, l in instances():
        for r in (ZONE_RUNS if kind == "zone" else LR_RUNS):
            out.append(dict(instance_id=iid, kind=kind, site=site, size=v, layout=l, run=r,
                            seed=SEED_BASE + 1000 * iid + r))
    return out


def build(kind, site, size, layout):
    import evaluator_v3
    evaluator_v3.install()
    with contextlib.redirect_stdout(io.StringIO()):
        if kind == "zone":
            from site_instances import build_site_problem
            p, meta = build_site_problem(site, size, layout)
        else:
            from scaled_instances import build_scaled_problem
            _, _, _, p, meta = build_scaled_problem(size, layout, site_key=site)
    return p, meta


def plan_json(state):
    return json.dumps({"b": [int(b) for b in state.bases], "r": [[int(t) for t in r] for r in state.routes]},
                      separators=(",", ":"))


def write_rows(path: Path, rows):
    keys = list(dict.fromkeys(k for r in rows for k in r))
    tmp = path.with_suffix(".tmp")
    with open(tmp, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)
    tmp.replace(path)


def block_path(out: Path, b) -> Path:
    tag = b["site"] if b["kind"] == "zone" else f"{b['site']}_N{b['size']}"
    return out / "blocks" / f"I{b['instance_id']:02d}_{tag}_l{b['layout']}_r{b['run']}.csv"


def run_block(args):
    b, out, frac = args
    path = block_path(Path(out), b)
    try:
        import evaluator_v3
        from instance_certificate import certificate
        import revision_methods  # noqa: F401  (installs the amendment-4 initialiser guard, as in the ablation)
        from revision_methods import row_from
        keys = dict(stage="S10", instance_id=b["instance_id"], kind=b["kind"], site=b["site"].split("__")[0],
                    zone=b["site"], layout_variant=b["layout"], run=b["run"], seed=b["seed"], evaluator="v3")
        try:
            p, meta = build(b["kind"], b["site"], b["size"], b["layout"])
        except evaluator_v3.InstanceExcluded as e:
            write_rows(path, [dict(keys, status=f"excluded: rule R4 ({e})")]); return path.name
        cert = certificate(p)
        keys.update(task_count=p.n_tasks, uav_count_K=meta.get("fleet_size"), views=meta.get("views_per_turbine", b["size"]))
        if cert["status"] == "proven infeasible":
            write_rows(path, [dict(keys, status=f"excluded: proven infeasible ({cert.get('reason')})")]); return path.name
        from arc_meo_v5_ablation import arc_meo_v5_ablation
        full = max(31, int(round(frac * 100 * p.n_tasks)))
        rows = []
        for blabel, bf in BUDGETS:
            budget = max(31, full // 10) if bf < 1 else full
            for name, kw in VARIANTS.items():
                t0 = time.perf_counter()
                r = arc_meo_v5_ablation(p, 30, budget, b["seed"], name=name, **kw)
                row = row_from(r, time.perf_counter() - t0, method=name, budget_fraction=blabel, budget=budget,
                               status="included", **keys)
                row["plan"] = plan_json(r.best_state)
                rows.append(row)
        write_rows(path, rows)
        return path.name
    except Exception:
        with open(Path(out) / "logs" / "errors.log", "a") as fh:
            fh.write(f"{time.ctime()} {path.name}\n{traceback.format_exc()}\n")
        raise


def registered_hashes():
    import revision_runner as R
    reg = dict(R.FROZEN)
    for m in ("evaluator_v2_manifest.json", "evaluator_v3_manifest.json"):
        reg.update(json.loads((ROOT / "config" / m).read_text())["sha256"])
    if not MANIFEST.exists():
        raise SystemExit(f"{MANIFEST} missing")
    reg.update(json.loads(MANIFEST.read_text())["sha256"])
    return {f: h for f, h in reg.items() if f not in NOT_USED}


def verify(quick=False):
    reg = registered_hashes()
    bad = [f for f, h in reg.items() if not (ROOT / f).exists() or sha(ROOT / f) != h]
    soft = {f: sha(ROOT / f) for f in SOFT_FILES if (ROOT / f).exists()}
    snap = json.loads(MANIFEST.read_text()).get("soft_sha256_at_registration", {})
    for f, h in soft.items():
        if snap.get(f) not in (None, h):
            print(f"NOTE: {f} differs from the registration snapshot (hash recorded in RUN_METADATA.json)", flush=True)
    if bad:
        msg = f"files differ from the registered versions: {bad}"
        if quick:
            print("WARNING (quick mode): " + msg, flush=True)
        else:
            raise SystemExit(msg)
    return {"verified": sorted(reg), "soft_sha256": soft}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=max(1, min(8, (os.cpu_count() or 2) - 2)))
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--register", action="store_true", help="write the manifest (done once, before any run)")
    a = ap.parse_args()
    if a.register:
        MANIFEST.write_text(json.dumps({"registered_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                                        "sha256": {f: sha(ROOT / f) for f in S9_FILES},
                                        "soft_sha256_at_registration": {f: sha(ROOT / f) for f in SOFT_FILES}},
                                       indent=1))
        print("registered", MANIFEST); return
    ver = verify(a.quick)
    out = ROOT / "results" / ("component_confirmatory_v3_quick" if a.quick else "component_confirmatory_v3")
    (out / "blocks").mkdir(parents=True, exist_ok=True); (out / "logs").mkdir(exist_ok=True)
    bl = blocks()
    if a.check:
        rows = []
        for iid, kind, site, v, l in instances():
            t = time.perf_counter()
            try:
                p, meta = build(kind, site, v, l)
                from instance_certificate import certificate
                c = certificate(p)
                rows.append(dict(instance_id=iid, kind=kind, site=site, size=v, layout=l, task_count=p.n_tasks,
                                 K=meta.get("fleet_size"), certificate=c["status"], build_s=round(time.perf_counter() - t, 2)))
            except Exception as e:  # noqa: BLE001
                rows.append(dict(instance_id=iid, kind=kind, site=site, size=v, layout=l, certificate=f"excluded: {e}"))
            print(rows[-1], flush=True)
        write_rows(out / "instances_check.csv", rows)
        print(f"{len(bl)} blocks registered; check written to {out / 'instances_check.csv'}"); return
    if a.quick:
        bl = [x for x in bl if x["kind"] == "scaled" and x["size"] == 104][:2]
    info = {"utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "python": sys.version,
            "platform": platform.platform(), "cpu_count": os.cpu_count(), "workers": a.workers, **ver}
    (out / "RUN_METADATA.json").write_text(json.dumps(info, indent=1))
    frac = 0.03 if a.quick else 1.0
    todo = [x for x in bl if not block_path(out, x).exists()]
    todo.sort(key=lambda x: -(x["size"] * (12 if x["kind"] == "zone" else 1)))   # largest first
    print(f"S10: {len(bl)} registered blocks, {len(todo)} to run, {a.workers} workers", flush=True)
    t0 = time.time(); done = 0
    with ProcessPoolExecutor(max_workers=a.workers) as ex:
        futs = {ex.submit(run_block, (x, str(out), frac)): x for x in todo}
        left = set(futs)
        while left:
            fin, left = wait(left, timeout=600, return_when=FIRST_COMPLETED)
            if not fin:
                print(f"heartbeat {time.strftime('%H:%M')}: {done}/{len(todo)} done", flush=True); continue
            for f in fin:
                try:
                    name = f.result(); done += 1
                    el = time.time() - t0
                    print(f"[{done}/{len(todo)}] {name}  {el / 60:.1f} min, ~{el / done * (len(todo) - done) / 60:.0f} min left",
                          flush=True)
                except Exception as e:  # noqa: BLE001
                    print(f"ERROR in a block ({type(e).__name__}); see logs/errors.log; rerun to resume", flush=True)
    complete = all(block_path(out, x).exists() for x in bl)
    print("S10 finished" if complete else "S10 incomplete: rerun to resume", flush=True)
    sys.exit(0 if complete else 1)


if __name__ == "__main__":
    main()
