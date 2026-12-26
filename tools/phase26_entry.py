"""Fixed launch parameters for the Phase 26 model engines."""
import json
from pathlib import Path
import sys


def solve_flow():
    sys.path.insert(0, "/packages/ortools-flow")
    import ortools
    from ortools.graph.python import min_cost_flow

    data = json.loads(Path("/models/reserve-flow.json").read_bytes())
    outcomes = {}
    for case, capacities in data["profiles"].items():
        solver = min_cost_flow.SimpleMinCostFlow()
        for (start, end, cost), cap in zip(data["edges"], capacities, strict=True):
            solver.add_arc_with_capacity_and_unit_cost(start, end, cap, cost)
        for node, supply in enumerate(data["supply"]):
            solver.set_node_supply(node, supply)
        result = solver.solve()
        if result == solver.OPTIMAL:
            outcomes[case] = {"status": "optimal", "cost": solver.optimal_cost(),
                              "flow": [solver.flow(arc) for arc in range(solver.num_arcs())]}
        elif result == solver.INFEASIBLE:
            outcomes[case] = {"status": "infeasible"}
        else:
            raise ValueError(f"unclassified_flow_status:{result.name}")
    print(json.dumps({"version": ortools.__version__, "outcomes": outcomes}, sort_keys=True))


if __name__ == "__main__":
    if sys.argv[1:] == ["flow"]:
        solve_flow()
    else:
        sys.exit(72)
