from collections import deque


class RouteFinding:
    name = "route_finding"
    directions = {"U": (-1, 0), "D": (1, 0), "L": (0, -1), "R": (0, 1)}

    def _shortest_distance(self, start, finish, walls, size):
        seen, queue = {start}, deque([(start, 0)])
        while queue:
            (row, col), distance = queue.popleft()
            if (row, col) == finish:
                return distance
            for dr, dc in self.directions.values():
                nxt = (row + dr, col + dc)
                if (0 <= nxt[0] < size and 0 <= nxt[1] < size
                        and nxt not in walls and nxt not in seen):
                    seen.add(nxt)
                    queue.append((nxt, distance + 1))
        return None

    def new_round(self, rng, tier=1):
        tier = max(1, min(tier, 3))
        size = 5 + 2 * tier
        corners = {(0, 0), (0, size - 1), (size - 1, 0), (size - 1, size - 1)}
        cells = [(row, col) for row in range(size) for col in range(size)
                 if (row, col) not in corners]
        endpoint_pairs = [
            (start, finish)
            for start in cells
            for finish in cells
            if start != finish
            and abs(start[0] - finish[0]) + abs(start[1] - finish[1]) >= size
        ]
        start, finish = rng.choice(endpoint_pairs)
        available_walls = [cell for cell in cells if cell not in (start, finish)]
        wall_count = 2 * size
        for _ in range(200):
            walls = rng.sample(available_walls, wall_count)
            if self._shortest_distance(start, finish, set(walls), size) is not None:
                break
        else:
            raise RuntimeError("Could not generate a solvable route puzzle.")
        split = wall_count // 2
        return {
            "size": size,
            "start": list(start),
            "finish": list(finish),
            "walls_a": [list(cell) for cell in sorted(walls[:split])],
            "walls_b": [list(cell) for cell in sorted(walls[split:])],
        }

    def views(self, round):
        size = round["size"]
        common = {
            "objective": "Share your partial maps and find a route that avoids both players' walls.",
            "submission": "Combine both wall maps, tap the arrows to trace a route, then lock it in. Undo removes the last move; Clear removes the route.",
        }
        start, finish = tuple(round["start"]), tuple(round["finish"])

        def partial_grid(endpoint, marker, walls):
            own_walls = {tuple(cell) for cell in walls}
            return [
                "".join(
                    marker if (row, col) == endpoint
                    else "#" if (row, col) in own_walls
                    else "?"
                    for col in range(size)
                )
                for row in range(size)
            ]

        return {
            "a": {
                **common,
                "grid": partial_grid(start, "S", round["walls_a"]),
                "legend": "S = start, # = your wall, ? = unknown cell; ask your partner about their walls and the finish.",
            },
            "b": {
                **common,
                "grid": partial_grid(finish, "F", round["walls_b"]),
                "legend": "F = finish, # = your wall, ? = unknown cell; ask your partner about their walls and the start.",
            },
        }

    def submit(self, round, slot, payload):
        moves = payload.get("moves")
        if not isinstance(moves, str):
            return False
        moves = "".join(moves.upper().split())
        if not moves or len(moves) > 100 or any(move not in self.directions for move in moves):
            return False
        row, col = round["start"]
        walls = {tuple(cell) for cell in round["walls_a"] + round["walls_b"]}
        for move in moves:
            dr, dc = self.directions[move]
            row += dr
            col += dc
            if not (0 <= row < round["size"] and 0 <= col < round["size"]):
                return False
            if (row, col) in walls:
                return False
        return [row, col] == round["finish"]


RouteFinding = RouteFinding()
