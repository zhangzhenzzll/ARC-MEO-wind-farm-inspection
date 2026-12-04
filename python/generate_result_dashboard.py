#!/usr/bin/env python3
"""Build a self-contained local index for inspecting author-run evidence."""

from __future__ import annotations

import hashlib
import html
import json
from pathlib import Path

import pandas as pd

from experiment_paths import OUTPUT_ROOT


BASE = OUTPUT_ROOT


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def relative(path: Path) -> str:
    return path.relative_to(BASE).as_posix()


def table_preview(path: Path, rows: int = 12) -> str:
    frame = pd.read_csv(path).head(rows)
    return frame.to_html(index=False, border=0, classes="data-table")


def main() -> None:
    validation_path = BASE / "validation_report.json"
    validation = json.loads(validation_path.read_text(encoding="utf-8"))
    observations = validation["observed_outcomes_not_pass_conditions"]
    checks = validation["checks"]

    figures = sorted((BASE / "figures").glob("Fig*.png"))
    figure_cards = []
    for path in figures:
        pdf = path.with_suffix(".pdf")
        eps = path.with_suffix(".eps")
        title = path.stem.replace("_", " ")
        figure_cards.append(
            f"""
            <article class="figure-card">
              <h3>{html.escape(title)}</h3>
              <a href="{relative(pdf)}"><img src="{relative(path)}" alt="{html.escape(title)}"></a>
              <p><a href="{relative(path)}">PNG</a> · <a href="{relative(pdf)}">PDF</a> · <a href="{relative(eps)}">EPS</a></p>
            </article>
            """
        )

    table_sections = []
    for path in sorted((BASE / "tables").glob("Table*.csv")):
        table_sections.append(
            f"""
            <details>
              <summary>{html.escape(path.name)}</summary>
              <p><a href="{relative(path)}">Open complete CSV</a></p>
              <div class="table-wrap">{table_preview(path)}</div>
            </details>
            """
        )

    raw_files = sorted(
        path for path in BASE.rglob("*")
        if path.is_file()
        and path.name not in {
            "OPEN_RESULTS.html",
            "RESULT_FILE_MANIFEST_SHA256.csv",
            "RUN_CONSOLE.log",
        }
    )
    manifest = pd.DataFrame(
        [
            {
                "relative_path": relative(path),
                "bytes": path.stat().st_size,
                "sha256": sha256(path),
            }
            for path in raw_files
        ]
    )
    manifest.to_csv(BASE / "RESULT_FILE_MANIFEST_SHA256.csv", index=False)

    raw_links = []
    for directory in (
        "development",
        "external_validation",
        "exact_validation",
        "dynamic_replanning",
        "stress_16uav",
        "convergence",
    ):
        files = sorted((BASE / directory).glob("*"))
        links = " · ".join(
            f'<a href="{relative(path)}">{html.escape(path.name)}</a>'
            for path in files
            if path.suffix.lower() in {".csv", ".json"}
        )
        raw_links.append(f"<li><strong>{directory}</strong>: {links}</li>")

    document = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>ARC-MEO Python Author-Run Evidence</title>
<style>
:root {{ --blue:#0072B2; --ink:#17212b; --muted:#5d6975; --line:#d9e1e8; --paper:#f5f7f9; }}
* {{ box-sizing:border-box; }}
body {{ margin:0; background:var(--paper); color:var(--ink); font:15px/1.5 Arial,sans-serif; }}
header {{ padding:34px max(5vw,28px); background:linear-gradient(135deg,#0c2538,#075985); color:white; }}
header h1 {{ margin:0 0 8px; font-size:29px; }}
header p {{ margin:0; opacity:.9; }}
main {{ max-width:1500px; margin:auto; padding:26px; }}
.status {{ display:inline-block; padding:5px 12px; border-radius:999px; background:#d9f7e8; color:#11683e; font-weight:700; }}
.cards {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(210px,1fr)); gap:14px; margin:18px 0 30px; }}
.metric {{ background:white; border:1px solid var(--line); border-radius:12px; padding:17px; box-shadow:0 3px 12px #2030400d; }}
.metric b {{ display:block; color:var(--blue); font-size:24px; }}
h2 {{ margin-top:34px; border-bottom:2px solid var(--blue); padding-bottom:7px; }}
.figures {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(420px,1fr)); gap:18px; }}
.figure-card {{ background:white; border:1px solid var(--line); border-radius:12px; padding:14px; }}
.figure-card h3 {{ margin:0 0 9px; font-size:16px; }}
.figure-card img {{ width:100%; height:320px; object-fit:contain; background:white; }}
a {{ color:#075ea6; }}
details {{ background:white; border:1px solid var(--line); border-radius:10px; margin:10px 0; padding:12px; }}
summary {{ cursor:pointer; font-weight:700; }}
.table-wrap {{ overflow:auto; }}
.data-table {{ border-collapse:collapse; width:100%; font-size:12px; }}
.data-table th,.data-table td {{ border-bottom:1px solid var(--line); padding:6px 8px; text-align:right; white-space:nowrap; }}
.data-table th:first-child,.data-table td:first-child {{ text-align:left; }}
.boundary {{ padding:16px 18px; border-left:5px solid #d97706; background:#fff8e8; }}
footer {{ color:var(--muted); margin:36px 0 12px; }}
</style>
</head>
<body>
<header><h1>ARC-MEO Python Author-Run Evidence</h1><p>Raw data, statistical tables, and publication figures generated on this computer.</p></header>
<main>
<p><span class="status">Integrity status: {html.escape(validation['status'])}</span></p>
<p>{html.escape(validation['status_meaning'])}</p>
<section class="cards">
  <div class="metric"><b>{checks['total_optimizer_result_rows']}</b>optimizer result rows</div>
  <div class="metric"><b>{checks['external_paired_blocks']}</b>cross-site paired blocks</div>
  <div class="metric"><b>{observations['arc_external_mean_rank']:.3f}</b>ARC-MEO cross-site mean rank</div>
  <div class="metric"><b>{100*observations['arc_external_feasible_rate']:.1f}%</b>ARC-MEO cross-site feasibility</div>
  <div class="metric"><b>{checks['figures_each_png_pdf_eps']}</b>figures × 3 formats</div>
  <div class="metric"><b>{checks['manuscript_tables']}</b>manuscript tables</div>
</section>

<div class="boundary"><strong>Truth boundary.</strong> Real layers are USWTDB turbine anchors, USGS 3DEP terrain, and OpenStreetMap roads. Support points are derived candidates; expanded tasks are deterministic multi-view tasks; radio and disruption events are simulated. PASS is not conditioned on ARC-MEO winning.</div>

<h2>Publication figures</h2>
<section class="figures">{''.join(figure_cards)}</section>

<h2>Manuscript tables</h2>
{''.join(table_sections)}

<h2>Raw data and protocols</h2>
<ul>{''.join(raw_links)}</ul>
<p><a href="RESULTS_SUMMARY.md">Factual result summary</a> · <a href="validation_report.json">Integrity report</a> · <a href="RESULT_FILE_MANIFEST_SHA256.csv">File checksum manifest</a></p>
<footer>Generated locally by the clean ARC-MEO Python reproduction package.</footer>
</main>
</body>
</html>"""
    (BASE / "OPEN_RESULTS.html").write_text(document, encoding="utf-8")
    print(f"Created local results dashboard: {BASE / 'OPEN_RESULTS.html'}")


if __name__ == "__main__":
    main()
