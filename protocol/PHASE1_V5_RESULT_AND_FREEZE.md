# Phase-1 result and freeze of ARC-MEO v5 (Bear Creek development, 27 paired blocks)

Registered gates (PHASE1_V5_PREREGISTRATION.md, 2026-11-03T04:36:03Z) evaluated on all 27 blocks:

| Comparison | v5 wins/losses | mean(other) - mean(v5) | two-sided Wilcoxon p | by N (96/144/192) |
|---|---|---|---|---|
| Standard ALNS, equal time (GATE 1) | 21/6 | +0.1865 | 0.00128 | 4:5 / 8:1 / 9:0 |
| Standard ALNS, equal evaluations (GATE 1, not worse) | 14/13 | +0.0149 | 0.962 | 0:9 / 8:1 / 6:3 |
| v5 without current (GATE 2) | 20/7 | +0.1437 | 0.000828 | 4:5 / 7:2 / 9:0 |
| ARC-MEO v4 (reference) | 23/2 | +0.3076 | 5.8e-05 | 9:0 / 5:2 / 9:0 |
| ALNS of the original paper (reference) | 27/0 | +0.8350 | 1.5e-08 | 9:0 / 9:0 / 9:0 |

Mean runtime: v5 22.7 s, standard ALNS at equal evaluations 40.5 s.
GATE 1: PASS.  GATE 2: PASS.  No further development iteration was needed.
Limitation recorded now: at N = 96 v5 does not beat standard ALNS or the no-current control.

ARC-MEO v5 = python/arc_meo_v5.py (SHA-256 in PHASE1_V5_FREEZE.sha256), unchanged since the
registration. It is frozen; no parameter is changed after this point.
