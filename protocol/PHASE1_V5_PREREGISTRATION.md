# Phase-1 pre-registration: ARC-MEO v5 development gates (written before any full-budget v5 run)

Context: on Bear Creek with evaluator v2, a standard ALNS (Ropke & Pisinger 2006 operator set,
literature parameters, untuned) beat frozen ARC-MEO v4 in 20 of 27 blocks at equal wall-clock time.
Only a 2,400-evaluation smoke test of v5 on one Bear Creek block (N = 96, layout 1, seed 777) was
run before this registration.

Candidate: python/arc_meo_v5.py (v4 + current-guided ruin and recreate, W_CRR = 0.5).
Control "v5 without current": same file, current=False (ruin by random/worst/Shaw, uniform).

Development data: Bear Creek only; N = 96, 144, 192; layouts 0,1,2; runs 1-3 (27 paired blocks);
seeds 650000 + 100N + 20*layout + run (never used before); P = 30; budget 100N complete evaluations.
Per block, sequentially in one process: v5 (timed), v5 without current, standard ALNS (equal
evaluations), standard ALNS with wall-clock limit = v5 runtime of the block (equal time), v4 and the
paper's ALNS as references.

Gate 1 (strong baseline): pooled over 27 blocks, v5 beats standard ALNS at EQUAL TIME with more
wins than losses, two-sided Wilcoxon p < 0.05 and lower mean objective; and v5 is not
significantly worse (p < 0.05) than standard ALNS at equal evaluations.
Gate 2 (current mechanism): pooled over 27 blocks, v5 beats "v5 without current" with more wins
than losses and two-sided Wilcoxon p < 0.05.

If both gates pass, v5 is frozen. If a gate fails, at most two further development iterations are
allowed, each registered (amendment + hash) before it is run and each evaluated on a NEW seed block
(seed offset +10000 per iteration). If both gates still fail, Route B is taken. Every iteration and
every result is reported. Locust Ridge and the registered new sites are not used before freezing.
