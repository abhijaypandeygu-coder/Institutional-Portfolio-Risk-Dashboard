"""M20.02 Calculation Dependency Graph (DAG) & Topological Execution Engine."""
from collections import defaultdict, deque
from typing import Dict, List, Set, Tuple


class CyclicDependencyError(ValueError):
    """Raised when a calculation dependency graph contains a cycle."""


def topological_sort_dag(
    nodes: List[str],
    edges: List[Tuple[str, str]],
) -> List[List[str]]:
    """
    Validate DAG (rejects cycles) and return topological execution levels
    (nodes within the same level have no dependencies on each other and may run in parallel).
    Each edge is (upstream_id, downstream_id).
    """
    node_set: Set[str] = set(nodes)
    in_degree: Dict[str, int] = {n: 0 for n in node_set}
    adj: Dict[str, List[str]] = defaultdict(list)

    for up, down in edges:
        if up not in node_set or down not in node_set:
            raise ValueError(f"Edge ({up} -> {down}) references unknown node.")
        if up == down:
            raise CyclicDependencyError(f"Self-loop detected on node {up}.")
        adj[up].append(down)
        in_degree[down] += 1

    queue = deque(sorted(n for n, deg in in_degree.items() if deg == 0))
    levels: List[List[str]] = []
    visited = 0

    while queue:
        level_size = len(queue)
        current_level: List[str] = []
        for _ in range(level_size):
            curr = queue.popleft()
            current_level.append(curr)
            visited += 1
            for nxt in adj[curr]:
                in_degree[nxt] -= 1
                if in_degree[nxt] == 0:
                    queue.append(nxt)
        levels.append(current_level)

    if visited != len(node_set):
        raise CyclicDependencyError("Cyclic dependency detected in calculation graph.")

    return levels


def find_downstream_impacted(
    changed_nodes: List[str],
    edges: List[Tuple[str, str]],
) -> Set[str]:
    """Traverse DAG downstream from changed nodes to find all impacted calculations."""
    adj: Dict[str, List[str]] = defaultdict(list)
    for up, down in edges:
        adj[up].append(down)

    impacted: Set[str] = set()
    queue = deque(changed_nodes)
    while queue:
        curr = queue.popleft()
        if curr in impacted:
            continue
        impacted.add(curr)
        for nxt in adj[curr]:
            if nxt not in impacted:
                queue.append(nxt)
    return impacted
