# Amendment 1 to the revision run protocol (before the full run)

Trigger: in the quick test on the author's machine (2026-11-03, about 05:55 UTC), the OR-Tools
two-stage baseline returned "no routing solution" on Locust Ridge N = 52 and Bear Creek N = 96, but
solved the two zone instances. Cause: with exactly Q tasks per vehicle and per-task vehicle
restrictions from the uplink constraint, the greedy first-solution heuristic of OR-Tools can fail
to build any initial solution.

Change (python/ortools_two_stage.py only; no other file and no other method changed):
* Stage 1 uses binary assignment variables, so its solution is also a capacity- and uplink-feasible
  allocation with exactly Q tasks per selected support point; each route is ordered by nearest
  neighbour and given to OR-Tools as the start solution (ReadAssignmentFromRoutes +
  SolveFromAssignmentWithParameters, GUIDED_LOCAL_SEARCH).
* If stage 1 finds no connected solution within max(2 s, 10 % of the time limit), the best grounded
  constructive plan (the start plan of every other method) seeds stage 2.
* If OR-Tools returns no improved solution, the seed plan is returned. The path taken is recorded.
Quick-test results of the original version are kept and not used in any analysis.
