# ARC-MEO: Joint Support Selection, Task Assignment, and Routing of Multiple UAVs in Mountainous Wind Farm Inspection

Code, data and results of the paper "ARC-MEO for Joint Support Selection, Task Assignment, and Routing of Multiple UAVs in Mountainous Wind Farm Inspection" (IEEE Transactions on Industrial Informatics, manuscript TII-26-9677).

The repository contains the source code of ARC-MEO and of all baselines, the GIS inputs of the five wind farms, the pre-specified protocols with SHA-256 checksums, the result file of every block, and the scripts that generate the figures and tables of the paper and its supplement.

## Contents

| Folder / file | Content | Paper |
|---|---|---|
| `python/` | Source code: ARC-MEO v5 (`arc_meo_v5.py`), the algorithm of the first submission (`discrete_meo.py`), standard ALNS (`standard_alns.py`), OR-Tools two-stage method, evaluator v3 (`evaluator_v3.py`), instance builders, infeasibility certificate, run and analysis scripts | Sections III-V; supplement Sections IV-VIII |
| `protocol/` | Pre-specified protocols, development gates and amendments with checksums | Section V-A; supplement Section IX, Tables SV-SVI |
| `config/` | Manifests of the finalized algorithm and of the evaluator, held-out site selection, manifests of the confirmatory tests | supplement Section IX |
| `data/` | GIS inputs (USWTDB turbines, USGS 3DEP elevation, OpenStreetMap roads) with source checksums | Section III-A |
| `supplementary_data/site_candidates.tsv` | Candidate table of the held-out site selection | supplement Section IX |
| `results/revision_run_v3/` | Main study: one CSV per block with the final plan of every method (JSON), best-so-far traces, `instances_v3.csv`, analysis tables (S1 cross-site, S2 held-out, S3 exact optima and route cardinality, S4 replanning, S5 sensitivity, S6 development farm, S8 tightened limits) | Section VI; supplement Section XII |
| `results/component_ablation_v3/`, `results/convergence_v3/` | Seven-component ablation and convergence traces | Section VI-D; Table SXVII, Figs. S5-S6 |
| `results/robustness_v3/`, `results/comm_audit_v3/` | Wind grid, Monte Carlo re-evaluation, communication analysis | Section VI-G; Tables SXVIII-SXX |
| `results/energy_model_validation/` | Power-model validation on the DJI Matrice 100 flight data | supplement Section X |
| `results/evaluator_v2_pilot_superseded/` | Run under the preliminary geometry model (evaluator v2) | supplement Section XI |
| `comm_schedule/` | Scheduled-upload analysis | Table SXXI |
| `s9_current_confirmatory/`, `s10_component_confirmatory/` | Confirmatory tests of the task-level current and of its two uses (protocol, manifest, scripts, per-block results) | Section VI-D; supplement Section XII-N, Table SXXII |
| `s11_alns_confirmatory/` (results also in `results/alns_confirmatory_v3/`) | Confirmatory test of ARC-MEO against standard ALNS on new held-out instances with N = 120-170 (protocol, manifest, scripts, per-block results) | Section VI-B; supplement Section XV, Table SXXVII |
| `hil_pixhawk6c/` | Hardware-in-the-loop test on a Pixhawk 6C (PX4 SIH): code, protocol with amendments A1-A5, telemetry of all runs | Section VI-H; supplement Section XIII, Table SXXIII |
| `post_hoc_review/` | Analyses of the saved plans (execution gap, operational indicators, ARC-MEO at 0.1F versus ANS) and the rerun of the algorithm of the first submission, on the experiment workstation and on a second machine | Tables SXXIV-SXXVI |
| `figures_tables/` | Scripts that generate the figures and supplement tables from the result files | all figures and tables |
| `RUN_*.bat`, `RUN_ALL.py`, `requirements.txt` | Runners for each part of the study | supplement Section I |

## Environment

All optimization runs of the paper were executed on one Windows 10 workstation (Intel Xeon E5-2690 v3, 12 cores) with Python 3.12.4, NumPy 2.3.5, SciPy 1.17.0 and OR-Tools 9.15. Numerical libraries use one thread per process (`OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS`, `MKL_NUM_THREADS` and `NUMEXPR_NUM_THREADS` set to 1), and eight worker processes run independent blocks. Within a block, all methods run sequentially in the same worker process.

Set-up in the repository root:

```bat
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

## Running the study

| Step | Command | Output |
|---|---|---|
| Installation check | `RUN_V3_QUICK.bat` | short run on a few instances |
| Instance build and checks | `RUN_V3_PART1_CHECK.bat` | instance list, certificate, library checks |
| Main study (S1-S6, S8) | `RUN_V3_PART2_MAIN.bat` | `results/revision_run_v3/` |
| Ablation and convergence | `RUN_V3_PART3_ABLATION_CONVERGENCE.bat` | `results/component_ablation_v3/`, `results/convergence_v3/` |
| Communication and robustness analyses | `RUN_V3_PART4_POSTHOC.bat` | `results/comm_audit_v3/`, `results/robustness_v3/` |
| Confirmatory test of the current (S9) | `.venv\Scripts\python python\run_current_confirmatory_v3.py --workers 8` | `results/current_confirmatory_v3/` (stored results: `s9_current_confirmatory/results/`) |
| Confirmatory test of the two uses (S10) | `.venv\Scripts\python python\run_component_confirmatory_v3.py --workers 8` | `results/component_confirmatory_v3/` (stored results: `s10_component_confirmatory/results/`) |
| Confirmatory test against standard ALNS (S11) | `.venv\Scripts\python python\run_alns_confirmatory_v3.py --workers 8` | `results/alns_confirmatory_v3/` |
| Power-model validation | `RUN_ENERGY_VALIDATION_M100.bat` | `results/energy_model_validation/` |
| Hardware-in-the-loop test | see `hil_pixhawk6c/code/README_HIL.md` | `hil_pixhawk6c/runs/` |

The run scripts verify the checksums of the algorithm, evaluator and protocol files before the first block. Every finished block is written to its own file, and a restarted run computes only the missing blocks (main study: `--resume`). Seeds are fixed in the protocols. The equal-time comparisons use the ARC-MEO runtime of the same block as the time limit of standard ALNS and therefore depend on the speed of the machine.

All tables and statistical tests can be recomputed from the result files with the analysis scripts in `python/` and the scripts in `figures_tables/`, without rerunning any optimization.

## Data

* Turbines: U.S. Wind Turbine Database (USWTDB), U.S. Geological Survey and partners, public domain.
* Elevation: USGS 3D Elevation Program (3DEP), public domain.
* Roads: (c) OpenStreetMap contributors, available under the Open Database License (ODbL), https://www.openstreetmap.org/copyright.
* Power-model validation: DJI Matrice 100 flight data set of Rodrigues et al., Sci. Data 8, 155 (2021). The data set is public and is not included here; place the extracted files in `data/m100/` before running `RUN_ENERGY_VALIDATION_M100.bat`.

## Checksums

* Each `protocol/*.sha256` file lists the SHA-256 checksums of the code and inputs at its date. An amendment records the new checksums of the files it changes: `revision_runner.py` (Amendment 6), `revision_methods.py` and `ortools_isolated.py` (Amendment 4), `revision_runner_v3.py` (Amendment V3-1). Every file in this repository matches the latest checksum recorded for it.
* `python/discrete_meo.py` is identical to the algorithm of the first submission (`config/arc_meo_freeze_manifest.json`).
* `hil_pixhawk6c/code/`: `route_LR156.json` and `hil_export_route.py` use relative paths; their checksums are listed in `PATH_EDIT_NOTE.md`, and all other files match `HIL_FROZEN_SHA256.txt`.
* In `results/evaluator_v2_pilot_superseded/logs/diag_report.txt`, local interpreter paths appear as `[python]`.

Line endings are kept exactly as committed (`.gitattributes`), so the checksums can be verified on any operating system.

## License

The source code is released under the MIT License (see `LICENSE`). The GIS data remain under the licenses of their sources listed above.
