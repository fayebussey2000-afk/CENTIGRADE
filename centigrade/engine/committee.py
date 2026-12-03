"""Public platforms, private weighted ballots, and one Politician runoff."""

from collections import defaultdict

from .events import register
from .types import InvalidEvent, Phase, Role, RuleError, SeatVote, Team


PLATFORM_COSTS = {"briefing": 1, "protection": 1, "commission": 2, "authority": 2}


def _eligible(state):
    return [pid for pid, player in state.players.items()
            if player.role == Role.POLITICIAN and pid not in state.seats]


def _active_candidates(vote):
    return [pid for pid in vote.platforms if pid not in vote.withdrawn]


def platform_recipients(platform):
    return {promise["recipient"] for promise in platform}


def validate_platform(state, vote, platform):
    if (not isinstance(platform, list) or any(
        not isinstance(promise, dict) or not isinstance(promise.get("kind"), str)
        or promise["kind"] not in PLATFORM_COSTS for promise in platform
    ) or sum(PLATFORM_COSTS[promise["kind"]] for promise in platform) > 3):
        raise RuleError("A platform may spend at most three pledge points")
    result = []
    for promise in platform:
        kind, recipient = promise["kind"], promise.get("recipient")
        if not isinstance(recipient, str) or recipient not in state.players or state.players[recipient].role is None:
            raise RuleError("Name a player with a chosen role for each pledge")
        if kind == "commission" and state.players[recipient].role != Role.ENGINEER:
            raise RuleError("A Technical Commission must name an Engineer")
        normalized = {"kind": kind, "recipient": recipient}
        if kind == "protection":
            contest = promise.get("contest")
            future_seats = {f"seat:{index}" for index in range(vote.seat + 1, state.config.committee_seats)}
            if not isinstance(contest, str) or contest not in future_seats | {"final"}:
                raise RuleError("Protect a specified future election or the final mandate")
            normalized["contest"] = contest
        result.append(normalized)
    return result


def base_tally(vote, weights=None):
    weights = vote.weights if weights is None else weights
    totals = defaultdict(int, {candidate: 0 for candidate in _active_candidates(vote)})
    for voter, candidate in vote.ballots.items():
        totals[candidate] += weights.get(voter, 0)
    return dict(totals)


def tally(vote, weights=None):
    weights = vote.weights if weights is None else weights
    if vote.stage == "RUNOFF":
        totals = defaultdict(int, {candidate: 0 for candidate in vote.runoff_candidates})
        for candidate in vote.runoff_ballots.values():
            totals[candidate] += 1
        return dict(totals)
    totals = defaultdict(int, {candidate: 0 for candidate in _active_candidates(vote)})
    grants = defaultdict(int)
    protections = set(vote.protected_voters)
    for effect in vote.effects:
        code = effect["code"]
        if code == "P01":
            grants[effect["recipient"]] += 2
        elif code == "P08":
            for pid, amount in effect["recipients"].items():
                grants[pid] += amount
        elif code in ("A03", "A08"):
            totals[effect["candidate"]] += 2 if code == "A03" else 6
        elif code == "P06":
            protections.update(voter for voter, candidate in vote.ballots.items()
                               if candidate == effect["candidate"])
    for voter, candidate in vote.ballots.items():
        weight = weights.get(voter, 0) + grants[voter]
        if weight <= 0:
            continue
        redirected = defaultdict(int)
        if voter not in protections:
            for effect in vote.effects:
                if effect.get("target") != voter:
                    continue
                code = effect["code"]
                if code == "P02":
                    weight = max(1, weight - 2)
                elif code == "P05" and effect.get("penalty", True):
                    weight = max(1, weight - 4)
                elif code == "P07" and effect["destination"] != candidate:
                    moved = min(4, max(0, weight - 1))
                    weight -= moved
                    redirected[effect["destination"]] += moved
        totals[candidate] += weight
        for destination, amount in redirected.items():
            totals[destination] += amount
    return dict(totals)


def open_seat_vote(self, host):
    state = self.state
    if state.phase != Phase.OPEN_FLOOR or len(state.seats) >= self.config.committee_seats:
        raise RuleError("No committee seat is available")
    if any(at.status in ("PENDING", "PREPARING", "SELECTED", "ACTIVE") for at in state.attempts.values()):
        raise RuleError("Finish open engineering attempts before the election")
    if not _eligible(state) or (state.seat_votes and state.seat_votes[-1].stage != "DONE"):
        raise RuleError("Finish the current election or choose eligible Politicians")
    self._append("seat_vote_opened", host, {"seat": len(state.seats)})


def nominate(self, candidate, platform):
    vote = self.state.seat_votes[-1] if self.state.seat_votes else None
    if not vote or vote.stage != "CAMPAIGN" or candidate not in _eligible(self.state):
        raise RuleError("Only an eligible Politician may stand while platforms are open")
    if vote.extraordinary and candidate != vote.challenger:
        raise RuleError("Only the named challenger may submit a platform")
    pledges = validate_platform(self.state, vote, platform)
    self._append("candidate_nominated", candidate, {"platform": pledges})


def lock_platforms(self, host):
    vote = self.state.seat_votes[-1] if self.state.seat_votes else None
    if not vote or vote.stage != "CAMPAIGN" or not _active_candidates(vote):
        raise RuleError("At least one Politician must submit a platform")
    if vote.extraordinary and vote.challenger not in vote.platforms:
        raise RuleError("The challenger must submit a platform")
    self._append("seat_platforms_locked", host, {})


def begin_seat_vote(self, host):
    """Compatibility name for callers that open the ballot after campaigns."""
    return lock_platforms(self, host)


def cast_vote(self, voter, candidate):
    vote = self.state.seat_votes[-1] if self.state.seat_votes else None
    if not vote or vote.stage not in ("BALLOT", "RUNOFF") or voter not in self.state.players:
        raise RuleError("No ballot is open")
    if vote.stage == "BALLOT" and candidate not in _active_candidates(vote):
        raise RuleError("Candidate is not standing")
    if vote.stage == "RUNOFF" and (self.state.players[voter].role != Role.POLITICIAN
                                    or candidate not in vote.runoff_candidates):
        raise RuleError("Only Politicians may vote for a runoff candidate")
    self._append("seat_ballot", voter, {"candidate": candidate})


def cast_influence(self, voter, candidate, amount):
    raise RuleError("Influence is already included in your ballot's voting strength")


def lock_seat_vote(self, host):
    vote = self.state.seat_votes[-1] if self.state.seat_votes else None
    if not vote or vote.stage != "BALLOT":
        raise RuleError("Votes and cards are not open")
    if self.state.pending_coalitions or any(
        item["contest"] == f"seat:{vote.seat}" for item in self.state.pending_blackmail.values()
    ):
        raise RuleError("Resolve pending card decisions before locking votes")
    weights = {pid: 1 + player.influence for pid, player in self.state.players.items()}
    self._append("seat_votes_locked", host, {"weights": weights})


def close_seat_vote(self, host):
    vote = self.state.seat_votes[-1] if self.state.seat_votes else None
    if not vote or vote.stage not in ("LOCKED", "RUNOFF"):
        raise RuleError("Lock votes and cards before finishing the election")
    totals = tally(vote)
    base_totals = base_tally(vote) if vote.stage == "LOCKED" else vote.base_totals
    candidates = _active_candidates(vote) if vote.stage == "LOCKED" else vote.runoff_candidates
    if len(candidates) == 1:
        winner = candidates[0]
    else:
        high = max((totals.get(pid, 0) for pid in candidates), default=0)
        tied = sorted(pid for pid in candidates if totals.get(pid, 0) == high)
        if len(tied) > 1 and vote.stage == "LOCKED":
            self._append("seat_runoff_opened", host, {"candidates": tied, "base_totals": base_totals})
            return None
        winner = self.rng.choice(tied) if len(tied) > 1 else tied[0]
    awarded = []
    if not vote.extraordinary or winner == vote.challenger:
        awarded.append(vote.platforms[winner])
    for effect in vote.effects:
        if effect["code"] == "P04" and effect["actor"] == winner:
            awarded.append(vote.platforms[effect["withdrawn"]])
    self._append("seat_vote_closed", host, {
        "winner": winner, "totals": totals, "base_totals": base_totals,
    })
    from .cards import award_tier_one, deal
    for platform in awarded:
        for promise in platform:
            if promise["kind"] == "briefing":
                award_tier_one(self, promise["recipient"])
    if not vote.extraordinary and len(self.state.seats) == 2:
        deal(self)
    return winner


def cast_committee_vote(self, member, team):
    if self.state.phase != Phase.FINAL_VOTE or member not in self.state.seats:
        raise RuleError("Only seated Politicians may cast committee votes")
    if not isinstance(team, Team):
        team = Team(team)
    self._append("committee_ballot", member, {"team": team.value})


def seat_opened(state, event):
    if state.phase != Phase.OPEN_FLOOR or event.data["seat"] != len(state.seats):
        raise InvalidEvent
    if state.seat_votes and state.seat_votes[-1].stage != "DONE":
        raise InvalidEvent
    vote = SeatVote(event.data["seat"], False)
    vote.protected_voters = list(state.ballot_protections.get(f"seat:{vote.seat}", []))
    state.seat_votes.append(vote)


def candidate_nominated(state, event):
    vote = state.seat_votes[-1] if state.seat_votes else None
    if (not vote or vote.stage != "CAMPAIGN" or event.actor not in _eligible(state)
            or (vote.extraordinary and event.actor != vote.challenger)):
        raise InvalidEvent
    try:
        vote.platforms[event.actor] = validate_platform(state, vote, event.data["platform"])
    except (RuleError, KeyError):
        raise InvalidEvent from None


def platforms_locked(state, event):
    vote = state.seat_votes[-1] if state.seat_votes else None
    if not vote or vote.stage != "CAMPAIGN" or not _active_candidates(vote):
        raise InvalidEvent
    vote.stage = "BALLOT"
    vote.open = True


def seat_ballot(state, event):
    vote = state.seat_votes[-1] if state.seat_votes else None
    if not vote or not vote.open or event.actor not in state.players:
        raise InvalidEvent
    candidate = event.data["candidate"]
    if vote.stage == "BALLOT" and candidate in _active_candidates(vote):
        vote.ballots[event.actor] = candidate
    elif (vote.stage == "RUNOFF" and candidate in vote.runoff_candidates
          and state.players[event.actor].role == Role.POLITICIAN):
        vote.runoff_ballots[event.actor] = candidate
    else:
        raise InvalidEvent


def votes_locked(state, event):
    vote = state.seat_votes[-1] if state.seat_votes else None
    if not vote or vote.stage != "BALLOT":
        raise InvalidEvent
    vote.weights = dict(event.data["weights"])
    vote.stage = "LOCKED"
    vote.open = False


def runoff_opened(state, event):
    vote = state.seat_votes[-1] if state.seat_votes else None
    if not vote or vote.stage != "LOCKED":
        raise InvalidEvent
    vote.stage = "RUNOFF"
    vote.open = True
    vote.runoff_candidates = list(event.data["candidates"])
    vote.base_totals = dict(event.data["base_totals"])


def _award_platform(state, platform):
    for promise in platform:
        kind, recipient = promise["kind"], promise["recipient"]
        if kind == "commission":
            state.technical_commissions[recipient] = state.technical_commissions.get(recipient, 0) + 1
        elif kind == "protection":
            if promise["contest"] == "final":
                state.final_effects.append({"code": "PLATFORM_PROTECT", "recipient": recipient})
            else:
                state.ballot_protections.setdefault(promise["contest"], []).append(recipient)
        elif kind == "authority":
            state.final_effects.append({"code": "PLATFORM_VOTES", "recipient": recipient})


def seat_closed(state, event):
    vote = state.seat_votes[-1] if state.seat_votes else None
    winner = event.data["winner"]
    if (not vote or vote.stage not in ("LOCKED", "RUNOFF") or winner not in vote.platforms
            or (winner in state.seats and not (vote.extraordinary and winner == vote.holder))):
        raise InvalidEvent
    vote.open = False
    vote.stage = "DONE"
    vote.winner = winner
    vote.final_totals = dict(event.data["totals"])
    vote.base_totals = dict(event.data["base_totals"])
    if not vote.extraordinary or winner == vote.challenger:
        _award_platform(state, vote.platforms[winner])
    for effect in vote.effects:
        if effect["code"] == "P04" and effect["actor"] == winner:
            _award_platform(state, vote.platforms[effect["withdrawn"]])
    if vote.extraordinary:
        state.seats[vote.challenged_seat] = winner
    else:
        state.seats.append(winner)
        if len(state.seats) < state.config.committee_seats:
            state.working_phase += 1
            state.phase = Phase.OPEN_FLOOR
        else:
            state.phase = Phase.FINAL_PREPARING


def committee_ballot(state, event):
    if state.phase != Phase.FINAL_VOTE or event.actor not in state.seats:
        raise InvalidEvent
    state.committee_votes[event.actor] = Team(event.data["team"])


register("seat_vote_opened", seat_opened)
register("candidate_nominated", candidate_nominated)
register("seat_platforms_locked", platforms_locked)
register("seat_ballot", seat_ballot)
register("seat_votes_locked", votes_locked)
register("seat_runoff_opened", runoff_opened)
register("seat_vote_closed", seat_closed)
register("committee_ballot", committee_ballot)
