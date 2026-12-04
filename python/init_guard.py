"""Termination guard for the population initialisers (revision, amendment 4).

``initial_population`` and ``grounded_initial_population`` of the frozen module
discrete_meo.py draw constructive states until the population holds distinct
states.  A constructive state depends almost only on its support set, so on small
zone instances with very few connected support sets fewer distinct constructive
states exist than the population size and the loop never ends.

The guarded copies below are line-for-line the frozen code plus one counter: after
MAX_DUPLICATES consecutive duplicates the remaining slots are filled with
non-constructive random states (random permutations on a connected support set),
which are always available.  While the guard does not trigger, the random-number
stream and the result are identical to the frozen functions (verified in
tests); the frozen file itself is not modified.  ``install()`` replaces the
initialisers in every module that imported them by name.
"""
from __future__ import annotations

import itertools

import numpy as np

import discrete_meo as F

MAX_DUPLICATES = 20_000   # longest terminating streak over all registered blocks: see amendment 4
TRIGGERED = {"initial_population": 0, "grounded_initial_population": 0}
LONGEST = {"initial_population": 0, "grounded_initial_population": 0}  # diagnostics only
_ORIGINAL = {"initial_population": F.initial_population, "grounded_initial_population": F.grounded_initial_population}


def initial_population(problem, rng, population_size):
    population = []
    seen = set()
    dup = 0
    tripped = False
    while len(population) < population_size:
        constructive = len(population) < max(2, population_size // 4) and not tripped
        state = F.random_state(problem, rng, constructive=constructive)
        if state not in seen:
            population.append(state); seen.add(state); dup = 0
        else:
            dup += 1
            LONGEST["initial_population"] = max(LONGEST["initial_population"], dup)
            if dup >= MAX_DUPLICATES and not tripped:
                tripped = True
                TRIGGERED["initial_population"] += 1
    return population


def grounded_initial_population(problem, rng, population_size):
    population = initial_population(problem, rng, population_size)
    available = F._available_bases(problem)
    k = problem.mission.min_uavs
    if len(available) < k:
        return population
    combinations = list(itertools.combinations(available, k))
    if len(combinations) > 6_000:
        sampled = rng.choice(len(combinations), size=6_000, replace=False)
        combinations = [combinations[int(index)] for index in sampled]
    task_nodes = problem.n_bases + np.arange(problem.n_tasks)
    round_trip = (problem.library.energy_J[: problem.n_bases, task_nodes]
                  + problem.library.energy_J[task_nodes, : problem.n_bases].T) / 1e5

    def score(base_tuple):
        facility = float(np.sum(np.min(round_trip[list(base_tuple)], axis=0)))
        components = problem._communication_components(list(base_tuple))
        return facility + 500.0 * max(0, components - 1)

    ranked = sorted(combinations, key=score)
    seed_count = min(max(3, population_size // 3), len(ranked))
    candidates, used_sets = [], []
    for base_tuple in ranked:
        base_set = set(base_tuple)
        if used_sets:
            maximum_overlap = max(len(base_set & chosen) / max(1, len(base_set | chosen)) for chosen in used_sets)
            if maximum_overlap > 0.84 and len(candidates) < seed_count - 1:
                continue
        candidates.append(F._constructive_state_for_bases(problem, list(base_tuple), rng))
        used_sets.append(base_set)
        if len(candidates) >= seed_count:
            break
    merged = list(dict.fromkeys(candidates + population))
    dup = 0
    tripped = False
    while len(merged) < population_size:
        state = F.random_state(problem, rng, constructive=not tripped)
        if state not in merged:
            merged.append(state); dup = 0
        else:
            dup += 1
            LONGEST["grounded_initial_population"] = max(LONGEST["grounded_initial_population"], dup)
            if dup >= MAX_DUPLICATES and not tripped:
                tripped = True
                TRIGGERED["grounded_initial_population"] += 1
    return merged[:population_size]


def install():
    import sys
    for mod in list(sys.modules.values()):
        if mod is None:
            continue
        for name, fn in (("initial_population", initial_population),
                         ("grounded_initial_population", grounded_initial_population)):
            if getattr(mod, name, None) is _ORIGINAL[name]:
                setattr(mod, name, fn)
