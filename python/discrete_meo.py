"""Direct-discrete optimizers for communication-aware multi-UAV missions.

ARC-MEO replaces continuous random-key averaging with current-guided,
assignment-routing-coupled mission operators. Every state is feasible with
respect to route cardinality and base uniqueness by construction; remaining
physical and communication constraints are handled by feasibility-first
comparison.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import itertools
import math
from typing import Iterable

import numpy as np

from windfarm_model import JointMissionProblem, MissionSolution


@dataclass(frozen=True)
class MissionState:
    routes: tuple[tuple[int, ...], ...]
    bases: tuple[int, ...]


@dataclass
class DiscreteResult:
    name: str
    best_state: MissionState
    best_solution: MissionSolution
    history: np.ndarray
    feasible_history: np.ndarray
    evaluations: int
    operator_attempts: dict[str, int] = field(default_factory=dict)
    operator_successes: dict[str, int] = field(default_factory=dict)
    vnd_evaluations: int = 0


OPERATORS = (
    "cluster_copy",
    "precedence_copy",
    "base_copy",
    "route_relay",
    "local_exchange",
)
ARC_V3_OPERATORS = OPERATORS + ("current_rewire",)


def canonical_state(
    routes: Iterable[Iterable[int]], bases: Iterable[int]
) -> MissionState:
    pairs = sorted(
        (
            (int(base), tuple(int(task) for task in route))
            for route, base in zip(routes, bases)
        ),
        key=lambda item: (item[0], item[1]),
    )
    return MissionState(
        routes=tuple(item[1] for item in pairs),
        bases=tuple(item[0] for item in pairs),
    )


def state_from_solution(solution: MissionSolution) -> MissionState:
    return canonical_state(solution.assignments, solution.bases)


def evaluate_state(
    problem: JointMissionProblem, state: MissionState
) -> MissionSolution:
    return problem.decode(
        problem.encode(
            [list(route) for route in state.routes],
            list(state.bases),
        )
    )


def violation(problem: JointMissionProblem, solution: MissionSolution) -> float:
    return float(
        solution.energy_violation_J / problem.uav.usable_energy_J
        + solution.time_violation_s / problem.mission.max_sortie_time_s
        + solution.capacity_violation
        + solution.duplicate_base_violation
        + max(0, solution.communication_components - 1)
        + solution.uplink_violation_count
    )


def quality_key(
    problem: JointMissionProblem, solution: MissionSolution
) -> tuple[float, ...]:
    """Deb-style feasibility first, then the published scalar mission cost."""
    v = violation(problem, solution)
    if v > 1e-12:
        return (
            1.0,
            v,
            float(solution.objective),
            float(solution.uplink_violation_count),
            float(max(0, solution.communication_components - 1)),
            float(solution.makespan_s),
            float(solution.total_energy_J),
        )
    return (
        0.0,
        0.0,
        float(solution.objective),
        float(solution.total_energy_J),
        float(solution.makespan_s),
    )


def is_better(
    problem: JointMissionProblem,
    first: MissionSolution,
    second: MissionSolution,
) -> bool:
    return quality_key(problem, first) < quality_key(problem, second)


def _available_bases(problem: JointMissionProblem) -> list[int]:
    return [
        base
        for base in range(problem.n_bases)
        if base not in problem.unavailable_bases
    ]


def _connected_base_sample(
    problem: JointMissionProblem, rng: np.random.Generator, k: int
) -> list[int]:
    available = _available_bases(problem)
    if len(available) < k:
        raise ValueError("Fewer available bases than UAVs")
    adjacency = problem.base_link_available
    if adjacency is None:
        return rng.choice(available, size=k, replace=False).astype(int).tolist()
    for _ in range(50):
        selected = [int(rng.choice(available))]
        while len(selected) < k:
            frontier = [
                base
                for base in available
                if base not in selected
                and any(adjacency[base, chosen] for chosen in selected)
            ]
            if not frontier:
                break
            selected.append(int(rng.choice(frontier)))
        if len(selected) == k:
            return selected
    # Deterministic fallback: test all starts and greedily maximize links.
    for start in available:
        selected = [start]
        while len(selected) < k:
            candidates = [base for base in available if base not in selected]
            scores = [
                sum(bool(adjacency[base, chosen]) for chosen in selected)
                for base in candidates
            ]
            best = candidates[int(np.argmax(scores))]
            if max(scores) <= 0:
                break
            selected.append(best)
        if len(selected) == k:
            return selected
    return rng.choice(available, size=k, replace=False).astype(int).tolist()


def random_state(
    problem: JointMissionProblem,
    rng: np.random.Generator,
    *,
    constructive: bool = False,
) -> MissionState:
    k = problem.mission.min_uavs
    if problem.mission.min_uavs != problem.mission.max_uavs:
        raise ValueError("Direct discrete implementation currently expects fixed K")
    if problem.n_tasks % k != 0:
        raise ValueError("Task count must be divisible by fixed fleet size")
    capacity = problem.n_tasks // k
    bases = _connected_base_sample(problem, rng, k)
    if not constructive:
        permutation = rng.permutation(problem.n_tasks)
        routes = [
            permutation[index * capacity : (index + 1) * capacity].tolist()
            for index in range(k)
        ]
        return canonical_state(routes, bases)

    # Regret-ordered capacitated assignment using energy and communication.
    cost = np.zeros((k, problem.n_tasks))
    for route_index, base in enumerate(bases):
        for task in range(problem.n_tasks):
            node = problem.n_bases + task
            energy = (
                problem.library.energy_J[base, node]
                + problem.library.energy_J[node, base]
            ) / 1e5
            if problem.communication_rate_Mbps is None:
                radio = 0.0
            else:
                rate = problem.communication_rate_Mbps[base, task]
                radio = 4.0 / max(rate, 1e-3)
                if rate < problem.mission.min_uplink_rate_Mbps:
                    radio += 20.0
            cost[route_index, task] = energy + radio
    sorted_cost = np.sort(cost, axis=0)
    regret = sorted_cost[1] - sorted_cost[0] if k > 1 else np.zeros(problem.n_tasks)
    task_order = np.argsort(-regret + rng.normal(0.0, 1e-5, problem.n_tasks))
    routes = [[] for _ in range(k)]
    for task in task_order:
        choices = np.argsort(cost[:, task])
        route_index = next(
            int(choice)
            for choice in choices
            if len(routes[int(choice)]) < capacity
        )
        routes[route_index].append(int(task))
    # Only a common nearest-neighbour ordering; no exhaustive local search.
    for route_index, route in enumerate(routes):
        remaining = set(route)
        ordered = []
        current = bases[route_index]
        while remaining:
            task = min(
                remaining,
                key=lambda item: problem.library.energy_J[
                    current, problem.n_bases + item
                ],
            )
            ordered.append(task)
            remaining.remove(task)
            current = problem.n_bases + task
        routes[route_index] = ordered
    return canonical_state(routes, bases)


def initial_population(
    problem: JointMissionProblem,
    rng: np.random.Generator,
    population_size: int,
) -> list[MissionState]:
    population = []
    seen = set()
    while len(population) < population_size:
        state = random_state(
            problem,
            rng,
            constructive=len(population) < max(2, population_size // 4),
        )
        if state not in seen:
            population.append(state)
            seen.add(state)
    return population


def _constructive_state_for_bases(
    problem: JointMissionProblem,
    bases: list[int],
    rng: np.random.Generator,
) -> MissionState:
    k = len(bases)
    capacity = problem.n_tasks // k
    task_nodes = problem.n_bases + np.arange(problem.n_tasks)
    cost = np.asarray(
        [
            (
                problem.library.energy_J[base, task_nodes]
                + problem.library.energy_J[task_nodes, base]
            )
            / 1e5
            for base in bases
        ],
        dtype=float,
    )
    if problem.communication_rate_Mbps is not None:
        rates = problem.communication_rate_Mbps[bases]
        cost = (
            cost
            + 0.8 / np.maximum(rates, 1e-3)
            + 12.0
            * (
                rates + 1e-12
                < problem.mission.min_uplink_rate_Mbps
            )
        )
    sorted_cost = np.sort(cost, axis=0)
    regret = (
        sorted_cost[1] - sorted_cost[0]
        if k > 1
        else np.zeros(problem.n_tasks)
    )
    task_order = np.argsort(
        -regret + rng.normal(0.0, 1e-8, problem.n_tasks)
    )
    routes = [[] for _ in range(k)]
    for task in task_order:
        choices = np.argsort(cost[:, task])
        route_index = next(
            int(choice)
            for choice in choices
            if len(routes[int(choice)]) < capacity
        )
        routes[route_index].append(int(task))
    for route_index, route in enumerate(routes):
        remaining = set(route)
        ordered: list[int] = []
        current = bases[route_index]
        while remaining:
            task = min(
                remaining,
                key=lambda item: problem.library.energy_J[
                    current,
                    problem.n_bases + item,
                ],
            )
            ordered.append(task)
            remaining.remove(task)
            current = problem.n_bases + task
        routes[route_index] = ordered
    return canonical_state(routes, bases)


def grounded_initial_population(
    problem: JointMissionProblem,
    rng: np.random.Generator,
    population_size: int,
) -> list[MissionState]:
    """Seed route states from diverse low-cost multi-terminal base sets."""
    population = initial_population(problem, rng, population_size)
    available = _available_bases(problem)
    k = problem.mission.min_uavs
    if len(available) < k:
        return population
    combinations = list(itertools.combinations(available, k))
    if len(combinations) > 6_000:
        sampled = rng.choice(
            len(combinations),
            size=6_000,
            replace=False,
        )
        combinations = [combinations[int(index)] for index in sampled]
    task_nodes = problem.n_bases + np.arange(problem.n_tasks)
    round_trip = (
        problem.library.energy_J[: problem.n_bases, task_nodes]
        + problem.library.energy_J[task_nodes, : problem.n_bases].T
    ) / 1e5

    def score(base_tuple: tuple[int, ...]) -> float:
        facility = float(
            np.sum(np.min(round_trip[list(base_tuple)], axis=0))
        )
        components = problem._communication_components(list(base_tuple))
        return facility + 500.0 * max(0, components - 1)

    ranked = sorted(combinations, key=score)
    seed_count = min(
        max(3, population_size // 3),
        len(ranked),
    )
    candidates: list[MissionState] = []
    used_sets: list[set[int]] = []
    for base_tuple in ranked:
        base_set = set(base_tuple)
        if used_sets:
            maximum_overlap = max(
                len(base_set & chosen) / max(1, len(base_set | chosen))
                for chosen in used_sets
            )
            if maximum_overlap > 0.84 and len(candidates) < seed_count - 1:
                continue
        candidates.append(
            _constructive_state_for_bases(
                problem,
                list(base_tuple),
                rng,
            )
        )
        used_sets.append(base_set)
        if len(candidates) >= seed_count:
            break
    merged = list(dict.fromkeys(candidates + population))
    while len(merged) < population_size:
        state = random_state(problem, rng, constructive=True)
        if state not in merged:
            merged.append(state)
    return merged[:population_size]


def _task_base_vector(state: MissionState, n_tasks: int) -> np.ndarray:
    values = np.empty(n_tasks, dtype=int)
    for route, base in zip(state.routes, state.bases):
        values[np.asarray(route, dtype=int)] = base
    return values


def _edge_set(state: MissionState, n_tasks: int) -> set[tuple[int, int]]:
    edges: set[tuple[int, int]] = set()
    for route, base in zip(state.routes, state.bases):
        base_node = n_tasks + base
        sequence = [base_node] + list(route) + [base_node]
        edges.update(zip(sequence, sequence[1:]))
    return edges


def mission_distance(
    first: MissionState,
    second: MissionState,
    n_tasks: int,
    *,
    edge_aware: bool = True,
) -> float:
    if first == second:
        return 0.0
    assignment = float(
        np.mean(
            _task_base_vector(first, n_tasks)
            != _task_base_vector(second, n_tasks)
        )
    )
    first_bases, second_bases = set(first.bases), set(second.bases)
    base_union = first_bases | second_bases
    base_distance = (
        1.0 - len(first_bases & second_bases) / max(1, len(base_union))
    )
    if not edge_aware:
        first_flat = np.asarray([task for route in first.routes for task in route])
        second_flat = np.asarray([task for route in second.routes for task in route])
        order_distance = float(np.mean(first_flat != second_flat))
        return 0.55 * assignment + 0.30 * order_distance + 0.15 * base_distance
    first_edges, second_edges = _edge_set(first, n_tasks), _edge_set(
        second, n_tasks
    )
    edge_union = first_edges | second_edges
    edge_distance = 1.0 - len(first_edges & second_edges) / max(
        1, len(edge_union)
    )
    first_flat = np.asarray([task for route in first.routes for task in route])
    second_flat = np.asarray([task for route in second.routes for task in route])
    order_distance = float(np.mean(first_flat != second_flat))
    # Hybrid mission distance: assignment and base decisions remain dominant,
    # while route positions and directed edges contribute complementary
    # sequence information without letting sparse edge overlap overwhelm it.
    return (
        0.25 * edge_distance
        + 0.35 * assignment
        + 0.25 * order_distance
        + 0.15 * base_distance
    )


def population_distance_matrix(
    population: list[MissionState],
    n_tasks: int,
    *,
    edge_aware: bool = False,
) -> np.ndarray:
    """Vectorized structural distance used by the admittance network.

    The main assignment/order/base terms are evaluated without Python
    population-pair loops. The optional edge term is retained for diagnostic
    experiments, but the scalable paper profile uses the vectorized terms.
    """
    size = len(population)
    assignment = np.asarray(
        [_task_base_vector(state, n_tasks) for state in population],
        dtype=int,
    )
    flattened = np.asarray(
        [[task for route in state.routes for task in route] for state in population],
        dtype=int,
    )
    base_mask = np.zeros((size, max(max(state.bases) for state in population) + 1))
    for index, state in enumerate(population):
        base_mask[index, np.asarray(state.bases, dtype=int)] = 1.0

    assignment_distance = np.mean(
        assignment[:, None, :] != assignment[None, :, :],
        axis=2,
    )
    order_distance = np.mean(
        flattened[:, None, :] != flattened[None, :, :],
        axis=2,
    )
    intersection = base_mask @ base_mask.T
    base_count = np.sum(base_mask, axis=1)
    union = base_count[:, None] + base_count[None, :] - intersection
    base_distance = 1.0 - intersection / np.maximum(union, 1.0)

    if not edge_aware:
        distance = (
            0.55 * assignment_distance
            + 0.30 * order_distance
            + 0.15 * base_distance
        )
    else:
        edge_distance = np.zeros((size, size))
        edge_sets = [_edge_set(state, n_tasks) for state in population]
        for first in range(size):
            for second in range(first + 1, size):
                union_edges = edge_sets[first] | edge_sets[second]
                value = 1.0 - len(edge_sets[first] & edge_sets[second]) / max(
                    1, len(union_edges)
                )
                edge_distance[first, second] = edge_distance[second, first] = value
        distance = (
            0.25 * edge_distance
            + 0.35 * assignment_distance
            + 0.25 * order_distance
            + 0.15 * base_distance
        )
    np.fill_diagonal(distance, 0.0)
    return distance


def coupled_operator_probabilities(
    state: MissionState,
    donor: MissionState,
    n_tasks: int,
    progress: float,
) -> np.ndarray:
    """Map donor-state differences to assignment/routing/base operators.

    This is the assignment-routing coupling in ARC-MEO. Current does not only
    choose a better donor; the structural voltage drop determines which
    decision block should receive the update.
    """
    state_assignment = _task_base_vector(state, n_tasks)
    donor_assignment = _task_base_vector(donor, n_tasks)
    assignment_gap = float(np.mean(state_assignment != donor_assignment))

    state_flat = np.asarray([task for route in state.routes for task in route])
    donor_flat = np.asarray([task for route in donor.routes for task in route])
    order_gap = float(np.mean(state_flat != donor_flat))

    state_bases, donor_bases = set(state.bases), set(donor.bases)
    base_union = state_bases | donor_bases
    base_gap = 1.0 - len(state_bases & donor_bases) / max(1, len(base_union))

    # A small floor prevents any decision block from becoming unreachable.
    joint_gap = math.sqrt(max(0.0, assignment_gap * order_gap))
    weights = np.asarray(
        [
            0.06 + 1.45 * assignment_gap,
            0.06 + 1.25 * order_gap,
            0.06 + 1.10 * base_gap,
            0.08 + 1.35 * joint_gap,
            0.10 + 0.30 * (1.0 - progress),
        ],
        dtype=float,
    )
    return weights / np.sum(weights)


def _move_task_after(route: list[int], task: int, predecessor: int) -> list[int]:
    if task == predecessor or task not in route or predecessor not in route:
        return route
    changed = [item for item in route if item != task]
    position = changed.index(predecessor) + 1
    changed.insert(position, task)
    return changed


def apply_operator(
    state: MissionState,
    donor: MissionState,
    operator: str,
    rng: np.random.Generator,
    problem: JointMissionProblem,
) -> MissionState:
    routes = [list(route) for route in state.routes]
    bases = list(state.bases)
    task_to_route = {
        task: route_index
        for route_index, route in enumerate(routes)
        for task in route
    }
    donor_task_to_route = {
        task: route_index
        for route_index, route in enumerate(donor.routes)
        for task in route
    }

    if operator == "cluster_copy":
        candidates = []
        for donor_route in donor.routes:
            for first_index in range(len(donor_route)):
                for second_index in range(first_index + 1, len(donor_route)):
                    first, second = donor_route[first_index], donor_route[second_index]
                    if task_to_route[first] != task_to_route[second]:
                        candidates.append((first, second))
        if candidates:
            anchor, moved = candidates[int(rng.integers(len(candidates)))]
            target_route = task_to_route[anchor]
            source_route = task_to_route[moved]
            exchange_candidates = [
                task
                for task in routes[target_route]
                if donor_task_to_route.get(task) != donor_task_to_route[moved]
            ]
            if not exchange_candidates:
                exchange_candidates = routes[target_route]
            exchanged = int(rng.choice(exchange_candidates))
            source_position = routes[source_route].index(moved)
            target_position = routes[target_route].index(exchanged)
            routes[source_route][source_position] = exchanged
            routes[target_route][target_position] = moved

    elif operator == "precedence_copy":
        donor_route = donor.routes[int(rng.integers(len(donor.routes)))]
        if len(donor_route) >= 2:
            position = int(rng.integers(len(donor_route) - 1))
            predecessor, task = donor_route[position], donor_route[position + 1]
            current_route = task_to_route.get(task, -1)
            if current_route >= 0 and task_to_route.get(predecessor) == current_route:
                routes[current_route] = _move_task_after(
                    routes[current_route], task, predecessor
                )
            else:
                # Cross-route precedence information becomes a capacity-safe swap.
                source_route = task_to_route[task]
                target_route = task_to_route[predecessor]
                exchanged = int(rng.choice(routes[target_route]))
                source_position = routes[source_route].index(task)
                target_position = routes[target_route].index(exchanged)
                routes[source_route][source_position] = exchanged
                routes[target_route][target_position] = task

    elif operator == "base_copy":
        task = int(rng.integers(problem.n_tasks))
        current_route = task_to_route[task]
        donor_route = donor_task_to_route[task]
        desired_base = donor.bases[donor_route]
        if desired_base in bases:
            other_route = bases.index(desired_base)
            bases[current_route], bases[other_route] = (
                bases[other_route],
                bases[current_route],
            )
        elif desired_base not in problem.unavailable_bases:
            bases[current_route] = desired_base

    elif operator == "route_relay":
        # Current-guided order crossover: a contiguous donor path is relayed
        # into the receiver while all remaining tasks keep their receiver
        # relative order. Fixed route slices preserve exact capacities.
        receiver_flat = [task for route in routes for task in route]
        donor_flat = [task for route in donor.routes for task in route]
        if len(receiver_flat) >= 2:
            left, right = sorted(
                rng.choice(len(receiver_flat), size=2, replace=False)
            )
            child = [-1] * len(receiver_flat)
            child[left : right + 1] = donor_flat[left : right + 1]
            retained = set(child[left : right + 1])
            fill = [task for task in receiver_flat if task not in retained]
            fill_positions = [
                position for position, task in enumerate(child) if task < 0
            ]
            for position, task in zip(fill_positions, fill):
                child[position] = task
            capacity = len(receiver_flat) // len(routes)
            routes = [
                child[
                    route_index * capacity : (route_index + 1) * capacity
                ]
                for route_index in range(len(routes))
            ]

    elif operator == "local_exchange":
        if rng.random() < 0.52:
            route_index = int(rng.integers(len(routes)))
            if len(routes[route_index]) >= 2:
                first, second = sorted(
                    rng.choice(len(routes[route_index]), size=2, replace=False)
                )
                routes[route_index][first : second + 1] = reversed(
                    routes[route_index][first : second + 1]
                )
        else:
            first_route, second_route = rng.choice(
                len(routes), size=2, replace=False
            )
            first_position = int(rng.integers(len(routes[first_route])))
            second_position = int(rng.integers(len(routes[second_route])))
            routes[first_route][first_position], routes[second_route][second_position] = (
                routes[second_route][second_position],
                routes[first_route][first_position],
            )
    else:
        raise ValueError(operator)
    return canonical_state(routes, bases)


def _repair_connectivity(
    state: MissionState,
    problem: JointMissionProblem,
    rng: np.random.Generator,
) -> MissionState:
    if problem.base_link_available is None:
        return state
    if problem._communication_components(list(state.bases)) <= 1:
        return state
    available = _available_bases(problem)
    routes, bases = [list(route) for route in state.routes], list(state.bases)
    candidates = []
    for route_index in range(len(routes)):
        for base in available:
            if base in bases or base == bases[route_index]:
                continue
            trial_bases = bases.copy()
            trial_bases[route_index] = base
            trial = canonical_state(routes, trial_bases)
            components = problem._communication_components(list(trial.bases))
            candidates.append((components, trial))
    if not candidates:
        return state
    minimum_components = min(item[0] for item in candidates)
    best = [item[1] for item in candidates if item[0] == minimum_components]
    return best[int(rng.integers(len(best)))]


def _population_potential(
    problem: JointMissionProblem,
    solutions: list[MissionSolution],
    *,
    feasibility_rank: bool,
) -> np.ndarray:
    if feasibility_rank:
        order = sorted(
            range(len(solutions)),
            key=lambda index: quality_key(problem, solutions[index]),
        )
    else:
        order = np.argsort([solution.objective for solution in solutions]).tolist()
    potential = np.empty(len(solutions), dtype=float)
    for rank, index in enumerate(order):
        potential[index] = rank / max(1, len(solutions) - 1)
    return potential


def _elite_vnd(
    problem: JointMissionProblem,
    state: MissionState,
    solution: MissionSolution,
    rng: np.random.Generator,
    max_evaluations: int,
    *,
    edge_delta_screening: bool = False,
) -> tuple[MissionState, MissionSolution, int]:
    """Counted best-improvement search in the native mission neighbourhood.

    Candidates are base relocations, intra-route permutations, and
    capacity-preserving cross-route exchanges. They are all compared with the
    same feasibility-first rule, and every decode consumes one evaluation.
    """
    if max_evaluations <= 0:
        return state, solution, 0
    routes = [list(route) for route in state.routes]
    bases = list(state.bases)
    candidates: list[MissionState] = []

    for route_index in range(len(routes)):
        for base in _available_bases(problem):
            if base == bases[route_index] or base in bases:
                continue
            changed_bases = bases.copy()
            changed_bases[route_index] = base
            candidates.append(canonical_state(routes, changed_bases))

    # Scalable intra-route 2-opt and relocate neighbourhoods. The previous
    # factorial permutation enumeration was valid for three-task routes but
    # could not support the 24--96-task TII scalability study.
    for route_index, route in enumerate(routes):
        for left in range(len(route) - 1):
            for right in range(left + 1, len(route)):
                changed_routes = [item.copy() for item in routes]
                changed_routes[route_index][left : right + 1] = reversed(
                    changed_routes[route_index][left : right + 1]
                )
                candidates.append(canonical_state(changed_routes, bases))
        for source in range(len(route)):
            for target in range(len(route)):
                if source == target:
                    continue
                changed_routes = [item.copy() for item in routes]
                moved = changed_routes[route_index].pop(source)
                changed_routes[route_index].insert(target, moved)
                candidates.append(canonical_state(changed_routes, bases))

    for first_route in range(len(routes)):
        for second_route in range(first_route + 1, len(routes)):
            for first_position in range(len(routes[first_route])):
                for second_position in range(len(routes[second_route])):
                    changed_routes = [item.copy() for item in routes]
                    (
                        changed_routes[first_route][first_position],
                        changed_routes[second_route][second_position],
                    ) = (
                        changed_routes[second_route][second_position],
                        changed_routes[first_route][first_position],
                    )
                    candidates.append(canonical_state(changed_routes, bases))

    unique_candidates = list(dict.fromkeys(candidates))
    if edge_delta_screening:
        # The screen uses only additive edge-energy/time terms already stored
        # in the Stage-1 matrices. It never queries the mission objective or
        # feasibility decoder. Full candidate evaluation below remains
        # strictly counted against max_evaluations.
        def edge_proxy(candidate: MissionState) -> tuple[float, float]:
            route_energy = []
            route_time = []
            for route, base in zip(candidate.routes, candidate.bases):
                sequence = [
                    base,
                    *[problem.n_bases + task for task in route],
                    base,
                ]
                route_energy.append(
                    sum(
                        problem.library.energy_J[first, second]
                        for first, second in zip(sequence, sequence[1:])
                    )
                )
                route_time.append(
                    sum(
                        problem.library.time_s[first, second]
                        for first, second in zip(sequence, sequence[1:])
                    )
                )
            energy = np.asarray(route_energy, dtype=float)
            elapsed = np.asarray(route_time, dtype=float)
            return (
                float(np.sum(energy) + 0.55e3 * np.max(elapsed, initial=0.0)),
                float(np.std(energy)),
            )

        unique_candidates.sort(key=edge_proxy)
    else:
        rng.shuffle(unique_candidates)
    evaluated = 0
    best_state, best_solution = state, solution
    for candidate in unique_candidates:
        if evaluated >= max_evaluations:
            break
        candidate_solution = evaluate_state(problem, candidate)
        evaluated += 1
        if is_better(problem, candidate_solution, best_solution):
            best_state, best_solution = candidate, candidate_solution
    return best_state, best_solution, evaluated


def _arc_branch_candidate(
    problem: JointMissionProblem,
    receiver: MissionState,
    donor: MissionState,
    rng: np.random.Generator,
    progress: float,
    *,
    coupled_operator: bool,
    base_operator_probability: np.ndarray,
    current_guidance: bool,
    current_pulses: bool,
    thermal_perturbation: bool,
    connectivity_repair: bool,
) -> tuple[MissionState, int]:
    """Generate one counted ARC relaxation branch.

    The function performs structural moves only. Its caller is responsible for
    evaluating the returned state and charging that evaluation to the common
    algorithm budget.
    """
    if coupled_operator:
        operator_probability = coupled_operator_probabilities(
            receiver,
            donor,
            problem.n_tasks,
            progress,
        )
    else:
        operator_probability = base_operator_probability
    operator_index = int(rng.choice(len(OPERATORS), p=operator_probability))
    candidate = apply_operator(
        receiver,
        donor,
        OPERATORS[operator_index],
        rng,
        problem,
    )

    # Scale-aware path relinking along the same current branch. These are
    # representation-level moves; no objective value is queried here.
    if current_guidance and current_pulses:
        max_pulses = max(
            1,
            int(math.ceil(math.log2(problem.n_tasks / 12.0 + 1.0))),
        )
        continue_probability = 0.58 * (1.0 - progress) + 0.12
        for _ in range(1, max_pulses):
            if rng.random() >= continue_probability:
                break
            if coupled_operator:
                pulse_probability = coupled_operator_probabilities(
                    candidate,
                    donor,
                    problem.n_tasks,
                    progress,
                )
            else:
                pulse_probability = base_operator_probability
            pulse_operator = str(rng.choice(OPERATORS, p=pulse_probability))
            candidate = apply_operator(
                candidate,
                donor,
                pulse_operator,
                rng,
                problem,
            )

    if thermal_perturbation and rng.random() < 0.28 * (1.0 - progress) + 0.035:
        candidate = apply_operator(
            candidate,
            donor,
            "local_exchange",
            rng,
            problem,
        )
    if connectivity_repair and rng.random() < 0.30:
        candidate = _repair_connectivity(candidate, problem, rng)
    return candidate, operator_index


def arc_meo(
    problem: JointMissionProblem,
    population_size: int = 40,
    evaluation_budget: int = 5_000,
    seed: int = 1,
    *,
    feasibility_rank: bool = True,
    edge_aware_distance: bool = False,
    adaptive_operators: bool = False,
    connectivity_repair: bool = False,
    elite_vnd: bool = True,
    current_guidance: bool = True,
    thermal_perturbation: bool = True,
    coupled_operator: bool = True,
    current_pulses: bool = True,
    current_branches: int = 2,
    screened_vnd: bool = True,
    reactive_current: bool = False,
    vnd_budget_fraction: float | None = None,
    restart_stagnation: int = 8,
    restart_fraction: float = 1.0 / 6.0,
    grounded_initialization: bool = False,
    name: str = "ARC-MEO",
) -> DiscreteResult:
    rng = np.random.default_rng(seed)
    population = (
        grounded_initial_population(problem, rng, population_size)
        if grounded_initialization
        else initial_population(problem, rng, population_size)
    )
    solutions = [evaluate_state(problem, state) for state in population]
    evaluations = population_size
    best_index = min(
        range(population_size),
        key=lambda index: quality_key(problem, solutions[index]),
    )
    best_state = population[best_index]
    best_solution = solutions[best_index]
    history = [best_solution.objective]
    feasible_history = [float(np.mean([item.feasible for item in solutions]))]
    attempts = {operator: 0 for operator in OPERATORS}
    successes = {operator: 0 for operator in OPERATORS}
    scores = np.ones(len(OPERATORS), dtype=float)
    stagnation = 0
    generations = 0
    vnd_interval = max(4, int(math.ceil(population_size / 8)))
    vnd_evaluations = 0
    if vnd_budget_fraction is None:
        vnd_budget_fraction = (
            0.09 + 0.05 * min(1.0, problem.n_tasks / 48.0)
        )
    vnd_total_cap = max(
        100,
        int(vnd_budget_fraction * evaluation_budget),
    )

    while evaluations < evaluation_budget:
        generations += 1
        progress = evaluations / evaluation_budget
        potential = _population_potential(
            problem, solutions, feasibility_rank=feasibility_rank
        )
        distances = population_distance_matrix(
            population,
            problem.n_tasks,
            edge_aware=edge_aware_distance,
        )
        epsilon = 0.65 + 3.2 * progress**2
        conductance = 1.0 / (
            np.sinh(np.clip(epsilon * distances, 0.0, 25.0)) + 1e-8
        )
        conductance[distances <= 1e-12] = 0.0
        difference = potential[:, None] - potential[None, :]
        if current_guidance:
            if reactive_current:
                # Dual-channel admittance. The normalized reactive channel
                # favours structurally remote, lower-potential terminals early
                # in the run; the dissipative hyperbolic conductance dominates
                # late refinement. This repairs the local-network collapse
                # diagnosed in the v1 ablation without changing the fitness
                # evaluation budget.
                near = np.divide(
                    conductance,
                    np.sum(conductance, axis=1, keepdims=True) + 1e-12,
                )
                far_raw = distances**1.5
                np.fill_diagonal(far_raw, 0.0)
                far = np.divide(
                    far_raw,
                    np.sum(far_raw, axis=1, keepdims=True) + 1e-12,
                )
                dissipative_share = 0.25 + 0.70 * progress
                effective_admittance = (
                    dissipative_share * near
                    + (1.0 - dissipative_share) * far
                )
                current = effective_admittance * np.maximum(difference, 0.0)
            else:
                current = conductance * np.maximum(difference, 0.0)
        else:
            current = (difference > 0.0).astype(float)
        elite_indices = set(np.argsort(potential)[:2].tolist())
        if adaptive_operators:
            operator_probability = (scores + 0.08) / np.sum(scores + 0.08)
        else:
            operator_probability = np.full(len(OPERATORS), 1.0 / len(OPERATORS))

        next_population = population.copy()
        next_solutions = solutions.copy()
        iteration_success = np.zeros(len(OPERATORS))
        iteration_attempt = np.zeros(len(OPERATORS))
        for index in range(population_size):
            if evaluations >= evaluation_budget:
                break
            if index in elite_indices:
                continue
            weights = current[index]
            branch_count = min(
                max(1, int(current_branches)),
                evaluation_budget - evaluations,
            )
            if weights.sum() <= 1e-14:
                donor_pool = np.argsort(potential)[: max(2, population_size // 4)]
                donor_pool = donor_pool[donor_pool != index]
                if donor_pool.size == 0:
                    donor_pool = np.asarray(
                        [item for item in range(population_size) if item != index],
                        dtype=int,
                    )
                donor_indices = np.asarray(
                    rng.choice(
                        donor_pool,
                        size=branch_count,
                        replace=donor_pool.size < branch_count,
                    ),
                    dtype=int,
                ).reshape(-1)
            else:
                active = np.flatnonzero(weights > 1e-14)
                active_probability = weights[active] / np.sum(weights[active])
                donor_indices = np.asarray(
                    rng.choice(
                        active,
                        size=branch_count,
                        replace=active.size < branch_count,
                        p=active_probability,
                    ),
                    dtype=int,
                ).reshape(-1)

            branch_states: list[MissionState] = []
            branch_solutions: list[MissionSolution] = []
            branch_operators: list[int] = []
            for donor_index in donor_indices:
                candidate, operator_index = _arc_branch_candidate(
                    problem,
                    population[index],
                    population[int(donor_index)],
                    rng,
                    progress,
                    coupled_operator=coupled_operator,
                    base_operator_probability=operator_probability,
                    current_guidance=current_guidance,
                    current_pulses=current_pulses,
                    thermal_perturbation=thermal_perturbation,
                    connectivity_repair=connectivity_repair,
                )
                operator = OPERATORS[operator_index]
                attempts[operator] += 1
                iteration_attempt[operator_index] += 1
                branch_states.append(candidate)
                branch_solutions.append(evaluate_state(problem, candidate))
                branch_operators.append(operator_index)
                evaluations += 1

            chosen_branch = min(
                range(len(branch_states)),
                key=lambda branch: quality_key(
                    problem,
                    branch_solutions[branch],
                ),
            )
            candidate = branch_states[chosen_branch]
            candidate_solution = branch_solutions[chosen_branch]
            operator_index = branch_operators[chosen_branch]
            operator = OPERATORS[operator_index]
            accept = is_better(problem, candidate_solution, solutions[index])
            if (
                not accept
                and violation(problem, candidate_solution)
                <= violation(problem, solutions[index]) + 1e-12
            ):
                # Thermal voltage relaxation: retain an external elite, while
                # individual nodes may temporarily move uphill. This is the
                # discrete analogue of finite-temperature current fluctuation
                # and avoids a rapidly frozen interaction graph.
                delta = max(
                    0.0,
                    candidate_solution.objective - solutions[index].objective,
                )
                temperature = 0.18 * (1.0 - progress) + 0.006
                accept = rng.random() < math.exp(-delta / temperature)
            if accept:
                next_population[index] = candidate
                next_solutions[index] = candidate_solution
                successes[operator] += 1
                iteration_success[operator_index] += 1

        population, solutions = next_population, next_solutions
        if adaptive_operators:
            success_rate = np.divide(
                iteration_success,
                iteration_attempt + 1e-9,
            )
            scores = 0.82 * scores + 0.18 * (0.15 + success_rate)

        current_best = min(
            range(population_size),
            key=lambda index: quality_key(problem, solutions[index]),
        )
        if is_better(problem, solutions[current_best], best_solution):
            best_state = population[current_best]
            best_solution = solutions[current_best]
            stagnation = 0
        else:
            stagnation += 1

        # Counted elite intensification. The cap prevents local search from
        # silently receiving more objective evaluations than the baselines.
        if (
            elite_vnd
            and evaluations < evaluation_budget
            and vnd_evaluations < vnd_total_cap
            and (generations % vnd_interval == 0 or stagnation >= 4)
        ):
            # Larger routing instances expose quadratically more meaningful
            # coupled exchanges; reserve a scale-aware, but still strictly
            # counted, fraction of the common evaluation budget for them.
            screening_fraction = 0.09 + 0.05 * min(
                1.0,
                problem.n_tasks / 48.0,
            )
            vnd_cap = min(
                max(0, vnd_total_cap - vnd_evaluations),
                evaluation_budget - evaluations,
            )
            search_state = best_state
            search_solution = best_solution
            search_index: int | None = None
            if stagnation >= 4:
                ranked = sorted(
                    range(population_size),
                    key=lambda item: quality_key(problem, solutions[item]),
                )
                elite_pool = ranked[: max(3, population_size // 5)]
                diverse_pool = [
                    item
                    for item in elite_pool
                    if population[item] != best_state
                ]
                if diverse_pool:
                    search_index = max(
                        diverse_pool,
                        key=lambda item: mission_distance(
                            population[item],
                            best_state,
                            problem.n_tasks,
                            edge_aware=edge_aware_distance,
                        ),
                    )
                    search_state = population[search_index]
                    search_solution = solutions[search_index]
            improved_state, improved_solution, used = _elite_vnd(
                problem,
                search_state,
                search_solution,
                rng,
                vnd_cap,
                edge_delta_screening=screened_vnd,
            )
            evaluations += used
            vnd_evaluations += used
            if (
                search_index is not None
                and is_better(problem, improved_solution, solutions[search_index])
            ):
                population[search_index] = improved_state
                solutions[search_index] = improved_solution
            if is_better(problem, improved_solution, best_solution):
                best_state, best_solution = improved_state, improved_solution
                worst = max(
                    range(population_size),
                    key=lambda index: quality_key(problem, solutions[index]),
                )
                population[worst] = best_state
                solutions[worst] = best_solution
                stagnation = 0

        # Archive elitism.
        worst = max(
            range(population_size),
            key=lambda index: quality_key(problem, solutions[index]),
        )
        if is_better(problem, best_solution, solutions[worst]):
            population[worst] = best_state
            solutions[worst] = best_solution

        # Diversity recovery is state-level and preserves the elite.
        # Branch relaxation uses more evaluations per generation than the
        # original single-branch implementation. A shorter entropy-recovery
        # horizon therefore prevents premature network collapse while keeping
        # the same absolute objective-evaluation budget.
        if (
            stagnation >= max(2, int(restart_stagnation))
            and evaluations < evaluation_budget
        ):
            ranked_worst = sorted(
                range(population_size),
                key=lambda index: quality_key(problem, solutions[index]),
                reverse=True,
            )
            restart_count = min(
                max(
                    2,
                    int(math.ceil(population_size * restart_fraction)),
                ),
                evaluation_budget - evaluations,
            )
            for index in ranked_worst[:restart_count]:
                state = random_state(
                    problem,
                    rng,
                    constructive=bool(rng.integers(2)),
                )
                population[index] = state
                solutions[index] = evaluate_state(problem, state)
                evaluations += 1
            stagnation = 0
        history.append(best_solution.objective)
        feasible_history.append(float(np.mean([item.feasible for item in solutions])))

    return DiscreteResult(
        name=name,
        best_state=best_state,
        best_solution=best_solution,
        history=np.asarray(history),
        feasible_history=np.asarray(feasible_history),
        evaluations=evaluations,
        operator_attempts=attempts,
        operator_successes=successes,
        vnd_evaluations=vnd_evaluations,
    )


# Backward-compatible development name. New manuscripts and experiments use
# ARC-MEO, while legacy scripts can still import fr_dmeo without changing the
# numerical implementation.
fr_dmeo = arc_meo


def arc_meo_v2(
    problem: JointMissionProblem,
    population_size: int = 40,
    evaluation_budget: int = 5_000,
    seed: int = 1,
    *,
    name: str = "ARC-MEO",
) -> DiscreteResult:
    """Frozen scale-aware ARC-MEO v2 policy.

    The policy was selected using the v1 development/diagnostic instances.
    Small assignment graphs use the dual reactive/dissipative current and no
    repeated pulses; larger graphs avoid the destabilizing far-current channel.
    The policy must be evaluated only on layouts/seeds not used to select it.
    """
    n_tasks = problem.n_tasks
    if n_tasks <= 12:
        reactive_current = True
        coupled_operator = False
        current_pulses = False
        current_branches = 1
    elif n_tasks <= 24:
        reactive_current = True
        coupled_operator = False
        current_pulses = False
        current_branches = 2
    elif n_tasks <= 48:
        reactive_current = False
        coupled_operator = True
        current_pulses = True
        current_branches = 2
    else:
        reactive_current = False
        coupled_operator = False
        current_pulses = False
        current_branches = 2
    return arc_meo(
        problem,
        population_size,
        evaluation_budget,
        seed,
        feasibility_rank=True,
        edge_aware_distance=True,
        adaptive_operators=False,
        connectivity_repair=False,
        elite_vnd=True,
        current_guidance=True,
        thermal_perturbation=True,
        coupled_operator=coupled_operator,
        current_pulses=current_pulses,
        current_branches=current_branches,
        screened_vnd=True,
        reactive_current=reactive_current,
        name=name,
    )


def _operational_distance_matrix(
    solutions: list[MissionSolution],
) -> np.ndarray:
    """Pairwise distance between resource-use profiles.

    Route identities are canonicalized by base index in ``MissionState``.
    Sorting the per-route battery profiles makes the operational term robust
    to any remaining route-label symmetry.
    """
    battery = np.asarray(
        [np.sort(solution.battery_utilization) for solution in solutions],
        dtype=float,
    )
    makespan = np.asarray(
        [solution.makespan_s for solution in solutions],
        dtype=float,
    )
    balance = np.asarray(
        [solution.balance_cv for solution in solutions],
        dtype=float,
    )

    battery_scale = max(float(np.ptp(battery)), 1e-9)
    makespan_scale = max(float(np.ptp(makespan)), 1e-9)
    balance_scale = max(float(np.ptp(balance)), 1e-9)
    battery_distance = np.mean(
        np.abs(battery[:, None, :] - battery[None, :, :]),
        axis=2,
    ) / battery_scale
    makespan_distance = (
        np.abs(makespan[:, None] - makespan[None, :])
        / makespan_scale
    )
    balance_distance = (
        np.abs(balance[:, None] - balance[None, :])
        / balance_scale
    )
    distance = (
        0.60 * battery_distance
        + 0.25 * makespan_distance
        + 0.15 * balance_distance
    )
    np.fill_diagonal(distance, 0.0)
    return np.clip(distance, 0.0, 1.0)


def _transfer_gain_matrix(
    problem: JointMissionProblem,
    population: list[MissionState],
    solutions: list[MissionSolution],
) -> np.ndarray:
    """Estimate useful donor conductance from route-resource transfer gain."""
    task_count = problem.n_tasks
    task_index = np.arange(task_count)
    task_base = np.asarray(
        [
            _task_base_vector(state, task_count)
            for state in population
        ],
        dtype=int,
    )
    task_nodes = problem.n_bases + task_index
    base_task_cost = (
        problem.library.energy_J[: problem.n_bases, task_nodes]
        + problem.library.energy_J[task_nodes, : problem.n_bases].T
    ) / 1e5
    if problem.communication_rate_Mbps is not None:
        rates = problem.communication_rate_Mbps
        base_task_cost = (
            base_task_cost
            + 0.8 / np.maximum(rates, 1e-3)
            + 12.0
            * (
                rates + 1e-12
                < problem.mission.min_uplink_rate_Mbps
            )
        )

    donor_cost = np.asarray(
        [
            base_task_cost[assignment, task_index]
            for assignment in task_base
        ],
        dtype=float,
    )
    gain = np.zeros((len(population), len(population)), dtype=float)
    for receiver_index, (state, solution) in enumerate(
        zip(population, solutions)
    ):
        task_weight = np.ones(task_count, dtype=float)
        route_utilization = solution.battery_utilization
        utilization_scale = max(
            float(np.max(route_utilization, initial=1.0)),
            1e-9,
        )
        for route_index, route in enumerate(state.routes):
            task_weight[np.asarray(route, dtype=int)] = (
                0.35
                + 0.65
                * route_utilization[route_index]
                / utilization_scale
            )
        current_cost = donor_cost[receiver_index]
        improvements = np.maximum(
            current_cost[None, :] - donor_cost,
            0.0,
        )
        changes = task_base != task_base[receiver_index][None, :]
        gain[receiver_index] = np.sum(
            improvements * changes * task_weight[None, :],
            axis=1,
        )
    np.fill_diagonal(gain, 0.0)
    return np.divide(
        gain,
        np.sum(gain, axis=1, keepdims=True) + 1e-12,
    )


def _environmental_selection(
    problem: JointMissionProblem,
    states: list[MissionState],
    solutions: list[MissionSolution],
    population_size: int,
) -> tuple[list[MissionState], list[MissionSolution]]:
    """Feasibility-first survivor selection with a bounded diversity tier."""
    best_by_state: dict[MissionState, MissionSolution] = {}
    for state, solution in zip(states, solutions):
        incumbent = best_by_state.get(state)
        if incumbent is None or is_better(problem, solution, incumbent):
            best_by_state[state] = solution
    ordered_states = sorted(
        best_by_state,
        key=lambda state: quality_key(problem, best_by_state[state]),
    )
    if len(ordered_states) <= population_size:
        selected = ordered_states
    else:
        quality_count = max(2, int(math.ceil(0.70 * population_size)))
        pool_states = ordered_states[
            : min(len(ordered_states), 2 * population_size)
        ]
        # Compute the complete diversity matrix once.  The previous
        # implementation repeatedly reconstructed task/base vectors inside
        # nested Python loops, which changed no decisions but made the
        # experimental method appear 10--20 times slower at N >= 96.
        distance = population_distance_matrix(
            pool_states,
            problem.n_tasks,
            edge_aware=False,
        )
        selected_indices = list(range(quality_count))
        candidate_indices = list(
            range(quality_count, len(pool_states))
        )
        while (
            len(selected_indices) < population_size
            and candidate_indices
        ):
            min_distance = np.min(
                distance[
                    np.ix_(candidate_indices, selected_indices)
                ],
                axis=1,
            )
            chosen_position = int(np.argmax(min_distance))
            selected_indices.append(
                candidate_indices.pop(chosen_position)
            )
        selected = [pool_states[index] for index in selected_indices]
        if len(selected) < population_size:
            selected.extend(
                state
                for state in ordered_states
                if state not in selected
            )
            selected = selected[:population_size]
    selected_solutions = [best_by_state[state] for state in selected]
    return selected, selected_solutions


def _operator_reward(
    problem: JointMissionProblem,
    incumbent: MissionSolution,
    candidate: MissionSolution,
) -> float:
    incumbent_violation = violation(problem, incumbent)
    candidate_violation = violation(problem, candidate)
    if candidate_violation + 1e-12 < incumbent_violation:
        return 1.0 + min(
            2.0,
            (incumbent_violation - candidate_violation)
            / max(incumbent_violation, 1e-6),
        )
    if incumbent_violation <= 1e-12 and candidate_violation <= 1e-12:
        gain = (
            incumbent.objective - candidate.objective
        ) / max(abs(incumbent.objective), 1e-9)
        return max(0.0, min(2.0, 100.0 * gain))
    return 0.0


def _route_proxy(
    problem: JointMissionProblem,
    route: list[int],
    base: int,
) -> float:
    sequence = [
        base,
        *[problem.n_bases + task for task in route],
        base,
    ]
    energy = sum(
        problem.library.energy_J[first, second]
        for first, second in zip(sequence, sequence[1:])
    )
    elapsed = sum(
        problem.library.time_s[first, second]
        for first, second in zip(sequence, sequence[1:])
    )
    radio_penalty = 0.0
    if problem.communication_rate_Mbps is not None:
        rates = problem.communication_rate_Mbps[base, route]
        threshold = problem.mission.min_uplink_rate_Mbps
        radio_penalty = float(
            30.0 * np.sum(rates + 1e-12 < threshold)
            + np.sum(1.0 / np.maximum(rates, 1e-3))
        )
    return float(energy / 1e5 + 0.12 * elapsed / 60.0 + radio_penalty)


def _joint_base_repair(
    problem: JointMissionProblem,
    routes: list[list[int]],
    current_bases: list[int],
) -> list[int]:
    """Greedy regret matching for the coupled route-to-base assignment."""
    available = _available_bases(problem)
    if len(available) < len(routes):
        return current_bases
    costs = np.asarray(
        [
            [
                _route_proxy(problem, route, base)
                for base in available
            ]
            for route in routes
        ],
        dtype=float,
    )
    assigned: dict[int, int] = {}
    unused = set(range(len(available)))
    while len(assigned) < len(routes):
        best_route = None
        best_regret = -np.inf
        best_choice = None
        for route_index in range(len(routes)):
            if route_index in assigned:
                continue
            choices = sorted(
                unused,
                key=lambda index: costs[route_index, index],
            )
            if not choices:
                break
            first = choices[0]
            second_cost = (
                costs[route_index, choices[1]]
                if len(choices) > 1
                else costs[route_index, first] + 1e6
            )
            regret = second_cost - costs[route_index, first]
            if regret > best_regret:
                best_regret = regret
                best_route = route_index
                best_choice = first
        if best_route is None or best_choice is None:
            return current_bases
        assigned[best_route] = available[best_choice]
        unused.remove(best_choice)
    return [assigned[index] for index in range(len(routes))]


def _current_bottleneck_rewire(
    problem: JointMissionProblem,
    state: MissionState,
    solution: MissionSolution,
    donor: MissionState,
    rng: np.random.Generator,
) -> MissionState:
    """Relay donor information into the receiver's operational bottleneck.

    The move uses already evaluated route-energy profiles and Stage-1 edge
    matrices only. It does not invoke the mission objective and therefore does
    not hide additional objective evaluations.
    """
    routes = [list(route) for route in state.routes]
    bases = list(state.bases)
    if len(routes) < 2:
        return state
    worst_route = int(np.argmax(solution.battery_utilization))
    donor_assignment = _task_base_vector(donor, problem.n_tasks)

    marginal: list[tuple[float, int]] = []
    route = routes[worst_route]
    base = bases[worst_route]
    sequence = [base, *[problem.n_bases + task for task in route], base]
    for position, task in enumerate(route):
        previous_node = sequence[position]
        task_node = problem.n_bases + task
        next_node = sequence[position + 2]
        saving = (
            problem.library.energy_J[previous_node, task_node]
            + problem.library.energy_J[task_node, next_node]
            - problem.library.energy_J[previous_node, next_node]
        )
        marginal.append((float(saving), task))
    marginal.sort(reverse=True)
    candidate_tasks = [
        task
        for _, task in marginal[: min(4, len(marginal))]
    ]
    if not candidate_tasks:
        return state

    best_state = state
    best_proxy = sum(
        _route_proxy(problem, route, base)
        for route, base in zip(routes, bases)
    )
    best_routes: list[list[int]] | None = None
    for task in candidate_tasks:
        desired_base = int(donor_assignment[task])
        preferred_routes = [
            index
            for index, current_base in enumerate(bases)
            if current_base == desired_base and index != worst_route
        ]
        if not preferred_routes:
            preferred_routes = sorted(
                (
                    index
                    for index in range(len(routes))
                    if index != worst_route
                ),
                key=lambda index: (
                    problem.library.energy_J[
                        bases[index],
                        problem.n_bases + task,
                    ]
                    + problem.library.energy_J[
                        problem.n_bases + task,
                        bases[index],
                    ]
                ),
            )[:2]
        for target_route in preferred_routes:
            exchange_order = list(routes[target_route])
            rng.shuffle(exchange_order)
            for exchanged in exchange_order:
                changed = [item.copy() for item in routes]
                first_position = changed[worst_route].index(task)
                second_position = changed[target_route].index(exchanged)
                changed[worst_route][first_position] = exchanged
                changed[target_route][second_position] = task
                proxy = sum(
                    _route_proxy(problem, changed_route, current_base)
                    for changed_route, current_base in zip(changed, bases)
                )
                if proxy + 1e-12 < best_proxy:
                    best_proxy = proxy
                    best_routes = changed
                    best_state = canonical_state(changed, bases)
    if best_routes is not None:
        repaired_bases = _joint_base_repair(
            problem,
            best_routes,
            bases,
        )
        repaired_proxy = sum(
            _route_proxy(problem, changed_route, changed_base)
            for changed_route, changed_base in zip(
                best_routes,
                repaired_bases,
            )
        )
        if repaired_proxy + 1e-12 < best_proxy:
            best_state = canonical_state(best_routes, repaired_bases)
    return best_state


def arc_meo_v3_experimental(
    problem: JointMissionProblem,
    population_size: int = 30,
    evaluation_budget: int = 5_000,
    seed: int = 1,
    *,
    use_admittance: bool = True,
    use_operational_channel: bool = True,
    use_operator_credit: bool = True,
    use_diversity_selection: bool = True,
    use_current_rewire: bool = True,
    use_vnd: bool = True,
    grounded_initialization: bool = True,
    name: str = "ARC-MEO-v3-experimental",
) -> DiscreteResult:
    """Development-only resource-aware ARC-MEO variant.

    The method contains three separable mechanisms:

    1. a structural/operational dual-channel admittance graph;
    2. gain-per-evaluation operator credit;
    3. feasibility-first environmental selection with a diversity tier.

    Its VND call interval and 9% evaluation cap are identical to the strong
    Memetic-GA-VND control, preventing hidden local-search budget advantages.
    """
    rng = np.random.default_rng(seed)
    population = (
        grounded_initial_population(problem, rng, population_size)
        if grounded_initialization
        else initial_population(problem, rng, population_size)
    )
    solutions = [evaluate_state(problem, state) for state in population]
    evaluations = population_size
    best_index = min(
        range(population_size),
        key=lambda index: quality_key(problem, solutions[index]),
    )
    best_state = population[best_index]
    best_solution = solutions[best_index]
    history = [best_solution.objective]
    feasible_history = [
        float(np.mean([solution.feasible for solution in solutions]))
    ]
    operator_credit = np.ones(len(ARC_V3_OPERATORS), dtype=float)
    attempts = {operator: 0 for operator in ARC_V3_OPERATORS}
    successes = {operator: 0 for operator in ARC_V3_OPERATORS}
    stagnation = 0
    generation = 0
    vnd_interval = max(4, int(math.ceil(population_size / 8)))
    vnd_evaluations = 0
    vnd_total_cap = max(100, int(0.09 * evaluation_budget))

    while evaluations < evaluation_budget:
        generation += 1
        progress = evaluations / evaluation_budget
        potential = _population_potential(
            problem,
            solutions,
            feasibility_rank=True,
        )
        structural_distance = population_distance_matrix(
            population,
            problem.n_tasks,
            edge_aware=False,
        )
        if use_operational_channel:
            operational_distance = _operational_distance_matrix(solutions)
            distance = (
                0.72 * structural_distance
                + 0.28 * operational_distance
            )
            transfer_gain = _transfer_gain_matrix(
                problem,
                population,
                solutions,
            )
        else:
            distance = structural_distance
            transfer_gain = np.zeros_like(distance)

        voltage_drop = np.maximum(
            potential[:, None] - potential[None, :],
            0.0,
        )
        if use_admittance:
            epsilon = 0.55 + 3.45 * progress**2
            near = 1.0 / (
                np.sinh(np.clip(epsilon * distance, 0.0, 25.0))
                + 1e-8
            )
            near[distance <= 1e-12] = 0.0
            near = np.divide(
                near,
                np.sum(near, axis=1, keepdims=True) + 1e-12,
            )
            quality_gate = np.exp(
                -(2.0 + 4.0 * progress) * potential[None, :]
            )
            gated_near = near * quality_gate
            gated_near = np.divide(
                gated_near,
                np.sum(gated_near, axis=1, keepdims=True) + 1e-12,
            )
            far = distance**1.35
            np.fill_diagonal(far, 0.0)
            far = np.divide(
                far,
                np.sum(far, axis=1, keepdims=True) + 1e-12,
            )
            dissipative_share = 0.65 + 0.20 * progress
            transfer_share = (
                0.25 - 0.15 * progress
                if use_operational_channel
                else 0.0
            )
            far_share = max(
                0.0,
                1.0 - dissipative_share - transfer_share,
            )
            admittance = (
                dissipative_share * gated_near
                + transfer_share * transfer_gain
                + far_share * far
            )
            current = admittance * voltage_drop
        else:
            current = voltage_drop

        elite = set(np.argsort(potential)[:2].tolist())
        offspring: list[MissionState] = []
        offspring_solutions: list[MissionSolution] = []
        reward_sum = np.zeros(len(ARC_V3_OPERATORS), dtype=float)
        reward_count = np.zeros(len(ARC_V3_OPERATORS), dtype=float)

        for receiver_index in range(population_size):
            if evaluations >= evaluation_budget:
                break
            if receiver_index in elite:
                continue
            donor_weights = current[receiver_index].copy()
            donor_weights[receiver_index] = 0.0
            if donor_weights.sum() <= 1e-14:
                donor_pool = np.argsort(potential)[
                    : max(2, population_size // 3)
                ]
                donor_pool = donor_pool[donor_pool != receiver_index]
                donor_index = int(rng.choice(donor_pool))
            else:
                donor_weights /= donor_weights.sum()
                donor_index = int(
                    rng.choice(population_size, p=donor_weights)
                )

            structural_probability = coupled_operator_probabilities(
                population[receiver_index],
                population[donor_index],
                problem.n_tasks,
                progress,
            )
            rewire_mass = (
                min(0.18, 0.08 + 0.06 * progress)
                if use_current_rewire and stagnation >= 3
                else 0.0
            )
            structural_probability = np.concatenate(
                (
                    (1.0 - rewire_mass) * structural_probability,
                    np.asarray([rewire_mass]),
                )
            )
            if use_operator_credit:
                credit_probability = (
                    operator_credit + 0.08
                ) / np.sum(operator_credit + 0.08)
                if not use_current_rewire:
                    credit_probability[-1] = 0.0
                    credit_probability /= np.sum(credit_probability)
                credit_share = 0.25 + 0.55 * progress
                operator_probability = (
                    (1.0 - credit_share) * structural_probability
                    + credit_share * credit_probability
                )
            else:
                operator_probability = structural_probability
            operator_index = int(
                rng.choice(
                    len(ARC_V3_OPERATORS),
                    p=operator_probability,
                )
            )
            operator = ARC_V3_OPERATORS[operator_index]
            if operator == "current_rewire":
                candidate = _current_bottleneck_rewire(
                    problem,
                    population[receiver_index],
                    solutions[receiver_index],
                    population[donor_index],
                    rng,
                )
                if candidate == population[receiver_index]:
                    fallback_probability = (
                        coupled_operator_probabilities(
                            population[receiver_index],
                            population[donor_index],
                            problem.n_tasks,
                            progress,
                        )
                    )
                    fallback_operator = str(
                        rng.choice(OPERATORS, p=fallback_probability)
                    )
                    candidate = apply_operator(
                        population[receiver_index],
                        population[donor_index],
                        fallback_operator,
                        rng,
                        problem,
                    )
            else:
                candidate = apply_operator(
                    population[receiver_index],
                    population[donor_index],
                    operator,
                    rng,
                    problem,
                )
            # A second current-guided structural pulse is allowed early on
            # for large routing graphs. It does not query the objective.
            if (
                problem.n_tasks >= 48
                and rng.random() < 0.42 * (1.0 - progress)
            ):
                pulse_probability = coupled_operator_probabilities(
                    candidate,
                    population[donor_index],
                    problem.n_tasks,
                    progress,
                )
                pulse_operator = str(
                    rng.choice(OPERATORS, p=pulse_probability)
                )
                candidate = apply_operator(
                    candidate,
                    population[donor_index],
                    pulse_operator,
                    rng,
                    problem,
                )
            candidate_solution = evaluate_state(problem, candidate)
            evaluations += 1
            attempts[operator] += 1
            reward_count[operator_index] += 1.0
            reward_sum[operator_index] += _operator_reward(
                problem,
                solutions[receiver_index],
                candidate_solution,
            )
            if is_better(
                problem,
                candidate_solution,
                solutions[receiver_index],
            ):
                successes[operator] += 1
            offspring.append(candidate)
            offspring_solutions.append(candidate_solution)

        if use_operator_credit:
            observed_reward = np.divide(
                reward_sum,
                reward_count + 1e-12,
            )
            operator_credit = (
                0.82 * operator_credit
                + 0.18 * (0.10 + observed_reward)
            )

        combined_states = population + offspring
        combined_solutions = solutions + offspring_solutions
        if use_diversity_selection:
            population, solutions = _environmental_selection(
                problem,
                combined_states,
                combined_solutions,
                population_size,
            )
        else:
            ordered = sorted(
                range(len(combined_states)),
                key=lambda index: quality_key(
                    problem,
                    combined_solutions[index],
                ),
            )[:population_size]
            population = [combined_states[index] for index in ordered]
            solutions = [combined_solutions[index] for index in ordered]

        current_best = min(
            range(len(population)),
            key=lambda index: quality_key(problem, solutions[index]),
        )
        if is_better(problem, solutions[current_best], best_solution):
            best_state = population[current_best]
            best_solution = solutions[current_best]
            stagnation = 0
        else:
            stagnation += 1

        if (
            use_vnd
            and evaluations < evaluation_budget
            and vnd_evaluations < vnd_total_cap
            and (generation % vnd_interval == 0 or stagnation >= 4)
        ):
            vnd_cap = min(
                max(0, vnd_total_cap - vnd_evaluations),
                evaluation_budget - evaluations,
            )
            improved_state, improved_solution, used = _elite_vnd(
                problem,
                best_state,
                best_solution,
                rng,
                vnd_cap,
                edge_delta_screening=True,
            )
            evaluations += used
            vnd_evaluations += used
            if is_better(problem, improved_solution, best_solution):
                best_state = improved_state
                best_solution = improved_solution
                stagnation = 0
                worst = max(
                    range(len(population)),
                    key=lambda index: quality_key(
                        problem,
                        solutions[index],
                    ),
                )
                population[worst] = best_state
                solutions[worst] = best_solution

        if stagnation >= 9 and evaluations < evaluation_budget:
            restart_count = min(
                max(2, population_size // 8),
                evaluation_budget - evaluations,
            )
            ordered_worst = sorted(
                range(len(population)),
                key=lambda index: quality_key(
                    problem,
                    solutions[index],
                ),
                reverse=True,
            )
            for index in ordered_worst[:restart_count]:
                population[index] = random_state(
                    problem,
                    rng,
                    constructive=True,
                )
                solutions[index] = evaluate_state(
                    problem,
                    population[index],
                )
                evaluations += 1
            stagnation = 0

        history.append(best_solution.objective)
        feasible_history.append(
            float(np.mean([solution.feasible for solution in solutions]))
        )

    return DiscreteResult(
        name=name,
        best_state=best_state,
        best_solution=best_solution,
        history=np.asarray(history),
        feasible_history=np.asarray(feasible_history),
        evaluations=evaluations,
        operator_attempts=attempts,
        operator_successes=successes,
        vnd_evaluations=vnd_evaluations,
    )


def arc_meo_v3(
    problem: JointMissionProblem,
    population_size: int = 30,
    evaluation_budget: int = 5_000,
    seed: int = 1,
    *,
    current_guidance: bool = True,
    thermal_perturbation: bool = True,
    grounded_initialization: bool = True,
    name: str = "ARC-MEO",
) -> DiscreteResult:
    """Frozen scale-aware ARC-MEO selected on Bear Creek development data.

    N <= 48 uses the compact thermal-current policy.  N > 48 uses the
    resource-aware dual-channel current with diversity-tier environmental
    selection; the expensive bottleneck-rewire operator is disabled because
    it did not justify its runtime on the development set.  Both profiles use
    graph-grounded initialization and an identical cumulative 9% VND cap.
    Do not tune this wrapper on the external Locust Ridge test set.
    """
    if problem.n_tasks > 48:
        return arc_meo_v3_experimental(
            problem,
            population_size,
            evaluation_budget,
            seed,
            use_admittance=current_guidance,
            use_operational_channel=True,
            use_operator_credit=True,
            use_diversity_selection=True,
            use_current_rewire=False,
            use_vnd=True,
            grounded_initialization=grounded_initialization,
            name=name,
        )
    return arc_meo(
        problem,
        population_size,
        evaluation_budget,
        seed,
        feasibility_rank=True,
        edge_aware_distance=False,
        adaptive_operators=False,
        connectivity_repair=False,
        elite_vnd=True,
        current_guidance=current_guidance,
        thermal_perturbation=thermal_perturbation,
        coupled_operator=False,
        current_pulses=False,
        current_branches=1,
        screened_vnd=True,
        reactive_current=False,
        vnd_budget_fraction=0.09,
        restart_stagnation=8,
        restart_fraction=1.0 / 6.0,
        grounded_initialization=grounded_initialization,
        name=name,
    )


def _ordered_crossover(
    first: np.ndarray, second: np.ndarray, rng: np.random.Generator
) -> np.ndarray:
    size = len(first)
    left, right = sorted(rng.choice(size, size=2, replace=False))
    child = np.full(size, -1, dtype=int)
    child[left : right + 1] = first[left : right + 1]
    fill = [item for item in second if item not in set(child[left : right + 1])]
    positions = [index for index in range(size) if child[index] < 0]
    child[positions] = fill
    return child


def _state_permutation(state: MissionState) -> np.ndarray:
    return np.asarray([task for route in state.routes for task in route], dtype=int)


def _state_from_permutation(
    permutation: np.ndarray, bases: list[int], k: int
) -> MissionState:
    capacity = len(permutation) // k
    routes = [
        permutation[index * capacity : (index + 1) * capacity].tolist()
        for index in range(k)
    ]
    return canonical_state(routes, bases)


def discrete_ga(
    problem: JointMissionProblem,
    population_size: int = 40,
    evaluation_budget: int = 5_000,
    seed: int = 1,
    name: str = "DGA",
) -> DiscreteResult:
    rng = np.random.default_rng(seed)
    population = initial_population(problem, rng, population_size)
    solutions = [evaluate_state(problem, state) for state in population]
    evaluations = population_size
    best_index = min(
        range(population_size),
        key=lambda index: quality_key(problem, solutions[index]),
    )
    best_state, best_solution = population[best_index], solutions[best_index]
    history, feasible_history = [], []
    while evaluations < evaluation_budget:
        order = sorted(
            range(population_size),
            key=lambda index: quality_key(problem, solutions[index]),
        )
        next_population = [population[order[0]], population[order[1]]]
        next_solutions = [solutions[order[0]], solutions[order[1]]]
        while len(next_population) < population_size and evaluations < evaluation_budget:
            parent_indices = []
            for _ in range(2):
                tournament = rng.choice(population_size, size=3, replace=False)
                parent_indices.append(
                    min(
                        tournament,
                        key=lambda index: quality_key(problem, solutions[index]),
                    )
                )
            first, second = (
                population[parent_indices[0]],
                population[parent_indices[1]],
            )
            permutation = _ordered_crossover(
                _state_permutation(first),
                _state_permutation(second),
                rng,
            )
            bases = list(first.bases)
            for index in range(len(bases)):
                if rng.random() < 0.5:
                    desired = second.bases[index]
                    if desired not in bases:
                        bases[index] = desired
            child = _state_from_permutation(permutation, bases, len(first.routes))
            if rng.random() < 0.55:
                child = apply_operator(
                    child,
                    second,
                    str(rng.choice(OPERATORS)),
                    rng,
                    problem,
                )
            child_solution = evaluate_state(problem, child)
            evaluations += 1
            next_population.append(child)
            next_solutions.append(child_solution)
        while len(next_population) < population_size:
            next_population.append(population[order[len(next_population)]])
            next_solutions.append(solutions[order[len(next_solutions)]])
        population, solutions = next_population, next_solutions
        current_best = min(
            range(population_size),
            key=lambda index: quality_key(problem, solutions[index]),
        )
        if is_better(problem, solutions[current_best], best_solution):
            best_state, best_solution = population[current_best], solutions[current_best]
        history.append(best_solution.objective)
        feasible_history.append(float(np.mean([item.feasible for item in solutions])))
    return DiscreteResult(
        name,
        best_state,
        best_solution,
        np.asarray(history),
        np.asarray(feasible_history),
        evaluations,
    )


def memetic_ga_vnd(
    problem: JointMissionProblem,
    population_size: int = 40,
    evaluation_budget: int = 5_000,
    seed: int = 1,
    name: str = "Memetic-GA-VND",
    *,
    grounded_initialization: bool = False,
) -> DiscreteResult:
    """Strong fair baseline: direct-discrete GA plus counted elite VND.

    It shares the native representation, initialization, feasibility rule and
    local-search neighbourhood with ARC-MEO. The only absent component is the
    admittance-current population interaction, making it a stringent control
    for the claimed MEO contribution.
    """
    rng = np.random.default_rng(seed)
    population = (
        grounded_initial_population(problem, rng, population_size)
        if grounded_initialization
        else initial_population(problem, rng, population_size)
    )
    solutions = [evaluate_state(problem, state) for state in population]
    evaluations = population_size
    best_index = min(
        range(population_size),
        key=lambda index: quality_key(problem, solutions[index]),
    )
    best_state, best_solution = population[best_index], solutions[best_index]
    history = [best_solution.objective]
    feasible_history = [float(np.mean([item.feasible for item in solutions]))]
    generation = 0
    stagnation = 0
    vnd_interval = max(4, int(math.ceil(population_size / 8)))
    vnd_evaluations = 0
    vnd_total_cap = max(100, int(0.09 * evaluation_budget))

    while evaluations < evaluation_budget:
        generation += 1
        order = sorted(
            range(population_size),
            key=lambda index: quality_key(problem, solutions[index]),
        )
        next_population = [population[order[0]], population[order[1]]]
        next_solutions = [solutions[order[0]], solutions[order[1]]]
        while (
            len(next_population) < population_size
            and evaluations < evaluation_budget
        ):
            parent_indices = []
            for _ in range(2):
                tournament = rng.choice(population_size, size=3, replace=False)
                parent_indices.append(
                    min(
                        tournament,
                        key=lambda index: quality_key(problem, solutions[index]),
                    )
                )
            first = population[parent_indices[0]]
            second = population[parent_indices[1]]
            permutation = _ordered_crossover(
                _state_permutation(first),
                _state_permutation(second),
                rng,
            )
            bases = list(first.bases)
            for index in range(len(bases)):
                if rng.random() < 0.5:
                    desired = second.bases[index]
                    if desired not in bases:
                        bases[index] = desired
            child = _state_from_permutation(permutation, bases, len(first.routes))
            if rng.random() < 0.60:
                child = apply_operator(
                    child,
                    second,
                    str(rng.choice(OPERATORS)),
                    rng,
                    problem,
                )
            child_solution = evaluate_state(problem, child)
            evaluations += 1
            next_population.append(child)
            next_solutions.append(child_solution)

        while len(next_population) < population_size:
            source = order[min(len(next_population), population_size - 1)]
            next_population.append(population[source])
            next_solutions.append(solutions[source])
        population, solutions = next_population, next_solutions

        current_best = min(
            range(population_size),
            key=lambda index: quality_key(problem, solutions[index]),
        )
        if is_better(problem, solutions[current_best], best_solution):
            best_state = population[current_best]
            best_solution = solutions[current_best]
            stagnation = 0
        else:
            stagnation += 1

        if (
            evaluations < evaluation_budget
            and vnd_evaluations < vnd_total_cap
            and (generation % vnd_interval == 0 or stagnation >= 4)
        ):
            vnd_cap = min(
                max(0, vnd_total_cap - vnd_evaluations),
                evaluation_budget - evaluations,
            )
            improved_state, improved_solution, used = _elite_vnd(
                problem,
                best_state,
                best_solution,
                rng,
                vnd_cap,
            )
            evaluations += used
            vnd_evaluations += used
            if is_better(problem, improved_solution, best_solution):
                best_state, best_solution = improved_state, improved_solution
                stagnation = 0

        worst = max(
            range(population_size),
            key=lambda index: quality_key(problem, solutions[index]),
        )
        if is_better(problem, best_solution, solutions[worst]):
            population[worst] = best_state
            solutions[worst] = best_solution
        history.append(best_solution.objective)
        feasible_history.append(float(np.mean([item.feasible for item in solutions])))

    return DiscreteResult(
        name=name,
        best_state=best_state,
        best_solution=best_solution,
        history=np.asarray(history),
        feasible_history=np.asarray(feasible_history),
        evaluations=evaluations,
        vnd_evaluations=vnd_evaluations,
    )


def alns(
    problem: JointMissionProblem,
    population_size: int = 40,
    evaluation_budget: int = 5_000,
    seed: int = 1,
    name: str = "ALNS",
) -> DiscreteResult:
    rng = np.random.default_rng(seed)
    starts = initial_population(problem, rng, population_size)
    start_solutions = [evaluate_state(problem, state) for state in starts]
    evaluations = population_size
    best_index = min(
        range(population_size),
        key=lambda index: quality_key(problem, start_solutions[index]),
    )
    current, current_solution = starts[best_index], start_solutions[best_index]
    best_state, best_solution = current, current_solution
    history, feasible_history = [], []
    scores = np.ones(len(OPERATORS))
    attempts = {operator: 0 for operator in OPERATORS}
    successes = {operator: 0 for operator in OPERATORS}
    while evaluations < evaluation_budget:
        progress = evaluations / evaluation_budget
        probabilities = (scores + 0.1) / np.sum(scores + 0.1)
        operator_index = int(rng.choice(len(OPERATORS), p=probabilities))
        operator = OPERATORS[operator_index]
        attempts[operator] += 1
        donor = starts[int(rng.integers(len(starts)))]
        candidate = apply_operator(current, donor, operator, rng, problem)
        if rng.random() < 0.25:
            candidate = apply_operator(
                candidate, donor, "local_exchange", rng, problem
            )
        candidate_solution = evaluate_state(problem, candidate)
        evaluations += 1
        delta = candidate_solution.objective - current_solution.objective
        temperature = 0.35 * (1.0 - progress) + 0.01
        accept = is_better(problem, candidate_solution, current_solution)
        if not accept and violation(problem, candidate_solution) <= violation(
            problem, current_solution
        ) + 1e-12:
            accept = rng.random() < math.exp(-max(0.0, delta) / temperature)
        if accept:
            current, current_solution = candidate, candidate_solution
            successes[operator] += 1
            scores[operator_index] = 0.85 * scores[operator_index] + 0.15 * 2.0
        else:
            scores[operator_index] = 0.92 * scores[operator_index] + 0.08 * 0.2
        if is_better(problem, current_solution, best_solution):
            best_state, best_solution = current, current_solution
        if evaluations % 350 == 0 and evaluations < evaluation_budget:
            # Multi-start diversification under the same evaluation budget.
            current = random_state(problem, rng, constructive=True)
            current_solution = evaluate_state(problem, current)
            evaluations += 1
            # The restart is a charged objective evaluation and therefore
            # must participate in the global-incumbent update.  Without this
            # check, ALNS could evaluate a new best restart state and then
            # discard it before the next iteration, making the returned best
            # inconsistent with a true per-evaluation convergence trace.
            if is_better(problem, current_solution, best_solution):
                best_state, best_solution = current, current_solution
        history.append(best_solution.objective)
        feasible_history.append(float(best_solution.feasible))
    return DiscreteResult(
        name,
        best_state,
        best_solution,
        np.asarray(history),
        np.asarray(feasible_history),
        evaluations,
        attempts,
        successes,
    )
