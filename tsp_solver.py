"""
Solves the Travelling Salesperson Problem using Google OR-Tools.

The cost metric is travel time (seconds) so the solver finds the route
that minimises total driving time, not total distance.
"""

from ortools.constraint_solver import pywrapcp, routing_enums_pb2

_UNREACHABLE = 10 ** 9


def solve_tsp(time_matrix: list[list[int]], depot: int = 0) -> tuple[list[int], int]:
    """Find the shortest-time route visiting every location exactly once.

    Args:
        time_matrix: N×N matrix of driving durations in seconds.
        depot:       Index of the start/end location (warehouse / origin).

    Returns:
        (route, total_seconds) where route is an ordered list of location
        indices beginning and ending at the depot.

    Raises:
        RuntimeError: on invalid inputs or if OR-Tools cannot find a solution.
    """
    n = len(time_matrix)

    if n < 2:
        raise RuntimeError(
            f"time_matrix has only {n} location(s). "
            "At least 2 are required (depot + 1 delivery stop)."
        )
    if not (0 <= depot < n):
        raise RuntimeError(
            f"depot index {depot} is out of range for a matrix of size {n}."
        )
    for i, row in enumerate(time_matrix):
        if len(row) != n:
            raise RuntimeError(
                f"time_matrix is not square: row {i} has {len(row)} columns, expected {n}."
            )

    manager = pywrapcp.RoutingIndexManager(n, 1, depot)
    routing = pywrapcp.RoutingModel(manager)

    def time_callback(from_idx, to_idx):
        return time_matrix[manager.IndexToNode(from_idx)][manager.IndexToNode(to_idx)]

    callback_idx = routing.RegisterTransitCallback(time_callback)
    routing.SetArcCostEvaluatorOfAllVehicles(callback_idx)

    params = pywrapcp.DefaultRoutingSearchParameters()
    params.first_solution_strategy = routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
    # Local search improves the initial greedy solution
    params.local_search_metaheuristic = routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
    params.time_limit.seconds = 30

    solution = routing.SolveWithParameters(params)
    if not solution:
        raise RuntimeError(
            "OR-Tools could not find a feasible solution. "
            "This may be caused by unreachable locations — check that all addresses "
            "are valid and drivable from one another."
        )

    route = []
    index = routing.Start(0)
    while not routing.IsEnd(index):
        route.append(manager.IndexToNode(index))
        index = solution.Value(routing.NextVar(index))
    route.append(manager.IndexToNode(index))  # back to depot

    total_seconds = solution.ObjectiveValue()

    # Warn if the optimal route uses any unreachable-penalty edges
    for i in range(len(route) - 1):
        if time_matrix[route[i]][route[i + 1]] >= _UNREACHABLE:
            print(
                f"  WARNING: Route leg {i}→{i+1} uses an unreachable pair "
                f"(locations {route[i]} → {route[i+1]}). "
                "Travel time for this leg will be inaccurate."
            )

    return route, total_seconds
