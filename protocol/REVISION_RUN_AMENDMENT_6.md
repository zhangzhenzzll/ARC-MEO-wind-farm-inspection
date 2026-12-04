# Amendment 6: cause of both stalls of the authoritative rerun corrected; executor fix

Recorded before any result file of the authoritative rerun was opened or analysed.

## Facts
* First attempt (2026-11-03 22:08 local): stalled after 160 completed blocks (amendment 5 attributed this to system sleep).
* Resumed attempt (2026-11-04 10:47 local, "582 blocks to run"): stalled again after exactly 160 completed blocks
  (145 printed + 15 unprinted; last file 11:10:53), although sleep was disabled.
* Diagnosis (python/diag_hang.py, 2026-11-04 17:40 local, results/revision_run/logs/diag_report.txt): only the main
  process existed; it waited in concurrent.futures.as_completed; no worker process was alive; errors.log absent.

## Cause
python/revision_runner.py created ProcessPoolExecutor(max_workers=8, max_tasks_per_child=20). On Python 3.12 (author's
machine: 3.12.4) the executor does not replace workers that exit after 20 tasks and waits forever after
8 x 20 = 160 tasks. Reproduced independently with a minimal script (8 workers, max_tasks_per_child=20, spawn,
400 trivial tasks): Python 3.12.3 stops after exactly 160 tasks; Python 3.13 completes; 3.12 without
max_tasks_per_child completes. Both stalls are therefore this executor deadlock. System sleep may also have
occurred during the first attempt but is not needed to explain it; amendment 5 is corrected accordingly.

## Change (execution only; no method, parameter, instance, seed, budget or endpoint changed)
* run_pool: no max_tasks_per_child; results collected with concurrent.futures.wait (timeout 600 s) and a heartbeat
  line (blocks done, live worker processes, minutes since the last finished block) is printed when no block
  finishes within 10 minutes. Recovery from abrupt worker deaths (amendment 2) is unchanged.
* Tested on Python 3.12 and 3.13 with spawn: 400 tasks complete; a worker killed mid-run is recovered.
* The 320 completed block files are kept unchanged (atomic writes); the remaining blocks continue with --resume.

python/revision_runner.py  d028d3da598d6f3a6ee2fc6613424cc4c7d97d602c7a6dd821017f3ed3cd25f8
