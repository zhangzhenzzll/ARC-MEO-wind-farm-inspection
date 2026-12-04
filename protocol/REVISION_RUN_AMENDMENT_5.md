# Amendment 5: interruption of the authoritative rerun (technical failure, resumed with --resume)

Recorded before any result file of the authoritative rerun was opened or analysed.
Updated 2026-11-04 after the resume started (number of completed blocks added; still no result opened).

Facts reported by the author (2026-11-04):
* The authoritative rerun started 2026-11-03 22:08 local time (14:08 UTC) with "742 blocks to run".
* Progress lines: 37/742 at 41.0 min, 74 at 65.5 min, 111 at 73.4 min, 148 at 78.4 min; no further progress.
  The last result files were written at about 23:30 local time; the next morning the CPU load was about 6 %.
* Windows power setting: sleep after 1 hour of user inactivity (last user interaction about 22:25 local time).
  The machine therefore went to sleep during the run; it was later shut down by accident.
* Cause: technical failure (system sleep), not a property of any method or instance.

Handling (as fixed in amendment 3 for technical failures):
* Sleep set to "never"; console QuickEdit mode disabled.
* The run is continued with --resume (2026-11-04, about 10:45 local time; the runner reported
  "582 blocks to run", i.e. 160 blocks were complete; progress lines are printed only every 37 blocks).
  The 160 completed block files are kept unchanged (each file is
  written atomically: temporary file, then rename); blocks that were in progress are rerun from scratch,
  so their equal-time comparisons are measured on an idle machine. No other change.
* The folder modification times (S4 22:23, S6 23:10, S1 23:21, S5 23:30) show that no block file was written
  after the machine went to sleep, so no completed block contains a sleep interval in its runtime.
