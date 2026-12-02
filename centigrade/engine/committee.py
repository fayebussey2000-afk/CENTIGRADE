"""Public nominations, private weighted ballots, and one Politician runoff."""

from collections import defaultdict

from .events import register
from .types import InvalidEvent, Phase, Role, RuleError, SeatVote, Team


def _eligible(state):
    return [pid for pid, player in state.players.items()
            if player.role == Role.POLITICIAN and pid not in state.seats]


def _active_candidates(vote):
    return [pid for pid in vote.endorsements if pid not in vote.withdrawn]


def base_tally(vote):
    totals = defaultdict(int, {candidate: 0 for candidate in _active_candidates(vote)})
    for voter, candidate in vote.ballots.items():
        totals[candidate] += vote.weights.get(voter, 0)
    return dict(totals)


def tally(vote):
    if vote.stage == "RUNOFF":
        totals = defaultdict(int, {candidate: 0 for candidate in vote.runoff_candidates})
        for candidate in vote.runoff_ballots.values():
            totals[candidate] += 1
        return dict(totals)
    totals = defaultdict(int, {candidate: 0 for candidate in _active_candidates(vote)})
    grants = defaultdict(int)
    protections = set()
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
        weight = vote.weights.get(voter, 0) + grants[voter]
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
    if self.state.phase != Phase.OPEN_FLOOR:
        raise RuleError("Seat voting is not open")
    if len(self.state.seats) != len([vote for vote in self.state.seat_votes if not vote.extraordinary]):
        raise RuleError("The previous committee election is unfinished")
    if any(at.status in ("PENDING", "PREPARING", "SELECTED", "ACTIVE") for at in self.state.attempts.values()):
        raise RuleError("Finish open engineering attempts before the election")
    if len(self.state.seats) >= self.config.committee_seats:
        raise RuleError("Committee is full")
    if not _eligible(self.state):
        raise RuleError("No eligible Politicians")
    if self.state.seat_votes and self.state.seat_votes[-1].stage != "DONE":
        raise RuleError("Finish the current election first")
    self._append("seat_vote_opened", host, {"seat": len(self.state.seats)})


def nominate(self, candidate, endorsee):
    vote = self.state.seat_votes[-1] if self.state.seat_votes else None
    if not vote or vote.stage != "CAMPAIGN":
        raise RuleError("No campaign is open")
    if candidate not in _eligible(self.state) or (vote.extraordinary and candidate != vote.challenger):
        raise RuleError("Only unelected Politicians may stand")
    if endorsee not in self.state.players or endorsee == candidate or self.state.players[endorsee].role is None:
        raise RuleError("Choose another player to endorse")
    self._append("candidate_nominated", candidate, {"endorsee": endorsee})


def begin_seat_vote(self, host):
    vote = self.state.seat_votes[-1] if self.state.seat_votes else None
    if not vote or vote.stage != "CAMPAIGN":
        raise RuleError("No campaign is open")
    if not _active_candidates(vote) or (vote.extraordinary and vote.challenger not in vote.endorsements):
        raise RuleError("At least one Politician must stand and name an endorsee")
    if self.state.pending_coalitions:
        raise RuleError("Resolve pending Coalition Ticket requests first")
    if any(item["contest"] == f"seat:{vote.seat}" for item in self.state.pending_blackmail.values()):
        raise RuleError("Resolve the pending Blackmail Dossier first")
    weights = {pid: 1 + player.influence for pid, player in self.state.players.items()}
    self._append("seat_ballot_opened", host, {"weights": weights})


def cast_vote(self, voter, candidate):
    vote = self.state.seat_votes[-1] if self.state.seat_votes else None
    if not vote or vote.stage not in ("CAMPAIGN", "BALLOT", "RUNOFF"):
        raise RuleError("No ballot is open")
    if voter not in self.state.players:
        raise RuleError("Unknown voter")
    if vote.stage in ("CAMPAIGN", "BALLOT"):
        if candidate not in _active_candidates(vote):
            raise RuleError("Candidate is not standing")
    else:
        if self.state.players[voter].role != Role.POLITICIAN:
            raise RuleError("Only Politicians vote in the runoff")
        if candidate not in vote.runoff_candidates:
            raise RuleError("Candidate is not in the runoff")
    if vote.stage == "CAMPAIGN":
        self.begin_seat_vote("system")
    self._append("seat_ballot", voter, {"candidate": candidate})


def cast_influence(self, voter, candidate, amount):
    raise RuleError("Influence is already included in your ballot's voting strength")


def close_seat_vote(self, host):
    vote = self.state.seat_votes[-1] if self.state.seat_votes else None
    if vote and vote.stage == "CAMPAIGN":
        self.begin_seat_vote(host)
        vote = self.state.seat_votes[-1]
    if not vote or vote.stage not in ("BALLOT", "RUNOFF"):
        raise RuleError("No ballot is open")
    totals = tally(vote)
    base_totals = base_tally(vote) if vote.stage == "BALLOT" else vote.base_totals
    candidates = _active_candidates(vote) if vote.stage == "BALLOT" else vote.runoff_candidates
    if len(candidates) == 1:
        winner = candidates[0]
    else:
        high = max((totals.get(pid, 0) for pid in candidates), default=0)
        tied = sorted(pid for pid in candidates if totals.get(pid, 0) == high)
        if len(tied) > 1 and vote.stage == "BALLOT":
            self._append("seat_runoff_opened", host, {"candidates": tied, "base_totals": base_totals})
            return None
        winner = self.rng.choice(tied) if len(tied) > 1 else tied[0]
    self._append("seat_vote_closed", host, {
        "winner": winner, "totals": totals, "base_totals": base_totals,
    })
    from .cards import deal, offer_choice
    if not vote.extraordinary or winner == vote.challenger:
        offer_choice(self, vote.endorsements[winner], source=f"seat-{vote.seat + 1}")
    for effect in vote.effects:
        if effect["code"] == "P04" and effect["actor"] == winner:
            offer_choice(self, vote.endorsements[effect["withdrawn"]], source=f"coalition-seat-{vote.seat + 1}")
    if not vote.extraordinary and len(self.state.seats) == 2:
        deal(self)
    return winner


def cast_committee_vote(self, member, team):
    if self.state.phase != Phase.FINAL_VOTE:
        raise RuleError("Committee voting is not open")
    if member not in self.state.seats:
        raise RuleError("Only seated Politicians may cast committee votes")
    if not isinstance(team, Team):
        team = Team(team)
    self._append("committee_ballot", member, {"team": team.value})


def seat_opened(state, event):
    if state.phase != Phase.OPEN_FLOOR or event.data["seat"] != len(state.seats):
        raise InvalidEvent
    if state.seat_votes and state.seat_votes[-1].stage != "DONE":
        raise InvalidEvent
    state.seat_votes.append(SeatVote(event.data["seat"], False))


def candidate_nominated(state, event):
    vote = state.seat_votes[-1] if state.seat_votes else None
    if (not vote or vote.stage != "CAMPAIGN" or event.actor not in _eligible(state)
            or (vote.extraordinary and event.actor != vote.challenger)
            or event.data["endorsee"] not in state.players or event.data["endorsee"] == event.actor
            or state.players[event.data["endorsee"]].role is None):
        raise InvalidEvent
    vote.endorsements[event.actor] = event.data["endorsee"]


def ballot_opened(state, event):
    vote = state.seat_votes[-1] if state.seat_votes else None
    if not vote or vote.stage != "CAMPAIGN" or not vote.endorsements:
        raise InvalidEvent
    vote.weights = dict(event.data["weights"])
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


def runoff_opened(state, event):
    vote = state.seat_votes[-1] if state.seat_votes else None
    if not vote or vote.stage != "BALLOT":
        raise InvalidEvent
    vote.stage = "RUNOFF"
    vote.runoff_candidates = list(event.data["candidates"])
    vote.base_totals = dict(event.data["base_totals"])


def seat_closed(state, event):
    vote = state.seat_votes[-1] if state.seat_votes else None
    winner = event.data["winner"]
    if (not vote or vote.stage not in ("BALLOT", "RUNOFF")
            or winner not in vote.endorsements
            or (winner in state.seats and not (vote.extraordinary and winner == vote.holder))):
        raise InvalidEvent
    vote.open = False
    vote.stage = "DONE"
    vote.winner = winner
    vote.final_totals = dict(event.data["totals"])
    vote.base_totals = dict(event.data["base_totals"])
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
register("seat_ballot_opened", ballot_opened)
register("seat_ballot", seat_ballot)
register("seat_runoff_opened", runoff_opened)
register("seat_vote_closed", seat_closed)
register("committee_ballot", committee_ballot)
