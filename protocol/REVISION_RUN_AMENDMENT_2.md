# Amendment 2 to the revision run protocol (during the full run, before any result was inspected)

Observation (author's machine, 2026-11-03): the full run completed 740 of 742 parallel blocks and then
waited indefinitely. Immediately before, OR-Tools printed "Vehicle k is not allowed at index i" from
three worker processes. Diagnosis: the OR-Tools native core terminated a pool worker; Python's
multiprocessing.Pool does not detect an abruptly terminated worker and waits forever for its task.

Changes (execution robustness only; no method, parameter, instance, seed or endpoint changed):
* python/ortools_isolated.py (new): the OR-Tools two-stage baseline runs in a child process that rebuilds
  the same instance, runs ortools_two_stage with the same time limit and returns the plan as JSON; the
  parent scores it with the common evaluator. A crash or timeout is recorded as a failed OR-Tools run
  (objective missing, error text kept) and does not affect the other methods of the block. The reported
  runtime is the child's own timing of the ortools_two_stage call. The stage-1/stage-2 path is recorded.
* python/revision_runner.py: the block pool is a ProcessPoolExecutor; if a worker dies, the pool is
  rebuilt and blocks without an output file are resubmitted (at most three rebuilds, all logged).
The 740 completed blocks are kept unchanged (their OR-Tools runs used the in-process call; the algorithm
and time limit are identical). Only the two missing blocks, S3 and S7 are run after this amendment.
No result file of the full run was opened or analysed before this amendment.
