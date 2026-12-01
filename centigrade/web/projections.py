from centigrade.engine.types import Phase

def public_view(game):
    s=game.state
    seats=[{"name":s.players[pid].name,"role":s.players[pid].role.value if s.players[pid].role else None} for pid in s.seats]
    attempts=[a for a in s.attempts.values()]
    latest=None
    if attempts:
        a=attempts[-1]
        names=[s.players[a.a].name,s.players[a.b].name] if getattr(game.config,"name_the_pair",False) else None
        latest={"names":names,"status":a.status,"outcome":a.outcome.value if a.outcome else None}
    return {"phase":s.phase.value,"readiness":s.readiness,"seats":seats,"latest_attempt":latest}

def player_view(game,pid):
    s=game.state; me=s.players.get(pid)
    offers=[{"id":o.id,"sender":o.sender,"recipient":o.recipient,"amount":o.amount,"status":o.status} for o in s.offers.values() if o.sender==pid or o.recipient==pid]
    roster=[{"id":p.id,"name":p.name,"role":p.role.value if p.role else None} for p in s.players.values()]
    attempt=None
    for a in s.attempts.values():
        if pid in (a.a,a.b) and a.status in ("PENDING","ACTIVE"):
            attempt={"id":a.id,"partner":s.players[a.b].name if pid==a.a else s.players[a.a].name,"goal":a.goal.value,"status":a.status,"minigame":a.minigame,"can_accept":pid==a.b and a.status=="PENDING"}
            if a.status=="ACTIVE": attempt["round_view"]=__import__('centigrade.minigames',fromlist=['REGISTRY']).REGISTRY[a.minigame].views(a.round).get("a" if a.a==pid else "b",{})
    ballot=None
    if s.seat_votes and s.seat_votes[-1].open:
        vote=s.seat_votes[-1]
        ballot={"seat":vote.seat,"my_vote":vote.ballots.get(pid),"candidates":[{"id":p,"name":s.players[p].name} for p in s.players if s.players[p].role and s.players[p].role.value=="politician" and p not in s.seats]}
    return {"phase":s.phase.value,"me":{"id":pid,"name":me.name if me else None,"role":me.role.value if me and me.role else None,"team":me.team.value if me and me.team else None,"influence":me.influence if me else 0,"backing":me.backing if me else 0},"offers":offers,"roster":roster,"attempt":attempt,"ballot":ballot,"final_vote_open":s.phase==Phase.FINAL_VOTE,"my_final_vote":s.final_votes[pid].value if pid in s.final_votes else None}

def host_view(game):
    s=game.state
    players=[{"id":p.id,"name":p.name,"role":p.role.value if p.role else None,"team":p.team.value if p.team else None,"influence":p.influence,"backing":p.backing,"seat":p.id in s.seats} for p in s.players.values()]
    return {"phase":s.phase.value,"readiness":s.readiness,"committee_seats":game.config.committee_seats,"players":players,"seats":list(s.seats),"attempts":[{"id":a.id,"a":a.a,"b":a.b,"goal":a.goal.value,"status":a.status,"outcome":a.outcome.value if a.outcome else None,"minigame":a.minigame} for a in s.attempts.values()],"offers":[{"id":o.id,"sender":o.sender,"recipient":o.recipient,"amount":o.amount,"status":o.status} for o in s.offers.values()],"seat_votes":[__import__('centigrade.engine.audit',fromlist=['election_view']).election_view(game,i) for i in range(len(s.seat_votes))],"final_votes":{k:v.value for k,v in s.final_votes.items()},"result":s.result.__dict__ if s.result else None,"public":public_view(game)}
