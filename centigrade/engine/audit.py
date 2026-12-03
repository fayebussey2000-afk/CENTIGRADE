from .types import *
from .events import register

def set_role(state,ev):
    p=state.players.get(ev.data["id"])
    if not p: raise InvalidEvent
    p.role=Role(ev.data["role"])
register("set_role",set_role)
def set_team(state,ev):
    p=state.players.get(ev.data["id"])
    if not p: raise InvalidEvent
    p.team=Team(ev.data["team"])
register("set_team",set_team)

def void_attempt(self,host,attempt_id):
    at=self.state.attempts.get(attempt_id)
    if not at: raise RuleError("Unknown attempt")
    for ev in self.events:
        if ev.type=="attempt_finished" and ev.data.get("attempt_id")==attempt_id:
            ev.voided=True
    self._append("attempt_cancelled",host,{"attempt_id":attempt_id})

def player_log(state_or_game,pid):
    g=state_or_game if hasattr(state_or_game,"events") else None
    if not g: return []
    out=[]
    for ev in g.events:
        if ev.actor==pid or ev.data.get("recipient")==pid:
            out.append({"id":ev.id,"type":ev.type,"actor":ev.actor,"data":ev.data,"voided":ev.voided})
    return out

def bomb_log(game):
    out=[]
    for ev in game.events:
        if ev.type=="attempt_finished":
            aid=ev.data["attempt_id"]
            at=next((x for x in game.state.attempts.values() if x.id==aid),None)
            out.append({"attempt_id":aid,"pair":[at.a,at.b] if at else None,"goal":at.goal.value if at else None,"minigame":at.minigame if at else None,"outcome":ev.data["outcome"],"voided":ev.voided})
    return out

def election_view(game,seat):
    if seat>=len(game.state.seat_votes): return {"ballots":[],"influence":[],"tally":{}}
    v=game.state.seat_votes[seat]
    from .committee import tally
    weights = ({pid: 1 + player.influence for pid, player in game.state.players.items()}
               if v.stage == "BALLOT" else v.weights)
    return {"stage":v.stage,"extraordinary":v.extraordinary,"challenged_seat":v.challenged_seat,"platforms":dict(v.platforms),"withdrawn":list(v.withdrawn),"ballots":[{"voter":k,"candidate":c} for k,c in v.ballots.items()],"runoff_ballots":[{"voter":k,"candidate":c} for k,c in v.runoff_ballots.items()],"weights":dict(weights),"tally":tally(v, weights),"winner":v.winner,"base_totals":dict(v.base_totals),"final_totals":dict(v.final_totals)}

def host_log(game):
    return [{"id":ev.id,"type":ev.type,"actor":ev.actor,"data":ev.data,"voided":ev.voided,"skipped":ev.id in game.state.skipped} for ev in game.events]
