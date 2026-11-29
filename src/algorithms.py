"""CooccurrenceGraph: adjacency dict + heapq top-k + BFS related items."""

import heapq
from collections import deque


class CooccurrenceGraph:
    """
    Weighted undirected adjacency dict.
    edge weight = number of baskets that contain both items.

    Build complexity: O(Σ b²) where b = distinct items in each basket.
    """

    def __init__(self) -> None:
        self._adj: dict[str, dict[str, int]] = {}

    # ── build ────────────────────────────────────────────────────────────────

    def build(self, baskets: dict[str, list[str]]) -> None:
        """Populate from {basket_key: [item, ...]}. Clears any previous state."""
        self._adj.clear()
        for items in baskets.values():
            unique = list(set(items))
            for i in range(len(unique)):
                for j in range(i + 1, len(unique)):
                    a, b = unique[i], unique[j]
                    self._adj.setdefault(a, {})[b] = self._adj.get(a, {}).get(b, 0) + 1
                    self._adj.setdefault(b, {})[a] = self._adj.get(b, {}).get(a, 0) + 1

    # ── inspection ───────────────────────────────────────────────────────────

    def nodes(self) -> list[str]:
        return list(self._adj.keys())

    def neighbours(self, item: str) -> dict[str, int]:
        return self._adj.get(item, {})

    def edge_count(self) -> int:
        """Undirected edge count: Σ degrees / 2."""
        return sum(len(v) for v in self._adj.values()) // 2

    # ── algorithms ───────────────────────────────────────────────────────────

    def top_k_neighbours(self, item: str, k: int = 10) -> list[tuple[str, int]]:
        """
        Top-k co-occurring items for a given item.
        O(d log k) where d = degree of the node.
        """
        nbrs = self._adj.get(item, {})
        return heapq.nlargest(k, nbrs.items(), key=lambda x: x[1])

    def top_k_pairs(self, k: int = 10) -> list[tuple[str, str, int]]:
        """
        Global top-k edges by weight.
        O(E log k).
        """
        seen: set[tuple[str, str]] = set()
        candidates: list[tuple[str, str, int]] = []
        for a, nbrs in self._adj.items():
            for b, w in nbrs.items():
                edge = (min(a, b), max(a, b))
                if edge not in seen:
                    seen.add(edge)
                    candidates.append((edge[0], edge[1], w))
        return heapq.nlargest(k, candidates, key=lambda x: x[2])

    def related_items(self, item: str, depth: int = 2) -> list[str]:
        """
        BFS from item up to given depth.
        Returns visited nodes (excluding the seed) in BFS order.
        O(V + E).
        """
        if item not in self._adj:
            return []
        visited: set[str] = {item}
        queue: deque[tuple[str, int]] = deque([(item, 0)])
        result: list[str] = []
        while queue:
            current, d = queue.popleft()
            if d >= depth:
                continue
            for nbr in self._adj.get(current, {}):
                if nbr not in visited:
                    visited.add(nbr)
                    result.append(nbr)
                    queue.append((nbr, d + 1))
        return result
