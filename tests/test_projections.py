from centigrade.engine.types import Role, Team
from centigrade.web.projections import host_view, player_view, public_view
from tests.helpers import HOST, make_started_game


def test_player_view_keeps_other_teams_and_final_result_private():
    game = make_started_game([
        (Role.POLITICIAN, Team.RED),
        (Role.ARISTOCRAT, Team.BLUE),
    ])
    player = player_view(game, "p1")
    assert player["me"]["team"] == "red"
    assert all("team" not in entry for entry in player["roster"])
    assert "result" not in player
    game.open_seat_vote(HOST)
    game.close_seat_vote(HOST)
    assert "team" not in public_view(game)["seats"][0]
    assert host_view(game)["players"][1]["team"] == "blue"


def test_player_sees_own_ballot_and_final_vote():
    game = make_started_game([
        (Role.POLITICIAN, Team.RED),
        (Role.ARISTOCRAT, Team.BLUE),
    ])
    game.open_seat_vote(HOST)
    game.cast_vote("p2", "p1")
    assert player_view(game, "p2")["ballot"]["my_vote"] == "p1"
    assert player_view(game, "p1")["ballot"]["my_vote"] is None
    game.close_seat_vote(HOST)
    game.end_open_floor(HOST)
    game.cast_final_vote("p2", Team.BLUE)
    assert player_view(game, "p2")["my_final_vote"] == "blue"
    assert player_view(game, "p1")["my_final_vote"] is None
    game.close_final_vote(HOST)
    assert "result" not in player_view(game, "p2")
    assert "result" not in public_view(game)
