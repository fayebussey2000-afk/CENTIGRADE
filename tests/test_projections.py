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
    assert player["result"] is None
    game.open_seat_vote(HOST)
    game.nominate("p1", "p2")
    game.begin_seat_vote(HOST)
    game.close_seat_vote(HOST)
    assert "team" not in public_view(game)["seats"][0]
    assert host_view(game)["players"][1]["team"] == "blue"


def test_player_sees_own_ballot_and_final_vote():
    game = make_started_game([
        (Role.POLITICIAN, Team.RED),
        (Role.ARISTOCRAT, Team.BLUE),
    ])
    game.open_seat_vote(HOST)
    game.nominate("p1", "p2")
    game.begin_seat_vote(HOST)
    game.cast_vote("p2", "p1")
    assert player_view(game, "p2")["ballot"]["my_vote"] == "p1"
    assert player_view(game, "p1")["ballot"]["my_vote"] is None
    game.close_seat_vote(HOST)
    game.end_open_floor(HOST)
    game.open_final_vote(HOST)
    game.cast_final_vote("p2", Team.BLUE)
    assert player_view(game, "p2")["my_final_vote"] == "blue"
    assert player_view(game, "p1")["my_final_vote"] is None
    game.close_final_vote(HOST)
    assert player_view(game, "p2")["result"]["winner"] in ("red", "blue")
    assert public_view(game)["result"]["winner"] in ("red", "blue")


def test_public_display_names_players_in_most_recent_attempt():
    game = make_started_game([
        (Role.ENGINEER, Team.RED),
        (Role.ENGINEER, Team.BLUE),
        (Role.ENGINEER, Team.RED),
        (Role.ENGINEER, Team.BLUE),
    ])
    first = game.start_attempt("p1", "p2", "ready")
    game.decline_attempt("p2", first)
    game.start_attempt("p3", "p4", "ready")

    assert public_view(game)["latest_attempt"]["names"] == ["P3", "P4"]
