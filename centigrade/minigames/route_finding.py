from collections import deque


class RouteFinding:
    name = "route_finding"
    size = 5
    directions = {"U": (-1, 0), "D": (1, 0), "L": (0, -1), "R": (0, 1)}

    def _solvable(self, obstacles):
        start, finish = (0, 0), (self.size - 1, self.size - 1)
        seen, queue = {start}, deque([start])
        while queue:
            row, col = queue.popleft()
            if (row, col) == finish:
                return True
            for dr, dc in self.directions.values():
                nxt = (row + dr, col + dc)
                if (0 <= nxt[0] < self.size and 0 <= nxt[1] < self.size
                        and nxt not in obstacles and nxt not in seen):
                    seen.add(nxt)
                    queue.append(nxt)
        return False

    def new_round(self, rng):
        cells = [(r, c) for r in range(self.size) for c in range(self.size)
                 if (r, c) not in ((0, 0), (self.size - 1, self.size - 1))]
        for _ in range(100):
            obstacles = set(rng.sample(cells, 7))
            if self._solvable(obstacles):
                break
        else:
            obstacles = {(1, 1), (1, 2), (2, 1), (2, 2), (3, 1)}
        return {"size": self.size, "start": [0, 0],
                "finish": [self.size - 1, self.size - 1],
                "obstacles": [list(cell) for cell in sorted(obstacles)]}

    def views(self, round):
        size = round["size"]
        common = {
            "objective": "Find a route from start to finish without entering an obstacle.",
            "submission": "Submit moves using U, D, L, R (for example, DDRR). Rows and columns start at 1.",
        }
        start, finish = tuple(round["start"]), tuple(round["finish"])
        obstacles = {tuple(cell) for cell in round["obstacles"]}
        a_grid = ["".join("S" if (r, c) == start else "F" if (r, c) == finish else "."
                          for c in range(size)) for r in range(size)]
        b_grid = ["".join("#" if (r, c) in obstacles else "."
                          for c in range(size)) for r in range(size)]
        return {
            "a": {**common, "grid": a_grid, "legend": "S = start, F = finish, . = other cells"},
            "b": {**common, "grid": b_grid, "legend": "# = obstacle, . = other cells"},
        }

    def submit(self, round, slot, payload):
        moves = payload.get("moves")
        if not isinstance(moves, str):
            return False
        moves = "".join(moves.upper().split())
        if not moves or len(moves) > 100 or any(move not in self.directions for move in moves):
            return False
        row, col = round["start"]
        obstacles = {tuple(cell) for cell in round["obstacles"]}
        for move in moves:
            dr, dc = self.directions[move]
            row += dr
            col += dc
            if not (0 <= row < round["size"] and 0 <= col < round["size"]):
                return False
            if (row, col) in obstacles:
                return False
        return [row, col] == round["finish"]


RouteFinding = RouteFinding()
