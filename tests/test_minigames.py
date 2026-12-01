import random
from collections import deque

from centigrade.minigames import REGISTRY


def test_replacement_registry_and_shared_instructions():
    assert set(REGISTRY) == {
        "schematic_matching", "route_finding", "procedure_sequencing"
    }
    for game in REGISTRY.values():
        views = game.views(game.new_round(random.Random(7)))
        assert views["a"]["objective"] == views["b"]["objective"]
        assert views["a"]["submission"] == views["b"]["submission"]


def test_schematic_has_one_match_and_private_clues():
    game = REGISTRY["schematic_matching"]
    for seed in range(20):
        round = game.new_round(random.Random(seed))
        views = game.views(round)
        assert "alternatives" not in views["a"]
        assert "target" not in views["b"]
        matches = [item for item in round["alternatives"]
                   if item["description"] == round["target"]]
        assert len(matches) == 1
        assert matches[0]["code"] == round["answer"]
        assert game.submit(round, "b", {"code": round["answer"].lower()}) is True
        assert game.submit(round, "b", {"code": "wrong"}) is False


def route_to_finish(round):
    start, finish = tuple(round["start"]), tuple(round["finish"])
    blocked = {tuple(cell) for cell in round["obstacles"]}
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
    for seed in range(30):
        round = game.new_round(random.Random(seed))
        views = game.views(round)
        assert "S" in "".join(views["a"]["grid"])
        assert "F" in "".join(views["a"]["grid"])
        assert "#" not in "".join(views["a"]["grid"])
        assert "S" not in "".join(views["b"]["grid"])
        assert "F" not in "".join(views["b"]["grid"])
        path = route_to_finish(round)
        assert path is not None
        assert game.submit(round, "a", {"moves": path}) is True
        assert game.submit(round, "a", {"moves": "X"}) is False
        assert game.submit(round, "a", {"moves": "U"}) is False


def test_procedure_rules_identify_one_correct_sequence():
    game = REGISTRY["procedure_sequencing"]
    for seed in range(20):
        round = game.new_round(random.Random(seed))
        views = game.views(round)
        assert views["a"]["rules"] != views["b"]["rules"]
        assert sorted(views["a"]["operations"]) == sorted(views["b"]["operations"])
        answer = ", ".join(round["order"])
        assert game.submit(round, "b", {"sequence": answer}) is True
        assert game.submit(round, "b", {"sequence": ", ".join(reversed(round["order"]))}) is False
