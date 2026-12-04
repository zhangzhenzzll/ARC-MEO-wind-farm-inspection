#!/usr/bin/env python3
"""One-click author execution for the ARC-MEO TII Python evidence package."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import time
import webbrowser


ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
ALGORITHM = ROOT / "python" / "discrete_meo.py"
FREEZE = ROOT / "config" / "arc_meo_freeze_manifest.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def safe_name(value: str) -> str:
    allowed = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-.")
    if not value or any(character not in allowed for character in value):
        raise ValueError("Output name may contain only letters, digits, _, -, and .")
    if value in {".", ".."}:
        raise ValueError("Invalid output name")
    return value


def prepare_output(name: str, fresh: bool) -> tuple[Path, Path | None]:
    RESULTS.mkdir(parents=True, exist_ok=True)
    output = (RESULTS / safe_name(name)).resolve()
    require_parent = RESULTS.resolve()
    if output.parent != require_parent:
        raise RuntimeError("Output must be a direct child of the package results folder")
    archived = None
    if fresh and output.exists():
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        archive_root = RESULTS / "archive"
        archive_root.mkdir(parents=True, exist_ok=True)
        archived = archive_root / f"{output.name}_{stamp}"
        counter = 1
        while archived.exists():
            archived = archive_root / f"{output.name}_{stamp}_{counter}"
            counter += 1
        shutil.move(str(output), str(archived))
    output.mkdir(parents=True, exist_ok=True)
    return output, archived


class RunLog:
    def __init__(self, path: Path):
        self.path = path

    def write(self, message: str = "") -> None:
        print(message, flush=True)
        with self.path.open("a", encoding="utf-8") as stream:
            stream.write(message + "\n")


def run_step(
    index: int,
    total: int,
    title: str,
    command: list[str],
    environment: dict[str, str],
    log: RunLog,
) -> None:
    log.write(f"\n[{index}/{total}] {title}")
    log.write("COMMAND: " + " ".join(command))
    process = subprocess.Popen(
        command,
        cwd=ROOT,
        env=environment,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
    )
    assert process.stdout is not None
    for line in process.stdout:
        log.write(line.rstrip("\r\n"))
    return_code = process.wait()
    if return_code != 0:
        raise RuntimeError(f"Step failed ({return_code}): {title}")


def package_versions() -> dict[str, str]:
    names = ("numpy", "scipy", "pandas", "matplotlib", "seaborn", "Pillow")
    versions = {}
    for name in names:
        try:
            versions[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            versions[name] = "NOT INSTALLED"
    return versions


def source_manifest() -> dict[str, str]:
    selected = sorted((ROOT / "python").glob("*.py")) + [FREEZE]
    for site in ("bear_creek", "locust_ridge"):
        selected.append(ROOT / "data" / "sites" / site / "source_manifest.json")
        selected.append(ROOT / "data" / "sites" / site / "source_checksums.sha256")
    return {
        str(path.relative_to(ROOT)).replace("\\", "/"): sha256(path)
        for path in selected
    }


def verify_preflight() -> dict:
    if sys.version_info < (3, 11):
        raise RuntimeError("Python 3.11 or 3.12 is required")
    missing = [name for name, version in package_versions().items() if version == "NOT INSTALLED"]
    if missing:
        raise RuntimeError(
            "Missing Python packages: " + ", ".join(missing)
            + ". Run: python -m pip install -r requirements.txt"
        )
    freeze = json.loads(FREEZE.read_text(encoding="utf-8"))
    observed = sha256(ALGORITHM)
    if observed != freeze["discrete_meo_sha256"]:
        raise RuntimeError(
            "Frozen algorithm SHA-256 mismatch. Restore python/discrete_meo.py "
            "before running manuscript experiments."
        )
    for site in ("bear_creek", "locust_ridge"):
        for filename in (
            "turbines_uswtdb.csv",
            "dem_elevation_m.csv",
            "roads_osm.csv",
            "source_manifest.json",
        ):
            path = ROOT / "data" / "sites" / site / filename
            if not path.exists() or path.stat().st_size == 0:
                raise RuntimeError(f"Missing required GIS input: {path}")
    checksum_file = ROOT / "config" / "input_checksums.sha256"
    for line in checksum_file.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        expected, relative_path = line.split(maxsplit=1)
        source = ROOT / relative_path.strip()
        if not source.exists() or sha256(source) != expected:
            raise RuntimeError(f"GIS input checksum mismatch: {source}")
    return freeze


def full_commands() -> list[tuple[str, list[str]]]:
    py = sys.executable
    return [
        (
            "Bear Creek development and ablation suite (240 rows)",
            [
                py,
                "python/run_arc_v3_development.py",
                "--runs",
                "5",
                "--task-counts",
                "48,96",
                "--variants",
                "0,1,2",
                "--population",
                "30",
                "--budget-factor",
                "1.0",
                "--tag",
                "selection_fair",
            ],
        ),
        (
            "Locust Ridge paired cross-site suite (450 rows)",
            [
                py,
                "python/run_external_validation.py",
                "--runs",
                "10",
                "--task-counts",
                "52,104,156",
                "--variants",
                "0,1,2",
                "--population",
                "30",
            ],
        ),
        (
            "Two-sided paired statistics and Holm correction",
            [py, "python/analyze_external_validation.py"],
        ),
        (
            "Exact small-instance validation (100 rows)",
            [py, "python/run_exact_small_validation.py"],
        ),
        (
            "Event-triggered dynamic replanning (180 rows)",
            [py, "python/run_dynamic_replanning.py"],
        ),
        (
            "Sixteen-UAV stress suite (30 rows)",
            [py, "python/run_16uav_stress.py"],
        ),
        (
            "True per-evaluation convergence traces (150 full runs)",
            [
                py,
                "python/run_convergence_traces.py",
                "--task-count",
                "104",
                "--variants",
                "0,1,2",
                "--runs",
                "10",
                "--population",
                "30",
                "--checkpoints",
                "201",
            ],
        ),
        (
            "Seven manuscript tables and factual result summary",
            [py, "python/generate_submission_tables.py"],
        ),
        (
            "Sixteen publication figures in PNG/PDF/EPS",
            [py, "python/plot_ae_revision.py"],
        ),
        (
            "Outcome-independent integrity validation",
            [py, "python/validate_ae_revision.py"],
        ),
    ]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("FULL", "QUICK"), default="FULL")
    parser.add_argument("--output-name", default=None)
    parser.add_argument("--fresh", action="store_true")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--no-open", action="store_true")
    arguments = parser.parse_args()
    if arguments.fresh and arguments.resume:
        parser.error("Choose either --fresh or --resume, not both")

    default_name = (
        "python_author_run" if arguments.mode == "FULL" else "quick_smoke_author_run"
    )
    output_name = arguments.output_name or default_name
    fresh = not arguments.resume
    output, archived = prepare_output(output_name, fresh=fresh)
    log = RunLog(output / "RUN_CONSOLE.log")
    start = time.time()
    started = datetime.now(timezone.utc).astimezone().isoformat()
    try:
        freeze = verify_preflight()
        environment = os.environ.copy()
        environment["ARC_MEO_OUTPUT_DIR"] = str(output)
        mpl = ROOT / "cache" / "matplotlib"
        mpl.mkdir(parents=True, exist_ok=True)
        environment["MPLCONFIGDIR"] = str(mpl)
        environment.setdefault("PYTHONHASHSEED", "0")
        metadata = {
            "status": "RUNNING",
            "mode": arguments.mode,
            "started_local": started,
            "output_directory": str(output),
            "archived_previous_output": str(archived) if archived else None,
            "python": sys.version,
            "python_executable": sys.executable,
            "platform": platform.platform(),
            "machine": platform.machine(),
            "processor": platform.processor(),
            "package_versions": package_versions(),
            "random_seed_policy": (
                "Fixed paired seeds declared by each protocol; PYTHONHASHSEED=0"
            ),
            "algorithm_sha256": freeze["discrete_meo_sha256"],
            "source_and_input_manifest": source_manifest(),
        }
        metadata_path = output / "RUN_METADATA.json"
        metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")

        log.write("=" * 72)
        log.write("ARC-MEO CLEAN PYTHON AUTHOR RUN")
        log.write(f"Mode   : {arguments.mode}")
        log.write(f"Output : {output}")
        if archived:
            log.write(f"Backup : {archived}")
        log.write(f"Python : {sys.version.split()[0]}")
        log.write(f"SHA256 : {freeze['discrete_meo_sha256']}")
        log.write("=" * 72)

        commands = full_commands() if arguments.mode == "FULL" else [
            (
                "Short functional smoke test (not manuscript evidence)",
                [sys.executable, "python/quick_smoke_test.py"],
            )
        ]
        for index, (title, command) in enumerate(commands, start=1):
            run_step(index, len(commands), title, command, environment, log)

        metadata["status"] = "PASS" if arguments.mode == "FULL" else "PASS_QUICK"
        metadata["finished_local"] = datetime.now(timezone.utc).astimezone().isoformat()
        metadata["elapsed_seconds"] = time.time() - start
        metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")

        if arguments.mode == "FULL":
            run_step(
                len(commands) + 1,
                len(commands) + 1,
                "Local HTML results dashboard and file hashes",
                [sys.executable, "python/generate_result_dashboard.py"],
                environment,
                log,
            )
            dashboard = output / "OPEN_RESULTS.html"
            log.write("\n" + "=" * 72)
            log.write("FULL AUTHOR RUN COMPLETE — INTEGRITY STATUS: PASS")
            log.write(f"Open results: {dashboard}")
            log.write("=" * 72)
            if not arguments.no_open:
                webbrowser.open(dashboard.as_uri())
        else:
            log.write("QUICK TEST COMPLETE — this output is not manuscript evidence.")
        return 0
    except Exception as error:
        failed = {
            "status": "FAIL",
            "mode": arguments.mode,
            "started_local": started,
            "failed_local": datetime.now(timezone.utc).astimezone().isoformat(),
            "elapsed_seconds": time.time() - start,
            "error": f"{type(error).__name__}: {error}",
            "output_directory": str(output),
        }
        (output / "RUN_FAILURE.json").write_text(
            json.dumps(failed, indent=2), encoding="utf-8"
        )
        log.write(f"\nRUN FAILED: {type(error).__name__}: {error}")
        log.write("Partial output has been preserved for diagnosis.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
