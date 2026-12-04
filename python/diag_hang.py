"""Diagnose a stalled revision run without stopping it.

Writes results/revision_run/logs/diag_report.txt with: CPU use of every python process, the Python
stack of every python process (py-spy dump), block counts per stage, the newest result files,
the missing S2 blocks and the tail of errors.log.  Nothing is changed or stopped.
"""
from __future__ import annotations

import csv
import datetime
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "results" / "revision_run"
lines: list[str] = []


def p(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True)
    lines.append(s)


def main():
    import psutil
    p("diagnosis time:", datetime.datetime.now().isoformat(timespec="seconds"))
    me = os.getpid()
    parent = os.getppid()
    procs = [pr for pr in psutil.process_iter(["pid", "name", "cmdline", "create_time"])
             if (pr.info["name"] or "").lower().startswith("python") and pr.pid not in (me, parent)]
    for pr in procs:
        try:
            pr.cpu_percent(None)
        except Exception:  # noqa: BLE001
            pass
    p("total CPU % (5 s):", psutil.cpu_percent(interval=5))
    p("memory used %:", psutil.virtual_memory().percent)
    p("")
    p("python processes (pid, CPU % of one core, started, memory MB, command):")
    for pr in procs:
        try:
            p(pr.pid, round(pr.cpu_percent(None), 1),
              datetime.datetime.fromtimestamp(pr.info["create_time"]).strftime("%H:%M:%S"),
              round(pr.memory_info().rss / 2**20), " ".join(pr.info["cmdline"] or [])[:160])
        except Exception as exc:  # noqa: BLE001
            p(pr.pid, "error", exc)
    p("")
    spy = Path(sys.executable).parent / "py-spy.exe"
    spy_cmd = str(spy) if spy.exists() else "py-spy"
    for pr in procs:
        p("=" * 30, "py-spy dump pid", pr.pid)
        try:
            cp = subprocess.run([spy_cmd, "dump", "--pid", str(pr.pid)], capture_output=True, text=True, timeout=90)
            text = (cp.stdout or "") + (cp.stderr or "")
            for ln in text.splitlines()[:80]:
                p("   ", ln)
        except Exception as exc:  # noqa: BLE001
            p("    py-spy failed:", exc)
    p("")
    p("result files per stage:")
    for st in ("S1", "S2", "S3", "S4", "S5", "S6"):
        d = OUT / st
        if d.exists():
            files = sorted(d.glob("*.csv"), key=lambda f: f.stat().st_mtime)
            tmp = list(d.glob("*.tmp"))
            newest = datetime.datetime.fromtimestamp(files[-1].stat().st_mtime).strftime("%m-%d %H:%M:%S") if files else "-"
            p(f"  {st}: {len(files)} csv, {len(tmp)} tmp, newest {newest}")
    p("")
    p("newest 10 result files:")
    allf = sorted(OUT.glob("S*/*.csv"), key=lambda f: f.stat().st_mtime)[-10:]
    for f in allf:
        p("  ", datetime.datetime.fromtimestamp(f.stat().st_mtime).strftime("%m-%d %H:%M:%S"), f.parent.name + "/" + f.name)
    inst = OUT / "new_site_instances.csv"
    if inst.exists():
        with open(inst, newline="") as fh:
            rows = [r for r in csv.DictReader(fh) if r.get("status") == "included"]
        expected = [f"{r['zone']}_v{r['views']}_l{v}_r{run}.csv" for r in rows for v in (0, 1, 2) for run in (1, 2, 3)]
        missing = [e for e in expected if not (OUT / "S2" / e).exists()]
        p("")
        p(f"S2 expected {len(expected)}, missing {len(missing)}; first 40 missing:")
        for m in missing[:40]:
            p("  ", m)
    err = OUT / "logs" / "errors.log"
    p("")
    p("errors.log:", "present" if err.exists() else "absent")
    if err.exists():
        for ln in err.read_text(errors="replace").splitlines()[-40:]:
            p("   ", ln)


if __name__ == "__main__":
    try:
        main()
    finally:
        (OUT / "logs").mkdir(parents=True, exist_ok=True)
        (OUT / "logs" / "diag_report.txt").write_text("\n".join(lines), encoding="utf-8")
        print("\nreport written to results\\revision_run\\logs\\diag_report.txt")
