"""Child process for the OR-Tools baseline under evaluator v3 (same as ortools_isolated.py,
but the instance builders are replaced by evaluator_v3 before the instance is rebuilt)."""
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import evaluator_v3  # noqa: E402

evaluator_v3.install()
runpy.run_path(str(HERE / "ortools_isolated.py"), run_name="__main__")
