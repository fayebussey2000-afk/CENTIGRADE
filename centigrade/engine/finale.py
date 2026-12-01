from collections import Counter
from .types import *
from .events import register

def score(state):
    bomb=Team.RED if state.readiness > state.config.bomb_threshold else Team.BLUE
    counts={Team.RED:0,Team.BLUE:0}
    for pid in state.seats:
        team=state.players[pid].team
        if team in counts: counts[team]+=1
    if counts[Team.RED]==counts[Team.BLUE]: committee=state.config.tie_winner
    else: committee=Team.RED if counts[Team.RED]>counts[Team.BLUE] else Team.BLUE
    rw=sum(w for pid,w in state.final_weights.items() if state.final_votes.get(pid)==Team.RED)
    bw=sum(w for pid,w in state.final_weights.items() if state.final_votes.get(pid)==Team.BLUE)
    if rw==bw: final=state.config.tie_winner
    else: final=Team.RED if rw>bw else Team.BLUE
    winner=Team.RED if sum(e==Team.RED for e in (bomb,committee,final))>=2 else Team.BLUE
    return Result(bomb,committee,final,winner,rw,bw)

def end_open_floor(self,host):
    if self.state.phase != Phase.OPEN_FLOOR: raise RuleError("Floor is not open")
    self._append("floor_ended",host,{})

def cast_final_vote(self,voter,team):
    if self.state.phase!=Phase.FINAL_VOTE: raise RuleError("Final vote not open")
    if voter not in self.state.players: raise RuleError("Unknown player")
    if not isinstance(team,Team): team=Team(team)
    self._append("final_ballot",voter,{"team":team.value})

def close_final_vote(self,host):
    if self.state.phase!=Phase.FINAL_VOTE: raise RuleError("Final vote not open")
    self._append("final_closed",host,{})
    return self.state.result

def floor_ended(state,ev):
    if state.phase!=Phase.OPEN_FLOOR: raise InvalidEvent
    for o in state.offers.values():
        if o.status=="PENDING":
            o.status="CANCELLED"; state.players[o.sender].influence+=o.amount
    for at in state.attempts.values():
        if at.status in ("PENDING","ACTIVE"):
            at.status="DONE"; at.outcome=Outcome.FAILURE
    state.final_weights={pid:1+p.influence+p.backing for pid,p in state.players.items()}
    state.phase=Phase.FINAL_VOTE
register("floor_ended",floor_ended)
def final_ballot(state,ev):
    if state.phase!=Phase.FINAL_VOTE: raise InvalidEvent
    if ev.actor not in state.players: raise InvalidEvent
    state.final_votes[ev.actor]=Team(ev.data["team"])
register("final_ballot",final_ballot)
def final_closed(state,ev):
    if state.phase!=Phase.FINAL_VOTE: raise InvalidEvent
    state.result=score(state); state.phase=Phase.FINISHED
register("final_closed",final_closed)
