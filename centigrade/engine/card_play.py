"""Validated action-card plays. Costs and the card are committed in one event."""

from .cards import CATALOG, offer_choice
from .committee import platform_recipients
from .events import register
from .types import Attempt, Goal, InvalidEvent, Phase, Role, RuleError


def _available(player):
    return (player.influence - player.funding_committed - player.locked_influence
            + player.funding_locked_overlap)


def _attempt(state, args, stage):
    try:
        attempt_id = int(args.get("attempt_id"))
    except (TypeError, ValueError):
        raise RuleError("Choose an attempt") from None
    attempt = state.attempts.get(attempt_id)
    if not attempt or attempt.status != stage:
        raise RuleError("Card is outside its attempt window")
    return attempt


def _recipient(state, args, *, other_than=None):
    pid = args.get("recipient")
    if pid not in state.players or pid == other_than:
        raise RuleError("Choose another valid player")
    return pid


def _amount(args, minimum, maximum, player):
    try:
        amount = int(args.get("amount"))
    except (TypeError, ValueError):
        raise RuleError("Enter a whole Influence amount") from None
    if amount < minimum or amount > maximum or amount > _available(player):
        raise RuleError("Insufficient transferable Influence or invalid amount")
    return amount


def _contest_used(state, actor, contest):
    return any(play["actor"] == actor and play["contest"] == contest
               for play in state.card_plays)


def _campaign(state):
    vote = state.seat_votes[-1] if state.seat_votes else None
    if state.phase not in (Phase.OPEN_FLOOR, Phase.FINAL_PREPARING) or not vote or vote.stage != "BALLOT":
        raise RuleError("Card requires an open committee ballot")
    return vote


def _franchise(state, args):
    recipients = args.get("recipients")
    if not isinstance(recipients, dict) or not 1 <= len(recipients) <= 3:
        raise RuleError("Choose up to three recipients")
    try:
        amounts = {pid: int(amount) for pid, amount in recipients.items()}
    except (TypeError, ValueError):
        raise RuleError("Enter whole bonus-vote amounts") from None
    if (any(pid not in state.players or not 1 <= amount <= 3 for pid, amount in amounts.items())
            or sum(amounts.values()) > 6):
        raise RuleError("Distribute at most six votes, at most three per player")
    return amounts


def play_card(self, actor, card_id, args):
    state = self.state
    card = state.cards.get(card_id)
    if not card or card.owner != actor or card.spent:
        raise RuleError("Card is not in your hand")
    spec = CATALOG[card.code]
    player = state.players[actor]
    if player.role != spec.role:
        raise RuleError("Card no longer matches your role")
    if any(item["owner"] == actor for item in state.pending_coalitions.values()) or any(
        item["owner"] == actor for item in state.pending_extraordinary.values()
    ):
        raise RuleError("Resolve your pending card request first")
    args = dict(args or {})
    code = card.code
    data = {"card_id": card_id, "code": code, "args": {}, "contest": None}

    if code in ("A01", "A06"):
        if state.phase not in (Phase.OPEN_FLOOR, Phase.FINAL_PREPARING) or any(at.status != "DONE" for at in state.attempts.values()) or any(v.stage != "DONE" for v in state.seat_votes):
            raise RuleError("Play this card between contests")
        recipient = _recipient(state, args, other_than=actor)
        if code == "A06" and state.players[recipient].role is None:
            raise RuleError("Retainer requires a recipient with a chosen role")
        amount = _amount(args, 1 if code == "A01" else 2, 3 if code == "A01" else 2, player)
        data["args"] = {"recipient": recipient, "amount": amount}
        if code == "A01":
            givers = {play["actor"] for play in state.card_plays
                      if play["actor"] != actor and play["args"].get("recipient") == recipient
                      and state.players[play["actor"]].role == Role.ARISTOCRAT}
            givers.update(offer.sender for offer in state.offers.values()
                          if offer.status == "ACCEPTED" and offer.recipient == recipient
                          and offer.sender != actor
                          and state.players[offer.sender].role == Role.ARISTOCRAT)
            data["args"]["intel"] = sorted(givers)
    elif code in ("A02", "A04", "A07"):
        at = _attempt(state, args, "PREPARING")
        recipient = _recipient(state, args, other_than=actor)
        if recipient not in (at.a, at.b):
            raise RuleError("Fund a participating Engineer")
        minimum = 3 if code == "A07" else 2
        amount = _amount(args, minimum, state.config.funding_limit, player)
        if sum(at.funding.values()) + amount > state.config.funding_limit:
            raise RuleError("Attempt funding limit reached")
        data["contest"] = f"attempt:{at.id}"
        data["args"] = {"attempt_id": at.id, "recipient": recipient, "amount": amount}
    elif code in ("A03", "A08"):
        vote = _campaign(state)
        candidate = args.get("candidate")
        if candidate not in vote.platforms or candidate in vote.withdrawn:
            raise RuleError("Choose a standing candidate")
        recipient = args.get("recipient")
        if recipient not in platform_recipients(vote.platforms[candidate]):
            raise RuleError("Gift a named beneficiary of that candidate's platform")
        amount = 2 if code == "A03" else 3
        if _available(player) < amount:
            raise RuleError("Insufficient transferable Influence")
        data["contest"] = f"seat:{vote.seat}"
        data["args"] = {"candidate": candidate, "recipient": recipient, "amount": amount}
    elif code in ("A05", "A09"):
        if state.phase != Phase.FINAL_PREPARING:
            raise RuleError("Card must be played before the final mandate")
        recipient = _recipient(state, args, other_than=actor)
        amount = 1 if code == "A05" else 4
        if _available(player) < amount:
            raise RuleError("Insufficient transferable Influence")
        data["contest"] = "final"
        data["args"] = {"recipient": recipient, "amount": amount}
    elif code in ("P01", "P02", "P05", "P06", "P07", "P08"):
        active_campaign = bool(state.seat_votes and state.seat_votes[-1].stage == "BALLOT")
        if code in ("P05", "P07", "P08") and state.phase == Phase.FINAL_PREPARING and not active_campaign:
            vote, contest = None, "final"
        else:
            vote = _campaign(state)
            contest = f"seat:{vote.seat}"
        if code in ("P01", "P02", "P06") and vote is None:
            raise RuleError("This card only affects a committee election")
        details = {}
        if code == "P01":
            details["recipient"] = _recipient(state, args, other_than=actor)
        elif code in ("P02", "P05", "P07"):
            target = args.get("target")
            if target not in state.players:
                raise RuleError("Choose a valid player to target")
            details["target"] = target
            if code == "P07":
                destination = args.get("destination")
                if vote and (destination not in vote.platforms or destination in vote.withdrawn):
                    raise RuleError("Choose a standing candidate")
                if not vote and destination not in ("red", "blue"):
                    raise RuleError("Choose a mandate side")
                details["destination"] = destination
        elif code == "P06":
            candidate = args.get("candidate")
            if candidate not in vote.platforms or candidate in vote.withdrawn:
                raise RuleError("Choose a standing candidate")
            details["candidate"] = candidate
        elif code == "P08":
            details["recipients"] = _franchise(state, args)
        data["contest"] = contest
        data["args"] = details
    elif code == "P03":
        vote = state.seat_votes[-1] if state.seat_votes else None
        if state.phase not in (Phase.OPEN_FLOOR, Phase.FINAL_PREPARING) or not vote or vote.stage != "DONE":
            raise RuleError("Audit the most recently completed committee election")
        data["contest"] = f"seat:{vote.seat}"
        data["args"] = {"seat": vote.seat}
    elif code == "P04":
        vote = _campaign(state)
        target = args.get("candidate")
        if (actor not in vote.platforms or actor in vote.withdrawn
                or target not in vote.platforms or target == actor
                or target in vote.withdrawn or vote.ballots):
            raise RuleError("Choose another standing, willing candidate")
        if not (platform_recipients(vote.platforms[actor]) and platform_recipients(vote.platforms[target])) or (platform_recipients(vote.platforms[actor]) & platform_recipients(vote.platforms[target])):
            raise RuleError("Coalition platforms must benefit different players")
        contest = f"seat:{vote.seat}"
        if _contest_used(state, actor, contest) or any(
            item["owner"] == actor for item in state.pending_coalitions.values()
        ):
            raise RuleError("You already have a card or request for this election")
        request_id = len(self.events) + 1
        self._append("coalition_requested", actor, {"id": request_id,
            "card_id": card_id, "target": target, "contest": contest})
        return
    elif code == "P09":
        if (state.phase != Phase.FINAL_PREPARING or len(state.seats) < 3
                or any(play["code"] == "P09" for play in state.card_plays)
                or state.pending_extraordinary
                or not state.seat_votes or state.seat_votes[-1].stage != "DONE"):
            raise RuleError("Extraordinary Election is unavailable")
        try:
            seat_index = int(args.get("seat"))
        except (TypeError, ValueError):
            raise RuleError("Choose an occupied seat") from None
        challenger = args.get("challenger")
        if not 0 <= seat_index < len(state.seats):
            raise RuleError("Choose an occupied seat")
        if (challenger not in state.players or state.players[challenger].role != Role.POLITICIAN
                or challenger in state.seats):
            raise RuleError("Choose an unelected Politician to challenge")
        contest = f"seat:{len(state.seat_votes)}"
        if challenger != actor:
            request_id = len(self.events) + 1
            self._append("extraordinary_requested", actor, {"id": request_id,
                "card_id": card_id, "target": challenger, "seat": seat_index,
                "contest": contest})
            return
        data["contest"] = contest
        data["args"] = {"challenger": challenger, "seat": seat_index}
    elif code in ("E01", "E03", "E04", "E05", "E07", "E08"):
        at = _attempt(state, args, "PREPARING")
        participant = actor in (at.a, at.b)
        if code == "E05" and participant:
            raise RuleError("Remote Interference targets another pair")
        if code not in ("E05", "E08") and not participant:
            raise RuleError("You must participate in this attempt")
        data["contest"] = f"attempt:{at.id}"
        data["args"] = {"attempt_id": at.id}
    elif code == "E02":
        at = _attempt(state, args, "SELECTED")
        if actor not in (at.a, at.b):
            raise RuleError("You must participate in this attempt")
        from centigrade.minigames import REGISTRY
        options = sorted(name for name in REGISTRY if name != at.minigame)
        replacement = self.rng.choice(options)
        data["contest"] = f"attempt:{at.id}"
        data["args"] = {"attempt_id": at.id, "replacement": replacement,
                        "round": REGISTRY[replacement].new_round(self.rng, at.difficulty)}
    elif code == "E06":
        if state.phase != Phase.OPEN_FLOOR or any(
            play["code"] == "E06" for play in state.card_plays
        ):
            raise RuleError("Overtime has already been authorized or work is closed")
        partner = _recipient(state, args, other_than=actor)
        if state.players[partner].role != Role.ENGINEER:
            raise RuleError("Choose a willing Engineer")
        if any(at.status != "DONE" and (actor in (at.a, at.b) or partner in (at.a, at.b))
               for at in state.attempts.values()):
            raise RuleError("An Engineer already has an open attempt")
        if any(at.status != "DONE" for at in state.attempts.values()):
            raise RuleError(
                "Another Engineer attempt is already in progress. "
                "Please wait for it to finish before starting a new one."
            )
        try:
            goal = Goal(args.get("goal"))
        except ValueError:
            raise RuleError("Choose a direction") from None
        data["contest"] = f"attempt:{len(self.events) + 1}"
        data["args"] = {"partner": partner, "goal": goal.value}
    else:
        raise RuleError("This card's rule is not available yet")

    if data["contest"] and _contest_used(state, actor, data["contest"]):
        raise RuleError("You already played a card on this contest")
    self._append("card_played", actor, data)
    if code == "A06":
        offer_choice(self, data["args"]["recipient"], source="retainer")


def respond_blackmail(self, player_id, play_id, discard_card=None):
    pending = self.state.pending_blackmail.get(play_id)
    if not pending or pending["target"] != player_id:
        raise RuleError("No Blackmail Dossier awaits your choice")
    if discard_card is not None:
        card = self.state.cards.get(discard_card)
        if not card or card.owner != player_id or card.spent:
            raise RuleError("Choose an unused card to discard")
    self._append("blackmail_answered", player_id, {
        "play_id": play_id, "discard_card": discard_card,
    })


def respond_coalition(self, player_id, request_id, accept):
    request = self.state.pending_coalitions.get(request_id)
    if not request or request["target"] != player_id:
        raise RuleError("No coalition request awaits your answer")
    if not accept:
        self._append("coalition_rejected", player_id, {"request_id": request_id})
        return
    card = self.state.cards.get(request["card_id"])
    vote = self.state.seat_votes[-1]
    if (not card or card.spent or vote.stage != "BALLOT"
            or request["owner"] not in vote.platforms
            or player_id not in vote.platforms
            or request["owner"] in vote.withdrawn or player_id in vote.withdrawn
            or vote.ballots
            or not platform_recipients(vote.platforms[request["owner"]]).isdisjoint(platform_recipients(vote.platforms[player_id]))
            or _contest_used(self.state, request["owner"], request["contest"])):
        raise RuleError("Coalition request is no longer valid")
    self._append("card_played", request["owner"], {
        "card_id": card.id, "code": "P04", "contest": request["contest"],
        "args": {"withdrawn": player_id, "request_id": request_id},
    })


def respond_extraordinary(self, player_id, request_id, accept):
    request = self.state.pending_extraordinary.get(request_id)
    if not request or request["target"] != player_id:
        raise RuleError("No extraordinary challenge awaits your answer")
    if not accept:
        self._append("extraordinary_rejected", player_id, {"request_id": request_id})
        return
    card = self.state.cards.get(request["card_id"])
    if not card or card.spent:
        raise RuleError("Challenge card is no longer available")
    self._append("card_played", request["owner"], {
        "card_id": card.id, "code": "P09", "contest": request["contest"],
        "args": {"challenger": player_id, "seat": request["seat"],
                 "request_id": request_id},
    })


def card_played(state, event):
    data = event.data
    card = state.cards.get(data["card_id"])
    if not card or card.owner != event.actor or card.spent or card.code != data["code"]:
        raise InvalidEvent
    contest = data["contest"]
    if contest and _contest_used(state, event.actor, contest):
        raise InvalidEvent
    code, args = card.code, data["args"]
    player = state.players.get(event.actor)
    if not player or player.role != CATALOG[code].role:
        raise InvalidEvent
    if code.startswith("A"):
        if args.get("recipient") not in state.players or not isinstance(args.get("amount"), int):
            raise InvalidEvent
        if code in ("A02", "A04", "A07") and args.get("attempt_id") not in state.attempts:
            raise InvalidEvent
        if code in ("A03", "A08"):
            vote = state.seat_votes[-1] if state.seat_votes else None
            if (not vote or vote.stage != "BALLOT"
                    or args["recipient"] not in platform_recipients(vote.platforms.get(args.get("candidate"), []))
                    or args["candidate"] in vote.withdrawn):
                raise InvalidEvent
        if code in ("A05", "A09") and state.phase != Phase.FINAL_PREPARING:
            raise InvalidEvent
        if code in ("A01", "A06") and state.phase not in (Phase.OPEN_FLOOR, Phase.FINAL_PREPARING):
            raise InvalidEvent
        if code == "A06" and state.players[args["recipient"]].role is None:
            raise InvalidEvent
    elif code.startswith("P"):
        if code == "P09":
            seat_index = args.get("seat")
            if (state.phase != Phase.FINAL_PREPARING or not isinstance(seat_index, int)
                    or not 0 <= seat_index < len(state.seats)
                    or not state.seat_votes or state.seat_votes[-1].stage != "DONE"
                    or args.get("challenger") not in state.players
                    or any(play["code"] == "P09" for play in state.card_plays)):
                raise InvalidEvent
            holder = state.seats[seat_index]
            if not any(v.winner == holder and holder in v.platforms for v in state.seat_votes):
                raise InvalidEvent
            if "request_id" in args and args["request_id"] not in state.pending_extraordinary:
                raise InvalidEvent
        elif code == "P03":
            seat_index = args.get("seat")
            if (not isinstance(seat_index, int) or not 0 <= seat_index < len(state.seat_votes)
                    or state.seat_votes[seat_index].stage != "DONE"):
                raise InvalidEvent
        elif contest == "final":
            if state.phase != Phase.FINAL_PREPARING:
                raise InvalidEvent
        else:
            vote = state.seat_votes[-1] if state.seat_votes else None
            if not vote or vote.stage != "BALLOT" or contest != f"seat:{vote.seat}":
                raise InvalidEvent
            if code == "P04" and args.get("request_id") not in state.pending_coalitions:
                raise InvalidEvent
        if code in ("P02", "P05", "P07") and args.get("target") not in state.players:
            raise InvalidEvent
        if code == "P01" and args.get("recipient") not in state.players:
            raise InvalidEvent
        if code == "P08" and (not isinstance(args.get("recipients"), dict)
                               or any(pid not in state.players for pid in args["recipients"])):
            raise InvalidEvent
    elif code.startswith("E"):
        if code == "E06":
            if (state.phase != Phase.OPEN_FLOOR or args.get("partner") not in state.players
                    or state.players[args["partner"]].role != Role.ENGINEER
                    or any(play["code"] == "E06" for play in state.card_plays)
                    or any(at.status != "DONE" for at in state.attempts.values())):
                raise InvalidEvent
        else:
            at = state.attempts.get(args.get("attempt_id"))
            expected = "SELECTED" if code == "E02" else "PREPARING"
            if not at or at.status != expected:
                raise InvalidEvent
    if code in ("A01", "A06", "A02", "A03", "A04", "A05", "A07", "A08", "A09"):
        recipient = state.players[args["recipient"]]
        amount = args["amount"]
        if amount <= 0 or amount > _available(player):
            raise InvalidEvent
        if code in ("A02", "A04", "A07"):
            at = state.attempts[args["attempt_id"]]
            if at.status != "PREPARING" or sum(at.funding.values()) + amount > state.config.funding_limit:
                raise InvalidEvent
        player.influence -= amount
        recipient.influence += amount
        if code == "A01":
            recipient.locked_influence += amount
        if code in ("A02", "A04", "A07"):
            at.funding[recipient.id] = at.funding.get(recipient.id, 0) + amount
            recipient.funding_committed += amount
            at.effects.append({"code": code, "actor": event.actor})
        if code in ("A03", "A08"):
            state.seat_votes[-1].effects.append({"code": code, "actor": event.actor,
                                                 "candidate": args["candidate"]})
        if code in ("A05", "A09"):
            state.final_effects.append({"code": code, "actor": event.actor,
                                        "recipient": recipient.id})
    elif code.startswith("P"):
        if code == "P03":
            pass
        elif code == "P09":
            from .types import SeatVote
            seat_index = args["seat"]
            holder = state.seats[seat_index]
            old_vote = next(v for v in reversed(state.seat_votes) if v.winner == holder)
            new_vote = SeatVote(len(state.seat_votes), False, extraordinary=True,
                                challenged_seat=seat_index, holder=holder,
                                challenger=args["challenger"])
            new_vote.platforms[holder] = old_vote.platforms[holder]
            state.seat_votes.append(new_vote)
            if "request_id" in args:
                del state.pending_extraordinary[args["request_id"]]
        else:
            effect = {"code": code, "actor": event.actor, "id": event.id, **args}
            if data["contest"] == "final":
                state.final_effects.append(effect)
            else:
                state.seat_votes[-1].effects.append(effect)
            if code == "P05":
                target = args["target"]
                available_cards = [item for item in state.cards.values()
                                   if item.owner == target and not item.spent and item.id != card.id]
                if available_cards:
                    state.pending_blackmail[event.id] = {"target": target,
                                                         "contest": data["contest"]}
            if code == "P04":
                state.seat_votes[-1].withdrawn.append(args["withdrawn"])
                del state.pending_coalitions[args["request_id"]]
    elif code.startswith("E"):
        if code == "E06":
            at = Attempt(event.id, event.actor, args["partner"], Goal(args["goal"]),
                         "", "PENDING", None, event.ts, overtime=True)
            state.attempts[event.id] = at
        else:
            at = state.attempts[args["attempt_id"]]
            at.effects.append({"code": code, "actor": event.actor})
            if code == "E02":
                at.minigame = args["replacement"]
                at.round = args["round"]
    else:
        raise InvalidEvent
    card.spent = True
    state.card_plays.append({"actor": event.actor, "code": code,
                             "contest": contest, "args": args, "event_id": event.id})


register("card_played", card_played)


def blackmail_answered(state, event):
    pending = state.pending_blackmail.get(event.data["play_id"])
    if not pending or pending["target"] != event.actor:
        raise InvalidEvent
    discarded = event.data["discard_card"]
    if pending["contest"] != "final":
        seat_index = int(pending["contest"].split(":")[1])
        if seat_index >= len(state.seat_votes):
            raise InvalidEvent
    effects = (state.final_effects if pending["contest"] == "final"
               else state.seat_votes[int(pending["contest"].split(":")[1])].effects)
    effect = next((item for item in effects if item["id"] == event.data["play_id"]), None)
    if effect is None:
        raise InvalidEvent
    if discarded is not None:
        card = state.cards.get(discarded)
        if not card or card.owner != event.actor or card.spent:
            raise InvalidEvent
        card.spent = True
    effect["penalty"] = discarded is None
    del state.pending_blackmail[event.data["play_id"]]


register("blackmail_answered", blackmail_answered)


def coalition_requested(state, event):
    data = event.data
    vote = state.seat_votes[-1] if state.seat_votes else None
    if (not vote or vote.stage != "BALLOT" or data["id"] in state.pending_coalitions
            or data["target"] not in vote.platforms or event.actor not in vote.platforms):
        raise InvalidEvent
    state.pending_coalitions[data["id"]] = {**data, "owner": event.actor}


def coalition_rejected(state, event):
    request = state.pending_coalitions.get(event.data["request_id"])
    if not request or request["target"] != event.actor:
        raise InvalidEvent
    del state.pending_coalitions[event.data["request_id"]]


register("coalition_requested", coalition_requested)
register("coalition_rejected", coalition_rejected)


def extraordinary_requested(state, event):
    data = event.data
    if data["id"] in state.pending_extraordinary or data["target"] not in state.players:
        raise InvalidEvent
    state.pending_extraordinary[data["id"]] = {**data, "owner": event.actor}


def extraordinary_rejected(state, event):
    request = state.pending_extraordinary.get(event.data["request_id"])
    if not request or request["target"] != event.actor:
        raise InvalidEvent
    del state.pending_extraordinary[event.data["request_id"]]


register("extraordinary_requested", extraordinary_requested)
register("extraordinary_rejected", extraordinary_rejected)
