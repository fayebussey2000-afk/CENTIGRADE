from collections import defaultdict
from .types import *
from .events import register

def tally(vote):
    totals=defaultdict(int)
    for candidate in vote.ballots.values(): totals[candidate]+=1
    for voter,candidate,amount in vote.backing: totals[candidate]+=amount
    return dict(totals)

def open_seat_vote(self,host):
    if self.state.phase != Phase.OPEN_FLOOR: raise RuleError("Seat voting not open")
    eligible=[pid for pid,p in self.state.players.items() if p.role==Role.POLITICIAN and pid not in self.state.seats]
    if not eligible: raise RuleError("No eligible politicians")
    if len(self.state.seats)>=self.config.committee_seats: raise RuleError("Committee full")
    if any(v.open for v in self.state.seat_votes): raise RuleError("Seat vote already open")
    self._append("seat_vote_opened",host,{"seat":len(self.state.seats)})

def cast_vote(self,voter,candidate):
    if not self.state.seat_votes or not self.state.seat_votes[-1].open: raise RuleError("No open seat vote")
    if voter not in self.state.players or candidate not in self.state.players: raise RuleError("Unknown player")
    if self.state.players[candidate].role!=Role.POLITICIAN: raise RuleError("Candidate is not politician")
    if candidate in self.state.seats: raise RuleError("Politician already seated")
    self._append("seat_ballot",voter,{"seat":len(self.state.seats),"candidate":candidate})

def cast_influence(self,voter,candidate,amount):
    if not self.state.seat_votes or not self.state.seat_votes[-1].open: raise RuleError("No open seat vote")
    p=self.state.players.get(voter); c=self.state.players.get(candidate)
    if not p or not c: raise RuleError("Unknown player")
    if c.role!=Role.POLITICIAN or candidate in self.state.seats: raise RuleError("Invalid candidate")
    if amount<=0 or p.influence<amount: raise RuleError("Insufficient influence")
    self._append("seat_influence",voter,{"seat":len(self.state.seats),"candidate":candidate,"amount":amount})

def close_seat_vote(self,host):
    if not self.state.seat_votes or not self.state.seat_votes[-1].open: raise RuleError("No open seat vote")
    totals=tally(self.state.seat_votes[-1])
    if not totals:
        eligible=[pid for pid,p in self.state.players.items() if p.role==Role.POLITICIAN and pid not in self.state.seats]
        if not eligible: raise RuleError("No eligible politicians")
        winner=self.rng.choice(sorted(eligible))
    else:
        high=max(totals.values()); tops=sorted(k for k,v in totals.items() if v==high)
        winner=self.rng.choice(tops) if len(tops)>1 else tops[0]
    draw=winner
    self._append("seat_vote_closed",host,{"seat":len(self.state.seats),"winner":draw})
    return draw

def seat_opened(state,ev):
    seat=ev.data["seat"]
    if state.phase!=Phase.OPEN_FLOOR or seat!=len(state.seats): raise InvalidEvent
    state.seat_votes.append(SeatVote(seat,True))
register("seat_vote_opened",seat_opened)
def seat_ballot(state,ev):
    if not state.seat_votes or not state.seat_votes[-1].open: raise InvalidEvent
    candidate=ev.data["candidate"]
    if ev.actor not in state.players or candidate not in state.players: raise InvalidEvent
    if state.players[candidate].role!=Role.POLITICIAN or candidate in state.seats: raise InvalidEvent
    state.seat_votes[-1].ballots[ev.actor]=candidate
register("seat_ballot",seat_ballot)
def seat_influence(state,ev):
    if not state.seat_votes or not state.seat_votes[-1].open: raise InvalidEvent
    p=state.players.get(ev.actor); c=state.players.get(ev.data["candidate"])
    amount=int(ev.data["amount"])
    if not p or not c or p.influence<amount or amount<=0: raise InvalidEvent
    if c.role!=Role.POLITICIAN or ev.data["candidate"] in state.seats: raise InvalidEvent
    p.influence-=amount; c.backing+=amount
    state.seat_votes[-1].backing.append((ev.actor,ev.data["candidate"],amount))
register("seat_influence",seat_influence)
def seat_closed(state,ev):
    if not state.seat_votes or not state.seat_votes[-1].open: raise InvalidEvent
    winner=ev.data["winner"]
    if winner not in state.players or state.players[winner].role!=Role.POLITICIAN or winner in state.seats: raise InvalidEvent
    vote=state.seat_votes[-1]; vote.open=False; vote.winner=winner; state.seats.append(winner)
register("seat_vote_closed",seat_closed)
