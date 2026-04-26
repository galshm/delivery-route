"""
Solves the Travelling Salesperson Problem using Google OR-Tools.

The cost metric is travel time (seconds) so the solver finds the route
that minimises total driving time, not total distance.
"""

from ortools.constraint_solver import pywrapcp, routing_enums_pb2


def solve_tsp(time_matrix: list[list[int]], depot: int = 0) -> tuple[list[int], int]:
    """Find the shortest-time route visiting every location exactly once.

    Args:
        time_matrix: N×N matrix of driving durations in seconds.
        depot:       Index of the start/end location (warehouse / origin).

    Returns:
        (route, total_seconds) where route is an ordered list of location
        indices beginning and ending at the depot.

    Raises:
        RuntimeError: if OR-Tools cannot find a feasible solution.
    """
    n = len(time_matrix)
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
        raise RuntimeError("OR-Tools could not find a feasible solution.")

    route = []
    index = routing.Start(0)
    while not routing.IsEnd(index):
        route.append(manager.IndexToNode(index))
        index = solution.Value(routing.NextVar(index))
    route.append(manager.IndexToNode(index))  # back to depot

    total_seconds = solution.ObjectiveValue()
    return route, total_seconds
