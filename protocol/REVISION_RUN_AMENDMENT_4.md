# Amendment 4: termination guard for the population initialisers

Recorded before any result file of the pilot run was opened or analysed. The only information used
was the progress line of the resumed pilot run ("2 blocks to run", no completion after about 30 min)
and a diagnosis performed on an independent machine with the registered data and seeds.

## Technical failure

`initial_population` in the frozen module python/discrete_meo.py fills the first
max(2, P // 4) = 7 slots (P = 30) with *constructive* states and requires every state to be distinct:

    while len(population) < population_size:
        state = random_state(problem, rng, constructive=len(population) < max(2, population_size // 4))
        if state not in seen: ...

A constructive state is determined (up to 1e-5 tie-breaking noise) by its support set. In zone
instance beech_ridge__z6, 8 views, layout 1 (N = 64, K = 4) only five connected support sets exist,
so at most five distinct constructive states exist (5 in 30 000 draws) and the loop never terminates.
Every method calls this initialiser first with `default_rng(seed)`, so the whole block hangs:
S2 blocks beech_ridge__z6_v8_l1_r1, _r2 and _r3. (The earlier "740/742" stop of the first run, which
amendment 2 attributed to OR-Tools, is consistent with the same cause.) The same `while` pattern ends
`grounded_initial_population`.

## Fix (no frozen file is modified)

python/init_guard.py holds copies of the two initialisers that are line-for-line the frozen code plus
one counter of consecutive duplicate draws. When the counter reaches MAX_DUPLICATES = 20 000, the
remaining slots of that call are filled with non-constructive random states (random task permutation
on a connected support set), which are always available. `init_guard.install()` replaces the two
functions in every loaded module; it is called by revision_methods.py (all in-process methods) and by
the OR-Tools child process (whose fallback path uses `grounded_initial_population`).

Verification (scripts in the amendment-4 package, run before the pilot results were opened):
* Longest run of consecutive duplicates in every block that terminates: 1 478 (S2, beech_ridge__z6,
  4 views, layout 2); at most 2 in S1, S4, S5 and S6. The threshold 20 000 is 13.5 times larger, so the
  guard triggers only in the three non-terminating blocks.
* On all 519 terminating S1/S2/S6 blocks the guarded initialisers return exactly the same population
  and leave the random generator in exactly the same state as the frozen functions (519/519
  identical). Results of blocks that do not trigger the guard are therefore unchanged, including the
  pilot blocks already written.
* The three affected blocks run to completion with all methods; the guard costs about 12 s per method
  call in these blocks (20 000 rejected draws) and is applied identically to every method.

## Reporting

* Every comparison CSV gets the column `init_fallback` (number of guard activations in that method
  call; 0 everywhere except the three blocks above). It is reported in the supplement.
* The runtimes and equal-time comparisons of the three affected blocks include the guard overhead;
  the runtime summaries are reported with and without these three blocks.
* Protocol, seeds, budgets, methods and the decision rule of amendment 3 are unchanged: the pilot run
  is completed with --resume, then the complete authoritative rerun is started with this guard.

## Files

    python/init_guard.py          4233565a2904a164facb0e8237386cbb1674e751941e279fe4a4063e5e298d40
    python/revision_runner.py     49a09ec875b34f0577a3274d74defe0911405dfdce9c64d7f6256d55e5f54172
    python/revision_methods.py    2f19cf8a2f95c22d1dfc2d934ccfba12ec98acdc4046e225af7b3713823ec155
    python/ortools_isolated.py    2540b877998537a953c6b7a090afb4d7d637289483595f5aa7fa62df3dc35715
