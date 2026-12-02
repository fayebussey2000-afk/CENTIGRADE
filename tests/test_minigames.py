import json
import random
from collections import deque
from itertools import permutations

from centigrade.minigames import REGISTRY
from centigrade.minigames.__main__ import main as run_minigame_stub


def test_replacement_registry_and_shared_instructions():
    assert set(REGISTRY) == {
        "schematic_matching", "route_finding", "procedure_sequencing"
    }
    for game in REGISTRY.values():
        views = game.views(game.new_round(random.Random(7)))
        assert views["a"]["objective"] == views["b"]["objective"]
        assert views["a"]["submission"] == views["b"]["submission"]


def test_higher_tiers_increase_puzzle_size():
    for tier in (1, 2, 3):
        rng = random.Random(9)
        assert len(REGISTRY["schematic_matching"].new_round(rng, tier)["alternatives"]) == tier + 3
        assert REGISTRY["route_finding"].new_round(random.Random(9), tier)["size"] == 2 * tier + 5
        assert len(REGISTRY["procedure_sequencing"].new_round(random.Random(9), tier)["operations"]) == tier + 4


def test_schematic_has_one_match_and_private_clues():
    game = REGISTRY["schematic_matching"]
    for seed in range(20):
        round = game.new_round(random.Random(seed))
        views = game.views(round)
        assert "alternatives" not in views["a"]
        assert "target" not in views["b"]
        assert views["a"]["target_visual"] == round["target_visual"]
        assert "target_visual" not in views["b"]
        matches = [item for item in round["alternatives"]
                   if item["description"] == round["target"]]
        assert len(matches) == 1
        assert matches[0]["code"] == round["answer"]
        assert game.submit(round, "b", {"code": round["answer"].lower()}) is True
        assert game.submit(round, "b", {"code": "wrong"}) is False


def route_to_finish(round):
    start, finish = tuple(round["start"]), tuple(round["finish"])
    blocked = {
        tuple(cell)
        for field in ("walls_a", "walls_b")
        for cell in round[field]
    }
    moves = {"U": (-1, 0), "D": (1, 0), "L": (0, -1), "R": (0, 1)}
    queue = deque([(start, "")])
    seen = {start}
    while queue:
        (row, col), path = queue.popleft()
        if (row, col) == finish:
            return path
        for letter, (dr, dc) in moves.items():
            nxt = (row + dr, col + dc)
            if (0 <= nxt[0] < round["size"] and 0 <= nxt[1] < round["size"]
                    and nxt not in blocked and nxt not in seen):
                seen.add(nxt)
                queue.append((nxt, path + letter))
    return None


def test_route_is_solvable_and_rejects_invalid_moves():
    game = REGISTRY["route_finding"]
    for tier in (1, 2, 3):
        for seed in range(20):
            round = game.new_round(random.Random(seed), tier)
            views = game.views(round)
            start, finish = tuple(round["start"]), tuple(round["finish"])
            walls_a = {tuple(cell) for cell in round["walls_a"]}
            walls_b = {tuple(cell) for cell in round["walls_b"]}
            a_grid, b_grid = views["a"]["grid"], views["b"]["grid"]
            size = round["size"]
            board_corners = {
                (0, 0), (0, size - 1), (size - 1, 0), (size - 1, size - 1),
            }

            assert size == 2 * tier + 5
            assert start not in board_corners and finish not in board_corners
            assert abs(start[0] - finish[0]) + abs(start[1] - finish[1]) >= size
            assert len(walls_a) == len(walls_b) > 0
            assert walls_a.isdisjoint(walls_b)
            assert all(len(row) == size for row in a_grid + b_grid)
            assert sum(row.count("#") for row in a_grid) == len(walls_a)
            assert sum(row.count("#") for row in b_grid) == len(walls_b)
            assert a_grid[start[0]][start[1]] == "S"
            assert "F" not in "".join(a_grid)
            assert b_grid[finish[0]][finish[1]] == "F"
            assert "S" not in "".join(b_grid)
            assert all(a_grid[r][c] == "#" and b_grid[r][c] == "?"
                       for r, c in walls_a)
            assert all(b_grid[r][c] == "#" and a_grid[r][c] == "?"
                       for r, c in walls_b)

            path = route_to_finish(round)
            assert path is not None and len(path) >= size
            assert game.submit(round, "a", {"moves": path}) is True
            assert game.submit(round, "a", {"moves": "X"}) is False
            assert game.submit(round, "a", {"moves": "U"}) is False


def procedure_clue_holds(order, clue):
    positions = {operation: index for index, operation in enumerate(order)}
    kind, *items = clue
    if kind == "before":
        return positions[items[0]] < positions[items[1]]
    if kind == "immediately_before":
        return positions[items[1]] == positions[items[0]] + 1
    if kind == "two_before":
        return positions[items[1]] == positions[items[0]] + 2
    if kind == "not_adjacent":
        return abs(positions[items[0]] - positions[items[1]]) > 1
    if kind == "between":
        return min(positions[items[1]], positions[items[2]]) < positions[items[0]] < max(
            positions[items[1]], positions[items[2]]
        )
    if kind == "first":
        return positions[items[0]] == 0
    if kind == "last":
        return positions[items[0]] == len(order) - 1
    raise AssertionError(f"Unknown clue type: {kind}")


def test_procedure_rules_are_diverse_and_identify_one_correct_sequence():
    game = REGISTRY["procedure_sequencing"]
    for tier in (1, 2, 3):
        for seed in range(20):
            round = game.new_round(random.Random(seed), tier)
            views = game.views(round)
            assert views["a"]["rules"] != views["b"]["rules"]
            assert sorted(views["a"]["operations"]) == sorted(views["b"]["operations"])
            assert views["a"]["rules"] and views["b"]["rules"]
            assert len({clue[0] for clue in round["constraints"]}) >= 3

            valid_orders = [
                order for order in permutations(round["operations"])
                if all(procedure_clue_holds(order, clue) for clue in round["constraints"])
            ]
            assert valid_orders == [tuple(round["order"])]
            answer = ", ".join(round["order"])
            assert game.submit(round, "b", {"sequence": answer}) is True
            assert game.submit(round, "b", {"sequence": ", ".join(reversed(round["order"]))}) is False


def test_cli_stub_displays_views_and_checks_submission(monkeypatch, capsys):
    game = REGISTRY["schematic_matching"]
    round_data = game.new_round(random.Random(7), tier=2)
    responses = iter(("b", json.dumps({"code": round_data["answer"]})))
    monkeypatch.setattr("builtins.input", lambda _prompt: next(responses))

    run_minigame_stub(["--game", game.name, "--tier", "2", "--seed", "7"])

    output = capsys.readouterr().out
    assert "Slot A private view:" in output
    assert "Slot B private view:" in output
    assert "Outcome: success" in output
