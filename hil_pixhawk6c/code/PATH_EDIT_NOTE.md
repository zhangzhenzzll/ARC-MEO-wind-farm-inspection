# Edits after the runs (paths only)

Two files listed in `HIL_FROZEN_SHA256.txt` were edited after all runs, only to remove absolute paths of the
machine on which the route was exported. No logic, parameter or waypoint changed.

| File | Frozen SHA-256 | Edit |
|---|---|---|
| `hil_export_route.py` | c5c26af8844150f919e9af5efdbf4eceb4bed9f31e6ae28d21a3996cc173c6bd | default of `--project` changed from an absolute path to `python` |
| `route_LR156.json` | a5b12241dbb5fcfe686ca510198bfc27426e2f58415d96c46fbe7e846080671e | field `source.plan_csv` changed from an absolute path to `results/revision_run_v3/S1/N156_l0_r01.csv` |

`route_LR156.plan`, the mission file flown in all runs, is unchanged and matches its frozen checksum.
