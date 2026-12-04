# Amendment V3-1: parsing fix in revision_runner_v3.s2_instances (execution only)

Recorded 2026-11-23, before any optimisation under evaluator v3.

## Technical failure
The first start of Part 2 (RUN_V3_PART2_MAIN.bat) stopped while the task list was being built:
`ValueError: invalid literal for int() with base 10: ''` in `s2_instances`.  The Part-1 instance list
(results/revision_run_v3/instances_v3.csv) contains three S2 rows with status "not instantiated" (bingham__z3,
4 views, three layouts), which carry no zone index.  `s2_instances` parsed the zone index of every S2 row
before checking the status.  The error occurred before the process pool was started; no block was run and no
result file was written.

## Change
Only rows with status "included" are parsed.  No method, parameter, instance, seed, budget, endpoint or
exclusion changed.  Verified with the registered Windows instance list: 117 included S2 instances
(351 blocks), identical to Part 1; a dry run of the full task construction yields 758 blocks
(S1 90, S2 351, S6 27, S4 10, S5 240, S8 40) with unique output paths.

    python/revision_runner_v3.py   registered 545fbb8cd2ea67d38349468a3f85566f91b08094bb91043bb73774980c23c4eb
                                   amended    807349f7196a0a960dd1702aad530dab8e78bee185f9166fab8a3ad2fe1a1925

config/evaluator_v3_manifest.json is not rewritten (write-once); this amendment records the new hash.
