from collections import Counter
from .types import *
from .events import register

def final_tally(state):
    totals={Team.RED:0,Team.BLUE:0}
    grants={pid:0 for pid in state.players}
    protected=set()
    for effect in state.final_effects:
        if effect["code"]=="A09": grants[effect["recipient"]]+=6
        elif effect["code"]=="PLATFORM_VOTES": grants[effect["recipient"]]+=3
        elif effect["code"]=="P08":
            for pid,amount in effect["recipients"].items(): grants[pid]+=amount
        elif effect["code"] in ("A05", "PLATFORM_PROTECT"): protected.add(effect["recipient"])
    for pid,original in state.final_votes.items():
        weight=state.final_weights.get(pid,0)+grants[pid]
        if weight<=0: continue
        redirected={Team.RED:0,Team.BLUE:0}
        if pid not in protected:
            for effect in state.final_effects:
                if effect.get("target")!=pid: continue
                if effect["code"]=="P05" and effect.get("penalty",True):
                    weight=max(1,weight-4)
                elif effect["code"]=="P07":
                    destination=Team(effect["destination"])
                    if destination!=original:
                        moved=min(4,max(0,weight-1)); weight-=moved; redirected[destination]+=moved
        totals[original]+=weight
        for team,amount in redirected.items(): totals[team]+=amount
    return totals[Team.RED],totals[Team.BLUE]


def score(state):
    bomb=Team.RED if state.readiness > state.config.bomb_threshold else Team.BLUE
    counts={Team.RED:0,Team.BLUE:0}
    for pid in state.seats:
        team=state.committee_votes.get(pid)
        if team in counts: counts[team]+=1
    if counts[Team.RED]==counts[Team.BLUE]: committee=state.config.tie_winner
    else: committee=Team.RED if counts[Team.RED]>counts[Team.BLUE] else Team.BLUE
    rw,bw=final_tally(state)
    if rw==bw: final=state.config.tie_winner
    else: final=Team.RED if rw>bw else Team.BLUE
    winner=Team.RED if sum(e==Team.RED for e in (bomb,committee,final))>=2 else Team.BLUE
    return Result(bomb,committee,final,winner,rw,bw)

def end_open_floor(self,host):
    if self.state.phase not in (Phase.OPEN_FLOOR,Phase.BETWEEN_PHASES,Phase.EXTRAORDINARY_WINDOW,Phase.INVESTIGATION): raise RuleError("Floor is not open")
    if self.state.seat_votes and self.state.seat_votes[-1].stage != "DONE": raise RuleError("Finish the committee election first")
    if self.state.pending_blackmail or self.state.pending_coalitions or self.state.pending_extraordinary: raise RuleError("Resolve pending card decisions first")
    self._append("floor_ended",host,{})


def open_final_vote(self,host):
    if self.state.phase!=Phase.FINAL_PREPARING: raise RuleError("Final vote preparation is not open")
    if self.state.seat_votes and self.state.seat_votes[-1].stage != "DONE":
        raise RuleError("Finish the extraordinary election first")
    if self.state.pending_extraordinary or self.state.pending_coalitions:
        raise RuleError("Resolve pending card decisions first")
    if any(item["contest"]=="final" for item in self.state.pending_blackmail.values()):
        raise RuleError("Resolve the pending Blackmail Dossier first")
    self._append("final_opened",host,{})

def cast_final_vote(self,voter,team):
    if self.state.phase!=Phase.FINAL_VOTE: raise RuleError("Final vote not open")
    if voter not in self.state.players: raise RuleError("Unknown player")
    if not isinstance(team,Team): team=Team(team)
    self._append("final_ballot",voter,{"team":team.value})

def close_final_vote(self,host):
    if self.state.phase!=Phase.FINAL_VOTE: raise RuleError("Final vote not open")
    if len(self.state.seats)==3 and any(pid not in self.state.committee_votes for pid in self.state.seats):
        raise RuleError("All seated Politicians must cast their committee votes")
    self._append("final_closed",host,{})
    return self.state.result

def floor_ended(state,ev):
    if state.phase not in (Phase.OPEN_FLOOR,Phase.BETWEEN_PHASES,Phase.EXTRAORDINARY_WINDOW,Phase.INVESTIGATION): raise InvalidEvent
    for o in state.offers.values():
        if o.status=="PENDING":
            o.status="CANCELLED"; state.players[o.sender].influence+=o.amount
    for at in state.attempts.values():
        if at.status in ("PENDING","PREPARING","SELECTED","ACTIVE"):
            at.status="DONE"; at.outcome=Outcome.FAILURE
    state.phase=Phase.FINAL_PREPARING
register("floor_ended",floor_ended)
def final_opened(state,ev):
    if state.phase!=Phase.FINAL_PREPARING: raise InvalidEvent
    for offer in state.offers.values():
        if offer.status == "PENDING":
            offer.status = "CANCELLED"
            state.players[offer.sender].influence += offer.amount
    state.final_weights={pid:1+p.influence for pid,p in state.players.items()}
    state.phase=Phase.FINAL_VOTE
register("final_opened",final_opened)
def final_ballot(state,ev):
    if state.phase!=Phase.FINAL_VOTE: raise InvalidEvent
    if ev.actor not in state.players: raise InvalidEvent
    state.final_votes[ev.actor]=Team(ev.data["team"])
register("final_ballot",final_ballot)
def final_closed(state,ev):
    if state.phase!=Phase.FINAL_VOTE: raise InvalidEvent
    state.result=score(state); state.phase=Phase.FINISHED
register("final_closed",final_closed)
