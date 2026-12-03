import random

from centigrade.engine.cards import CATALOG, draw_code
from centigrade.engine.committee import tally
from centigrade.engine.finale import final_tally
from centigrade.engine.game import Game
from centigrade.engine.types import Goal, Role, RuleError, Team
from centigrade.web.projections import host_view, player_view, public_view
from tests.helpers import HOST, make_started_game
from tests.helpers import FakeClock
import pytest


def test_catalog_has_all_supplied_cards_and_tier_one_for_each_role():
    assert len(CATALOG) == 26
    for role in Role:
        assert any(spec.role == role and spec.tier == 1 for spec in CATALOG.values())
        assert draw_code(role, False, random.Random(1), tier=1) in CATALOG


def test_team_size_controls_card_tier_without_crossing_role_pools():
    class FixedRandom:
        def __init__(self, roll): self.roll = roll
        def random(self): return self.roll
        def choice(self, options): return options[0]

    for role in Role:
        assert CATALOG[draw_code(role, False, FixedRandom(.2), polarization=.25)].tier == 1
        assert CATALOG[draw_code(role, False, FixedRandom(.3), polarization=.25)].tier == 2
        assert CATALOG[draw_code(role, True, FixedRandom(.2), polarization=.25)].tier == 3
        assert CATALOG[draw_code(role, True, FixedRandom(.3), polarization=.25)].tier == 2
        assert CATALOG[draw_code(role, False, FixedRandom(.2), polarization=.5)].tier == 1
        assert CATALOG[draw_code(role, False, FixedRandom(.8), polarization=.5)].tier == 2

    game = make_started_game([(Role.POLITICIAN, Team.RED)]
                             + [(Role.POLITICIAN, Team.BLUE)] * 3)
    assert CATALOG[next(card.code for card in game.state.cards.values() if card.owner == "p1")].tier == 3
    assert all(CATALOG[card.code].tier == 1 for card in game.state.cards.values() if card.owner != "p1")

    balanced = Game(rng=random.Random(0))
    for index in range(20):
        balanced.add_player(HOST, f"P{index + 1}")
    balanced.lock_roster(HOST)
    balanced.begin_game(HOST)
    for index in range(20):
        balanced.choose(f"p{index + 1}", Role.ENGINEER,
                        Team.RED if index < 10 else Team.BLUE)
    balanced.close_selection(HOST)
    for team in (Team.RED, Team.BLUE):
        assert {CATALOG[card.code].tier for card in balanced.state.cards.values()
                if balanced.state.players[card.owner].team == team} == {1, 2}


def test_initial_deal_is_role_compatible_and_private():
    game = Game(rng=random.Random(4))
    for name in ("Ann", "Ben", "Cam"):
        game.add_player("host1", name)
    game.lock_roster("host1")
    game.begin_game("host1")
    game.choose("p1", Role.ARISTOCRAT, Team.RED)
    game.choose("p2", Role.POLITICIAN, Team.BLUE)
    game.choose("p3", Role.ENGINEER, Team.BLUE)
    game.close_selection("host1")
    assert len(game.state.cards) == 3
    for card in game.state.cards.values():
        assert CATALOG[card.code].role == game.state.players[card.owner].role
    own_cards = player_view(game, "p1")["cards"]
    assert len(own_cards) == 1
    assert game.state.cards[own_cards[0]["id"]].owner == "p1"
    assert len(host_view(game)["cards"]) == 3
    assert "cards" not in public_view(game)


def give_card(game, owner, code):
    event_id = game._append("cards_dealt", "system", {
        "draws": [{"owner": owner, "code": code}]
    })
    return f"c{event_id}-0"


def test_second_election_deals_another_card_and_briefings_are_awarded():
    game = make_started_game([
        (Role.POLITICIAN, Team.RED),
        (Role.POLITICIAN, Team.BLUE),
        (Role.ARISTOCRAT, Team.RED),
    ])
    for candidate in ("p1", "p2"):
        game.open_seat_vote(HOST)
        game.nominate(candidate, [{"kind": "briefing", "recipient": "p3"}])
        game.lock_platforms(HOST)
        game.lock_seat_vote(HOST)
        game.close_seat_vote(HOST)
    assert len(game.state.cards) == 8
    assert len(player_view(game, "p3")["cards"]) == 4


def test_host_can_run_three_elections_then_final_mandate_without_phase_buttons():
    game = make_started_game([
        (Role.POLITICIAN, Team.RED),
        (Role.POLITICIAN, Team.BLUE),
        (Role.POLITICIAN, Team.RED),
        (Role.ARISTOCRAT, Team.BLUE),
    ])
    for seat, candidate in enumerate(("p1", "p2", "p3"), start=1):
        game.open_seat_vote(HOST)
        game.nominate(candidate, [])
        assert game.state.seat_votes[-1].stage == "CAMPAIGN"
        with pytest.raises(RuleError, match="No ballot"):
            game.cast_vote("p4", candidate)
        game.lock_platforms(HOST)
        game.cast_vote("p4", candidate)
        assert game.state.seat_votes[-1].stage == "BALLOT"
        game.lock_seat_vote(HOST)
        assert game.state.seat_votes[-1].stage == "LOCKED"
        with pytest.raises(RuleError, match="No ballot"):
            game.cast_vote("p4", candidate)
        game.close_seat_vote(HOST)
        assert len(game.state.seats) == seat
        if seat < 3:
            assert game.state.phase.value == "open_floor"
            assert game.state.working_phase == seat + 1
    assert game.state.phase.value == "final_preparing"
    game.open_final_vote(HOST)
    for member in game.state.seats:
        game.cast_committee_vote(member, Team.RED)
    game.close_final_vote(HOST)
    assert game.state.phase.value == "finished"


def test_platform_budget_is_public_and_voting_authority_is_delivered():
    game = make_started_game([
        (Role.POLITICIAN, Team.RED), (Role.ENGINEER, Team.BLUE),
        (Role.ENGINEER, Team.RED),
    ])
    game.open_seat_vote(HOST)
    with pytest.raises(RuleError, match="three pledge points"):
        game.nominate("p1", [{"kind":"authority","recipient":"p2"},
                             {"kind":"commission","recipient":"p3"}])
    with pytest.raises(RuleError, match="future election"):
        game.nominate("p1", [{"kind":"protection","recipient":"p2","contest":"seat:0"}])
    game.nominate("p1", [{"kind":"briefing","recipient":"p2"},
                         {"kind":"authority","recipient":"p3"}])
    assert public_view(game)["elections"][0]["platforms"][0]["platform"][1]["recipient_name"] == "P3"
    game.lock_platforms(HOST)
    with pytest.raises(RuleError):
        game.nominate("p1", [])
    game.cast_vote("p3", "p1")
    with pytest.raises(RuleError, match="Lock votes"):
        game.close_seat_vote(HOST)
    game.lock_seat_vote(HOST)
    game.close_seat_vote(HOST)
    assert len(player_view(game, "p2")["cards"]) == 2
    game.end_open_floor(HOST)
    game.open_final_vote(HOST)
    game.cast_final_vote("p3", Team.RED)
    assert final_tally(game.state) == (4, 0)


def test_platform_protection_applies_to_named_future_election():
    game = make_started_game([
        (Role.POLITICIAN, Team.RED), (Role.POLITICIAN, Team.BLUE),
        (Role.ARISTOCRAT, Team.RED),
    ])
    challenge = give_card(game, "p1", "P02")
    game.open_seat_vote(HOST)
    game.nominate("p1", [{"kind":"protection","recipient":"p3","contest":"seat:1"}])
    game.lock_platforms(HOST); game.lock_seat_vote(HOST); game.close_seat_vote(HOST)
    game.open_seat_vote(HOST)
    game.nominate("p2", [])
    game.lock_platforms(HOST)
    game.play_card("p1", challenge, {"target":"p3"})
    game.cast_vote("p3", "p2")
    assert tally(game.state.seat_votes[-1])["p2"] == 6


def test_technical_commission_waits_for_next_success():
    game = make_started_game([
        (Role.POLITICIAN, Team.RED), (Role.ENGINEER, Team.BLUE),
        (Role.ENGINEER, Team.RED),
    ])
    game.open_seat_vote(HOST)
    game.nominate("p1", [{"kind":"commission","recipient":"p2"}])
    game.lock_platforms(HOST); game.lock_seat_vote(HOST); game.close_seat_vote(HOST)
    for success in (False, True):
        attempt = game.start_attempt("p2", "p3", Goal.READY)
        game.accept_attempt("p3", attempt)
        game.lock_funding("p2", attempt)
        game.begin_attempt("p2", attempt); game.begin_attempt("p3", attempt)
        game.finish_attempt(attempt, success)
        assert game.state.technical_commissions.get("p2", 0) == (0 if success else 1)
    assert game.state.attempts[attempt].movement == 5


def test_matching_grant_pays_only_on_success_and_preserves_recipient_influence():
    game = make_started_game([
        (Role.ARISTOCRAT, Team.RED),
        (Role.ENGINEER, Team.BLUE),
        (Role.ENGINEER, Team.RED),
    ])
    card_id = give_card(game, "p1", "A02")
    attempt_id = game.start_attempt("p2", "p3", Goal.READY)
    game.accept_attempt("p3", attempt_id)
    game.play_card("p1", card_id, {"attempt_id": attempt_id, "recipient": "p2", "amount": 2})
    game.lock_funding("p2", attempt_id)
    game.begin_attempt("p2", attempt_id)
    game.begin_attempt("p3", attempt_id)
    game.finish_attempt(attempt_id, True)
    assert game.state.attempts[attempt_id].movement == 6
    assert game.state.players["p2"].influence == 2
    assert game.state.players["p2"].funding_committed == 2


def test_protection_blocks_ballot_challenge():
    game = make_started_game([
        (Role.POLITICIAN, Team.RED),
        (Role.POLITICIAN, Team.BLUE),
        (Role.ARISTOCRAT, Team.RED),
    ])
    officer = give_card(game, "p1", "P06")
    challenge = give_card(game, "p2", "P02")
    game.open_seat_vote(HOST)
    game.nominate("p1", [])
    game.nominate("p2", [])
    game.lock_platforms(HOST)
    game.play_card("p1", officer, {"candidate": "p1"})
    game.play_card("p2", challenge, {"target": "p3"})
    game.cast_vote("p3", "p1")
    assert tally(game.state.seat_votes[-1])["p1"] == 6


def test_election_audit_shows_only_pre_card_totals_to_its_owner():
    game = make_started_game([
        (Role.POLITICIAN, Team.RED),
        (Role.POLITICIAN, Team.BLUE),
        (Role.ARISTOCRAT, Team.RED),
    ])
    audit = give_card(game, "p2", "P03")
    game.open_seat_vote(HOST)
    game.nominate("p1", [])
    game.lock_platforms(HOST)
    game.cast_vote("p3", "p1")
    game.lock_seat_vote(HOST)
    game.close_seat_vote(HOST)
    game.play_card("p2", audit, {})
    assert player_view(game, "p2")["audits"][0]["totals"]["p1"] == 6
    assert player_view(game, "p1")["audits"] == []
    assert "ballots" not in public_view(game)["elections"][0]


def test_rejected_coalition_returns_card():
    game = make_started_game([
        (Role.POLITICIAN, Team.RED),
        (Role.POLITICIAN, Team.BLUE),
        (Role.ARISTOCRAT, Team.RED),
    ])
    card_id = give_card(game, "p1", "P04")
    game.open_seat_vote(HOST)
    game.nominate("p1", [{"kind":"briefing","recipient":"p3"}])
    game.nominate("p2", [{"kind":"briefing","recipient":"p1"}])
    game.lock_platforms(HOST)
    game.play_card("p1", card_id, {"candidate": "p2"})
    request_id = next(iter(game.state.pending_coalitions))
    game.respond_coalition("p2", request_id, False)
    assert game.state.cards[card_id].spent is False
    assert not game.state.pending_coalitions


def test_campaign_donation_gifts_a_platform_beneficiary():
    game = make_started_game([
        (Role.ARISTOCRAT, Team.RED), (Role.POLITICIAN, Team.BLUE),
        (Role.ENGINEER, Team.RED),
    ])
    donation = give_card(game, "p1", "A03")
    game.open_seat_vote(HOST)
    game.nominate("p2", [{"kind":"briefing","recipient":"p3"}])
    game.lock_platforms(HOST)
    game.play_card("p1", donation, {"candidate":"p2", "recipient":"p3"})
    assert game.state.players["p3"].influence == 2
    assert tally(game.state.seat_votes[-1])["p2"] == 2


def test_election_gift_changes_voting_strength_when_host_locks_votes():
    game = make_started_game([
        (Role.ARISTOCRAT, Team.RED), (Role.POLITICIAN, Team.BLUE),
        (Role.ENGINEER, Team.RED),
    ])
    donation = give_card(game, "p1", "A03")
    game.open_seat_vote(HOST)
    game.nominate("p2", [{"kind": "briefing", "recipient": "p3"}])
    game.lock_platforms(HOST)
    game.cast_vote("p3", "p2")
    game.play_card("p1", donation, {"candidate": "p2", "recipient": "p3"})
    assert player_view(game, "p3")["ballot"]["my_weight"] == 3
    game.lock_seat_vote(HOST)
    assert game.state.seat_votes[-1].weights["p3"] == 3
    assert tally(game.state.seat_votes[-1])["p2"] == 5
    another_donation = give_card(game, "p1", "A03")
    with pytest.raises(RuleError, match="open committee ballot"):
        game.play_card("p1", another_donation, {"candidate": "p2", "recipient": "p3"})
    assert not game.state.cards[another_donation].spent


def test_accepted_coalition_delivers_both_platforms():
    game = make_started_game([
        (Role.POLITICIAN, Team.RED), (Role.POLITICIAN, Team.BLUE),
        (Role.ENGINEER, Team.RED), (Role.ENGINEER, Team.BLUE),
    ])
    coalition = give_card(game, "p1", "P04")
    game.open_seat_vote(HOST)
    game.nominate("p1", [{"kind":"briefing","recipient":"p3"}])
    game.nominate("p2", [{"kind":"briefing","recipient":"p4"}])
    game.lock_platforms(HOST)
    game.play_card("p1", coalition, {"candidate":"p2"})
    game.respond_coalition("p2", next(iter(game.state.pending_coalitions)), True)
    game.lock_seat_vote(HOST)
    game.close_seat_vote(HOST)
    assert game.state.seats == ["p1"]
    assert len(player_view(game, "p3")["cards"]) == 2
    assert len(player_view(game, "p4")["cards"]) == 2


def test_invalid_card_play_does_not_spend_it_or_give_influence():
    game = make_started_game([(Role.ARISTOCRAT, Team.RED), (Role.ENGINEER, Team.BLUE)])
    card_id = give_card(game, "p1", "A09")
    before = game.state.players["p1"].influence
    with pytest.raises(RuleError):
        game.play_card("p1", card_id, {"recipient": "p2"})
    assert not game.state.cards[card_id].spent
    assert game.state.players["p1"].influence == before


def test_protected_final_ballot_keeps_its_full_weight():
    game = make_started_game([
        (Role.ARISTOCRAT, Team.RED),
        (Role.POLITICIAN, Team.RED),
        (Role.ENGINEER, Team.BLUE),
    ])
    protection = give_card(game, "p1", "A05")
    substitution = give_card(game, "p2", "P07")
    game.end_open_floor(HOST)
    game.play_card("p1", protection, {"recipient": "p3"})
    game.play_card("p2", substitution, {"target": "p3", "destination": "red"})
    game.open_final_vote(HOST)
    game.cast_final_vote("p3", Team.BLUE)
    assert final_tally(game.state) == (0, 2)


def test_one_extraordinary_election_replaces_a_seat():
    game = make_started_game([
        (Role.POLITICIAN, Team.RED),
        (Role.POLITICIAN, Team.BLUE),
        (Role.POLITICIAN, Team.RED),
        (Role.POLITICIAN, Team.BLUE),
        (Role.ARISTOCRAT, Team.RED),
    ])
    card_id = give_card(game, "p4", "P09")
    for candidate in ("p1", "p2", "p3"):
        game.open_seat_vote(HOST)
        game.nominate(candidate, [])
        game.lock_platforms(HOST)
        game.lock_seat_vote(HOST)
        game.close_seat_vote(HOST)
    assert game.state.phase.value == "final_preparing"
    game.play_card("p4", card_id, {"seat": 0, "challenger": "p4"})
    game.nominate("p4", [])
    game.lock_platforms(HOST)
    for voter in game.state.players:
        game.cast_vote(voter, "p4")
    game.lock_seat_vote(HOST)
    game.close_seat_vote(HOST)
    assert game.state.seats[0] == "p4"
    assert len(game.state.seats) == 3
    game.open_final_vote(HOST)
    assert game.state.phase.value == "final_vote"


def test_insulation_blocks_remote_timer_penalty_but_spends_card():
    clock = FakeClock()
    game = make_started_game([(Role.ENGINEER, Team.RED)] * 3, clock=clock)
    extra_time = give_card(game, "p1", "E01")
    insulation = give_card(game, "p2", "E03")
    interference = give_card(game, "p3", "E05")
    attempt_id = game.start_attempt("p1", "p2", Goal.READY)
    game.accept_attempt("p2", attempt_id)
    game.play_card("p1", extra_time, {"attempt_id": attempt_id})
    game.play_card("p2", insulation, {"attempt_id": attempt_id})
    game.play_card("p3", interference, {"attempt_id": attempt_id})
    game.lock_funding("p1", attempt_id)
    game.begin_attempt("p1", attempt_id)
    game.begin_attempt("p2", attempt_id)
    assert game.state.attempts[attempt_id].time_limit == 75
    assert game.state.cards[interference].spent is True


def test_crossed_wires_reverses_base_success_and_is_revealed():
    game = make_started_game([(Role.ENGINEER, Team.RED)] * 3)
    card_id = give_card(game, "p3", "E08")
    attempt_id = game.start_attempt("p1", "p2", Goal.READY)
    game.accept_attempt("p2", attempt_id)
    game.play_card("p3", card_id, {"attempt_id": attempt_id})
    game.lock_funding("p1", attempt_id)
    game.begin_attempt("p1", attempt_id)
    game.begin_attempt("p2", attempt_id)
    game.finish_attempt(attempt_id, True)
    assert game.state.attempts[attempt_id].movement == -1
    assert public_view(game)["latest_attempt"]["revealed_cards"][0]["player"] == "P3"


def test_overtime_cannot_start_while_another_engineer_attempt_is_open():
    game = make_started_game([(Role.ENGINEER, Team.RED)] * 4)
    card_id = give_card(game, "p3", "E06")
    game.start_attempt("p1", "p2", Goal.READY)
    with pytest.raises(RuleError, match="already in progress"):
        game.play_card("p3", card_id, {"recipient": "p4", "goal": "ready"})
