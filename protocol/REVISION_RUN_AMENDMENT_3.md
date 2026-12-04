# Amendment 3: the first full run is a pilot; a complete rerun on an idle machine is authoritative

Recorded before any result file of the first full run was opened or analysed.

Fact reported by the author (2026-11-03, 20:40 local time): during the whole first full run
(about 14:10-18:10 local time) MATLAB R2024b computations were running on the same machine and used
about half of the CPU. The equal-time comparisons (standard ALNS and OR-Tools with a wall-clock limit
equal to the ARC-MEO v5 runtime of the block) and all reported runtimes require a stable machine load,
so the first run cannot serve as the main evidence.

Decision rule (fixed now, independent of the results):
* The first run is renamed results/revision_run_pilot_matlab_load and is reported only as a pilot run
  performed under external CPU load. It is not used for any claim.
* The complete run (all stages, same protocol, same seeds, amendments 1-2 included) is repeated with
  no other CPU-intensive program running (MATLAB closed, no continuous remote-desktop streaming).
  That rerun is authoritative, whatever its results.
* No further rerun is allowed unless a documented technical failure occurs (crash, power loss),
  in which case only the missing blocks are completed with --resume.
