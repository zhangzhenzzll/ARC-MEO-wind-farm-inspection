"""Central paths for author-run ARC-MEO experiments.

Every experiment writes beneath ``ARC_MEO_OUTPUT_DIR`` when that environment
variable is set.  Otherwise the clean-package default is
``results/python_author_run``.  Keeping the output root outside source code and
input data prevents old reference CSV files from being mistaken for a fresh
author execution.
"""

from __future__ import annotations

import os
from pathlib import Path

from windfarm_model import ROOT


def _resolve_output_root() -> Path:
    configured = os.environ.get("ARC_MEO_OUTPUT_DIR", "").strip()
    if not configured:
        return ROOT / "results" / "python_author_run"
    path = Path(configured).expanduser()
    if not path.is_absolute():
        path = ROOT / path
    return path.resolve()


OUTPUT_ROOT = _resolve_output_root()
CONFIG_ROOT = ROOT / "config"
FREEZE_MANIFEST = CONFIG_ROOT / "arc_meo_freeze_manifest.json"


def ensure_output_root() -> Path:
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    return OUTPUT_ROOT
