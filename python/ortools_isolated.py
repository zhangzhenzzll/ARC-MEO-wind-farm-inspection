"""Run the OR-Tools two-stage baseline in a separate process (revision, amendment 2).

The OR-Tools C++ core can terminate the whole Python process on some inputs, which
silently killed pool workers in the first full run.  Here the baseline runs in a child
process: the child rebuilds the same instance from its block specification, runs
``ortools_two_stage`` and prints the plan as JSON; the parent scores the plan with the
common evaluator.  A crash or a timeout of the child is recorded as a failed OR-Tools
run and never affects the other methods of the block.  The reported runtime is the
child's own measurement of the ``ortools_two_stage`` call (same time limit as before).
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent


def _build(stage, spec):
    with contextlib.redirect_stdout(io.StringIO()):
        if stage == "S2":
            from site_instances import build_site_problem
            zone, _zi, views, layout, _run = spec
            p, _ = build_site_problem(zone, views, layout)
        else:
            from scaled_instances import build_scaled_problem
            n, layout, _run = spec
            p = build_scaled_problem(n, layout, site_key="locust_ridge" if stage == "S1" else "bear_creek")[3]
    return p


def run_ortools_isolated(stage, spec, seed, time_limit_s, problem):
    """Return (DiscreteResult, runtime_s); raise RuntimeError if the child fails."""
    from discrete_meo import DiscreteResult, canonical_state, evaluate_state
    arg = json.dumps({"stage": stage, "spec": list(spec), "seed": seed, "limit": float(time_limit_s)})
    env = dict(os.environ)
    try:
        cp = subprocess.run([sys.executable, str(Path(__file__).resolve()), arg], capture_output=True, text=True,
                            timeout=max(120.0, 4.0 * time_limit_s + 60.0), cwd=str(HERE.parent), env=env)
    except subprocess.TimeoutExpired:
        raise RuntimeError("OR-Tools child process timed out")
    lines = [l for l in cp.stdout.splitlines() if l.startswith("{")]
    if cp.returncode != 0 or not lines:
        tail = (cp.stderr or "").strip().splitlines()[-1:] or [""]
        raise RuntimeError(f"OR-Tools child process failed (exit code {cp.returncode}): {tail[0][:200]}")
    out = json.loads(lines[-1])
    state = canonical_state(out["routes"], out["bases"])
    sol = evaluate_state(problem, state)
    res = DiscreteResult(name="OR-Tools two-stage", best_state=state, best_solution=sol,
                         history=np.asarray([sol.objective]), feasible_history=np.asarray([]), evaluations=1,
                         operator_attempts=out["path"], operator_successes={}, vnd_evaluations=0)
    res.init_fallback = int(out.get("init_fallback", 0))
    return res, float(out["runtime_s"])


if __name__ == "__main__":
    sys.path.insert(0, str(HERE))
    a = json.loads(sys.argv[1])
    if os.environ.get("ARC_TEST_ORTOOLS_ABORT") == "1":     # test hook: simulate a native crash
        os.abort()
    p = _build(a["stage"], tuple(a["spec"]))
    import init_guard  # amendment 4
    init_guard.install()
    from ortools_two_stage import ortools_two_stage
    t = time.perf_counter()
    r = ortools_two_stage(p, time_limit_s=max(1.0, a["limit"]), seed=a["seed"])
    dt = time.perf_counter() - t
    st = r.best_state
    print(json.dumps({"routes": [list(map(int, x)) for x in st.routes], "bases": list(map(int, st.bases)),
                      "path": r.operator_attempts, "runtime_s": dt,
                      "init_fallback": sum(init_guard.TRIGGERED.values())}), flush=True)
