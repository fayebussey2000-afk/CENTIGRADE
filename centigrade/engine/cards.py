"""Action-card catalog and role-compatible distribution.

Rules for playing cards live beside the contests they modify. This module owns
the private inventory and the immutable metadata shown on player phones.
"""

from dataclasses import dataclass

from .events import register
from .types import CardInstance, InvalidEvent, Phase, Role, Team


@dataclass(frozen=True)
class CardSpec:
    code: str
    name: str
    role: Role
    tier: int
    window: str
    text: str


SPECS = (
    CardSpec("A01", "Silent Partner", Role.ARISTOCRAT, 1, "Before a transfer", "Anonymously transfer up to 3 Influence to another player. See the other Aristocrats who gave that player Influence. The gift cannot be transferred again."),
    CardSpec("A02", "Matching Grant", Role.ARISTOCRAT, 1, "Before an engineering attempt", "Give at least 2 Influence to a participating Engineer as funding. On success add 1 step beyond normal funding; no extra failure penalty."),
    CardSpec("A03", "Campaign Donation", Role.ARISTOCRAT, 1, "During a committee ballot", "Give 2 Influence to a beneficiary named in a candidate's public platform. The candidate gains 2 bonus votes this election."),
    CardSpec("A04", "Underwriter", Role.ARISTOCRAT, 2, "Before an engineering attempt", "Give at least 2 Influence to a participating Engineer as funding. The device does not move on failure; success resolves normally."),
    CardSpec("A05", "Protected Beneficiary", Role.ARISTOCRAT, 2, "Before the final mandate", "Give 1 Influence to another player. Protect their final ballot against reductions and redirections."),
    CardSpec("A06", "Retainer", Role.ARISTOCRAT, 2, "Between contests", "Give 2 Influence to another player. They draw two Tier I cards for their role and keep one."),
    CardSpec("A07", "Moonshot Funding", Role.ARISTOCRAT, 3, "Before an engineering attempt", "Give at least 3 Influence to a participating Engineer. Success adds 3 steps in the declared direction; failure moves 3 steps in the other direction."),
    CardSpec("A08", "Kingmaker", Role.ARISTOCRAT, 3, "During a committee ballot", "Give 3 Influence to a beneficiary named in a candidate's public platform. That candidate gains 6 votes for this election."),
    CardSpec("A09", "Dynastic Settlement", Role.ARISTOCRAT, 3, "Before the final mandate", "Give 4 Influence to another player. They receive 6 additional votes in the final mandate."),
    CardSpec("P01", "Whip's Call", Role.POLITICIAN, 1, "Before a committee election", "Give another player 2 bonus votes for this election; they choose the candidate."),
    CardSpec("P02", "Ballot Challenge", Role.POLITICIAN, 1, "Before a committee election", "Name a player. Reduce their ballot by 2 votes, preserving at least 1 original vote if positive. Protection blocks this."),
    CardSpec("P03", "Election Audit", Role.POLITICIAN, 1, "After a committee election", "Privately see candidate totals before action-card modifiers; no individual ballots are shown."),
    CardSpec("P04", "Coalition Ticket", Role.POLITICIAN, 2, "Before ballots are cast", "A willing candidate withdraws in your favor. If you win, both platforms are delivered; they must benefit different players."),
    CardSpec("P05", "Blackmail Dossier", Role.POLITICIAN, 2, "Before a committee election or final mandate", "Name a player. They discard a card or lose 4 ballot votes, preserving at least 1 original vote if positive."),
    CardSpec("P06", "Returning Officer", Role.POLITICIAN, 2, "Before a committee election", "Protect ballots originally cast for one named candidate against card reductions and redirections."),
    CardSpec("P07", "Ballot Substitution", Role.POLITICIAN, 3, "Before a committee election or final mandate", "Redirect up to 4 votes from one player's ballot, leaving at least 1 with their original choice. Protection blocks this."),
    CardSpec("P08", "Emergency Franchise", Role.POLITICIAN, 3, "Before a committee election or final mandate", "Distribute 6 bonus votes among up to 3 players, at most 3 each. They choose how to vote."),
    CardSpec("P09", "Extraordinary Election", Role.POLITICIAN, 3, "After Seat 3, before final mandate", "Challenge one occupied seat with a willing unelected Politician. The challenger submits a platform. One extraordinary election per game."),
    CardSpec("E01", "Extra Time", Role.ENGINEER, 1, "Before your engineering attempt", "Add 25% of the original duration to your attempt's timer."),
    CardSpec("E02", "Alternate Diagnostic", Role.ENGINEER, 1, "After category selection, before timer", "Replace the selected puzzle category with a random different category."),
    CardSpec("E03", "Insulated Circuit", Role.ENGINEER, 1, "Before your engineering attempt", "Ignore Engineer action cards played by anyone outside the working pair."),
    CardSpec("E04", "Recalibration", Role.ENGINEER, 2, "Before your engineering attempt", "Reduce difficulty by one tier, to a minimum of Tier I."),
    CardSpec("E05", "Remote Interference", Role.ENGINEER, 2, "Before another pair's attempt", "Cut the pair's timer by 25% of the original duration. Insulated Circuit blocks it."),
    CardSpec("E06", "Overtime Authorization", Role.ENGINEER, 3, "While engineering work is open", "Create one additional attempt with another willing Engineer beyond ordinary work allocation."),
    CardSpec("E07", "Overclock", Role.ENGINEER, 3, "Before your engineering attempt", "Success adds 3 steps in the declared direction; failure doubles the ordinary failure result."),
    CardSpec("E08", "Crossed Wires", Role.ENGINEER, 3, "Secretly before any engineering attempt", "Reverse a success and halve funding and bonuses in the reversed direction. Reveal the card when the attempt resolves."),
)

CATALOG = {spec.code: spec for spec in SPECS}


def draw_code(role, minority, rng, *, tier=None, polarization=0.0):
    """Draw for a role, using the adjacent tiers assigned to that team size."""
    if tier is None:
        polarized = rng.random() < max(0.0, min(1.0, polarization))
        tier = (3 if minority else 1) if polarized else 2
    pool = [spec for spec in SPECS if spec.role == role and spec.tier == tier]
    if not pool:
        return None
    return rng.choice([spec.code for spec in pool])


def deal(game):
    """Store each draw in an event so replay never draws again."""
    if game.state.phase not in (Phase.OPEN_FLOOR, Phase.BETWEEN_PHASES):
        raise ValueError("Cards can only be dealt during the open floor")
    red = sum(p.team == Team.RED for p in game.state.players.values())
    blue = sum(p.team == Team.BLUE for p in game.state.players.values())
    minority = Team.RED if red < blue else Team.BLUE if blue < red else None
    gap = abs(red - blue)
    smaller = min(red, blue)
    # A 1:3 split (or wider) guarantees the outer tier for each side.
    polarization = min(1.0, gap / (2 * smaller)) if gap and smaller else 1.0 if gap else 0.5
    draws = []
    for player in game.state.players.values():
        if player.role is None:
            continue
        code = draw_code(player.role, player.team == minority and minority is not None,
                         game.rng, polarization=polarization)
        if code:
            draws.append({"owner": player.id, "code": code})
    game._append("cards_dealt", "system", {"draws": draws})


def cards_dealt(state, event):
    if state.phase not in (Phase.OPEN_FLOOR, Phase.BETWEEN_PHASES, Phase.FINAL_PREPARING):
        raise InvalidEvent
    if any(draw["owner"] not in state.players or draw["code"] not in CATALOG
           or state.players[draw["owner"]].role != CATALOG[draw["code"]].role
           for draw in event.data["draws"]):
        raise InvalidEvent
    for index, draw in enumerate(event.data["draws"]):
        owner, code = draw["owner"], draw["code"]
        card_id = f"c{event.id}-{index}"
        state.cards[card_id] = CardInstance(card_id, owner, code)


register("cards_dealt", cards_dealt)


def award_tier_one(game, owner):
    role = game.state.players[owner].role
    code = draw_code(role, False, game.rng, tier=1)
    game._append("cards_dealt", "system", {"draws": [{"owner": owner, "code": code}]})


def offer_choice(game, owner, *, source):
    player = game.state.players.get(owner)
    if not player or player.role is None:
        return None
    options = [spec.code for spec in SPECS if spec.role == player.role and spec.tier == 1]
    if len(options) < 2:
        return None
    choices = game.rng.sample(options, 2)
    choice_id = f"choice-{len(game.events) + 1}"
    game._append("card_choice_offered", "system", {
        "id": choice_id, "owner": owner, "options": choices, "source": source,
    })
    return choice_id


def choose_card(self, player_id, choice_id, code):
    choice = self.state.card_choices.get(choice_id)
    if not choice or choice["owner"] != player_id or choice["chosen"] is not None:
        raise ValueError("No available card choice")
    if code not in choice["options"]:
        raise ValueError("Card is not one of the choices")
    self._append("card_choice_made", player_id, {"choice_id": choice_id, "code": code})


def choice_offered(state, event):
    data = event.data
    if data["owner"] not in state.players or data["id"] in state.card_choices:
        raise InvalidEvent
    if (len(data["options"]) != 2 or len(set(data["options"])) != 2
            or any(code not in CATALOG or CATALOG[code].role != state.players[data["owner"]].role
                   or CATALOG[code].tier != 1 for code in data["options"])):
        raise InvalidEvent
    state.card_choices[data["id"]] = {**data, "chosen": None}


def choice_made(state, event):
    choice = state.card_choices.get(event.data["choice_id"])
    if (not choice or choice["owner"] != event.actor or choice["chosen"] is not None
            or event.data["code"] not in choice["options"]):
        raise InvalidEvent
    choice["chosen"] = event.data["code"]
    card_id = f"c{event.id}-0"
    state.cards[card_id] = CardInstance(card_id, event.actor, event.data["code"])


register("card_choice_offered", choice_offered)
register("card_choice_made", choice_made)
