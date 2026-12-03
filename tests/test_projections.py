from centigrade.engine.types import Role, Team
from centigrade.web.projections import host_view, player_view, public_view
from centigrade.web.app import create_app
from centigrade.engine.game import Game
from tests.helpers import HOST, make_started_game


def test_lobby_qr_encodes_only_this_server_player_page():
    game = Game()
    app, _ = create_app(game)
    client = app.test_client()
    assert public_view(game)["joined_players"] == 0
    game.add_player(HOST, "Ada")
    assert public_view(game)["joined_players"] == 1
    response = client.get("/join-qr.svg?url=http%3A%2F%2Flocalhost%2F")
    assert response.status_code == 200
    assert response.mimetype == "image/svg+xml"
    assert b"<svg" in response.data
    assert client.get("/join-qr.svg?url=https%3A%2F%2Fexample.com%2F").status_code == 400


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
    game.nominate("p1", [])
    game.lock_platforms(HOST)
    game.lock_seat_vote(HOST)
    game.close_seat_vote(HOST)
    assert "team" not in public_view(game)["seats"][0]
    assert host_view(game)["players"][1]["team"] == "blue"


def test_player_sees_own_ballot_and_final_vote():
    game = make_started_game([
        (Role.POLITICIAN, Team.RED),
        (Role.ARISTOCRAT, Team.BLUE),
    ])
    game.open_seat_vote(HOST)
    game.nominate("p1", [])
    game.lock_platforms(HOST)
    game.cast_vote("p2", "p1")
    assert player_view(game, "p2")["ballot"]["my_vote"] == "p1"
    assert player_view(game, "p1")["ballot"]["my_vote"] is None
    game.lock_seat_vote(HOST)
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
    assert "movement" not in public_view(game)["latest_attempt"]


def test_public_attempt_outcome_reports_success_or_failure_without_direction():
    game = make_started_game([(Role.ENGINEER, Team.RED), (Role.ENGINEER, Team.BLUE)])
    for success in (True, False):
        attempt = game.start_attempt("p1", "p2", "ready")
        game.accept_attempt("p2", attempt)
        game.lock_funding("p1", attempt)
        game.begin_attempt("p1", attempt)
        game.begin_attempt("p2", attempt)
        game.finish_attempt(attempt, success)
        public = public_view(game)["latest_attempt"]
        assert public["names"] == ["P1", "P2"]
        assert public["outcome"] == ("success" if success else "failure")
        assert "movement" not in public
        assert "goal" not in public
