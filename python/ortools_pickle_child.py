"""Child process: OR-Tools two-stage baseline on a pickled problem (used by S8 of the v3 run)."""
import json
import pickle
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

if __name__ == "__main__":
    import init_guard  # amendment 4
    init_guard.install()
    with open(sys.argv[1], "rb") as fh:
        problem = pickle.load(fh)
    from ortools_two_stage import ortools_two_stage
    t = time.perf_counter()
    r = ortools_two_stage(problem, time_limit_s=float(sys.argv[2]), seed=int(sys.argv[3]))
    dt = time.perf_counter() - t
    st = r.best_state
    print(json.dumps({"routes": [list(map(int, x)) for x in st.routes], "bases": list(map(int, st.bases)),
                      "path": r.operator_attempts, "runtime_s": dt}), flush=True)
