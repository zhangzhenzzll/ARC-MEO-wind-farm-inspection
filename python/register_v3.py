#!/usr/bin/env python3
"""Write config/evaluator_v3_manifest.json ONCE, before any optimisation under evaluator v3.

It records the SHA-256 of every v3 file and of the v3 protocol, and the UTC time.  revision_runner_v3.py
refuses to run if any of these files changes afterwards.  Run it exactly once (REGISTER_V3.bat).
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES = ["python/evaluator_v3.py", "python/safe_geometry.py", "python/terrain_candidate.py",
         "python/ortools_isolated_v3.py", "python/ortools_pickle_child.py", "python/instance_certificate.py",
         "python/revision_runner_v3.py", "python/analyze_v3.py", "python/exact_cardinality_v3.py",
         "python/run_component_ablation_v3.py", "python/plot_convergence_v3.py", "python/post_comm_audit_v3.py",
         "python/post_robustness_v3.py", "python/energy_model_validation.py",
         "protocol/REVISION_RUN_V3_PROTOCOL.md"]


def main():
    target = ROOT / "config" / "evaluator_v3_manifest.json"
    if target.exists():
        sys.exit(f"{target} already exists; registration is write-once.")
    missing = [f for f in FILES if not (ROOT / f).exists()]
    if missing:
        sys.exit(f"missing files: {missing}")
    if any((ROOT / "results" / "revision_run_v3").glob("S*/*.csv")):
        sys.exit("results/revision_run_v3 already contains optimisation results; registration must precede them.")
    sha = {f: hashlib.sha256((ROOT / f).read_bytes()).hexdigest() for f in FILES}
    man = {"registered_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "sha256": sha,
           "statement": "Evaluator v3 and the v3 revision-run protocol are fixed before any optimisation under v3."}
    target.write_text(json.dumps(man, indent=1))
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    (ROOT / "protocol" / "REVISION_RUN_V3_PROTOCOL.sha256").write_text(
        f"{sha['protocol/REVISION_RUN_V3_PROTOCOL.md']}  protocol/REVISION_RUN_V3_PROTOCOL.md\n"
        f"{digest}  config/evaluator_v3_manifest.json\n")
    print(f"registered {len(FILES)} files at {man['registered_utc']}; manifest sha256 {digest}")


if __name__ == "__main__":
    main()
