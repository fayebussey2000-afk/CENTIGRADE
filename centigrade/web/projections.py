from centigrade.engine.types import Phase
from centigrade.engine.cards import CATALOG

def platform_view(state, vote):
    return [{"id":candidate,"name":state.players[candidate].name,
             "platform":[{**pledge,"recipient_name":state.players[pledge["recipient"]].name} for pledge in promises],
             "withdrawn":candidate in vote.withdrawn,
             "incumbent":vote.extraordinary and candidate==vote.holder,
             "confirmed":vote.stage=="DONE" and ((candidate==vote.winner and
                 (not vote.extraordinary or candidate==vote.challenger)) or any(
                 effect["code"]=="P04" and effect["actor"]==vote.winner and
                 effect["withdrawn"]==candidate for effect in vote.effects))}
            for candidate,promises in vote.platforms.items()]

def public_view(game):
    s=game.state
    seats=[{"name":s.players[pid].name,"role":s.players[pid].role.value if s.players[pid].role else None} for pid in s.seats]
    attempts=[a for a in s.attempts.values()]
    latest=None
    if attempts:
        a=attempts[-1]
        names=[s.players[a.a].name,s.players[a.b].name]
        revealed=[{"card":"Crossed Wires","player":s.players[effect["actor"]].name} for effect in a.effects if effect["code"]=="E08"] if a.status=="DONE" and not a.voided else []
        outcome=("cancelled" if a.voided else a.outcome.value if a.outcome else None) if a.status=="DONE" else None
        latest={"names":names,"status":a.status,"outcome":outcome,"revealed_cards":revealed}
    elections=[{"seat":v.seat,"stage":v.stage,"extraordinary":v.extraordinary,"challenged_seat":v.challenged_seat,"platforms":platform_view(s,v),"winner":s.players[v.winner].name if v.winner else None,"totals":{s.players[c].name:n for c,n in v.final_totals.items()} if v.stage=="DONE" else None} for v in s.seat_votes]
    result={"bomb":s.result.bomb.value,"committee":s.result.committee.value,"final":s.result.final.value,"winner":s.result.winner.value,"red_weight":s.result.red_weight,"blue_weight":s.result.blue_weight} if s.result else None
    return {"phase":s.phase.value,"working_phase":s.working_phase,"joined_players":len(s.players),"readiness":s.readiness,"seats":seats,"elections":elections,"latest_attempt":latest,"result":result}

def player_view(game,pid):
    s=game.state; me=s.players.get(pid)
    offers=[{"id":o.id,"sender":o.sender,"recipient":o.recipient,"amount":o.amount,"status":o.status} for o in s.offers.values() if o.sender==pid or o.recipient==pid]
    cards=[{"id":c.id,"code":c.code,"name":CATALOG[c.code].name,"tier":CATALOG[c.code].tier,"window":CATALOG[c.code].window,"text":CATALOG[c.code].text} for c in s.cards.values() if c.owner==pid and not c.spent]
    card_choices=[{"id":c["id"],"source":c["source"],"options":[{"code":code,"name":CATALOG[code].name,"text":CATALOG[code].text} for code in c["options"]]} for c in s.card_choices.values() if c["owner"]==pid and c["chosen"] is None]
    open_attempts=[{"id":a.id,"a":s.players[a.a].name,"b":s.players[a.b].name,"a_id":a.a,"b_id":a.b,"status":a.status} for a in s.attempts.values() if a.status in ("PREPARING","SELECTED")]
    blackmail=[{"id":key} for key,item in s.pending_blackmail.items() if item["target"]==pid]
    coalitions=[{"id":key,"owner":s.players[item["owner"]].name} for key,item in s.pending_coalitions.items() if item["target"]==pid]
    extraordinary_requests=[{"id":key,"owner":s.players[item["owner"]].name,"seat":item["seat"]} for key,item in s.pending_extraordinary.items() if item["target"]==pid]
    audits=[{"seat":int(play["contest"].split(":")[1]),"totals":s.seat_votes[int(play["contest"].split(":")[1])].base_totals} for play in s.card_plays if play["actor"]==pid and play["code"]=="P03"]
    intel=[]
    for play in s.card_plays:
        if play["actor"]!=pid or play["code"]!="A01": continue
        recipient=play["args"]["recipient"]
        intel.append({"recipient":s.players[recipient].name,"givers":[s.players[giver].name for giver in play["args"]["intel"]]})
    roster=[{"id":p.id,"name":p.name,"role":p.role.value if p.role else None} for p in s.players.values()]
    attempt=None
    for a in s.attempts.values():
        if pid in (a.a,a.b) and a.status in ("PENDING","PREPARING","SELECTED","ACTIVE"):
            partner_id = a.b if pid == a.a else a.a
            attempt={
                "id":a.id,
                "partner":s.players[partner_id].name,
                "goal":a.goal.value,
                "status":a.status,
                "minigame":a.minigame,
                "difficulty":a.difficulty,
                "funding":sum(a.funding.values()),
                "funding_available":max(0,me.influence-me.funding_committed) if me else 0,
                "funding_limit":game.config.funding_limit,
                "deadline":a.active_at+a.time_limit if a.active_at is not None else None,
                "can_accept":pid==a.b and a.status=="PENDING",
                "can_cancel":a.status=="PENDING",
                "ready":pid in a.ready,
                "partner_ready":partner_id in a.ready,
            }
            if a.status=="ACTIVE": attempt["round_view"]=__import__('centigrade.minigames',fromlist=['REGISTRY']).REGISTRY[a.minigame].views(a.round).get("a" if a.a==pid else "b",{})
    ballot=None
    if s.seat_votes and s.seat_votes[-1].stage != "DONE":
        vote=s.seat_votes[-1]
        candidates=[p for p in vote.platforms if p not in vote.withdrawn] if vote.stage!="RUNOFF" else vote.runoff_candidates
        ballot={"seat":vote.seat,"stage":vote.stage,"extraordinary":vote.extraordinary,"challenged_seat":vote.challenged_seat,"my_vote":(vote.runoff_ballots if vote.stage=="RUNOFF" else vote.ballots).get(pid),"my_weight":1 if vote.stage=="RUNOFF" and me and me.role and me.role.value=="politician" else (1+me.influence if me else None) if vote.stage=="BALLOT" else vote.weights.get(pid) if vote.stage=="LOCKED" else None,"my_platform":vote.platforms.get(pid),"eligible_to_nominate":me.role.value=="politician" and pid not in s.seats and (not vote.extraordinary or pid==vote.challenger) if me and me.role else False,"candidates":[entry for entry in platform_view(s,vote) if entry["id"] in candidates]}
    final_bonus=sum(6 for effect in s.final_effects if effect["code"]=="A09" and effect["recipient"]==pid)+sum(3 for effect in s.final_effects if effect["code"]=="PLATFORM_VOTES" and effect["recipient"]==pid)+sum(effect["recipients"].get(pid,0) for effect in s.final_effects if effect["code"]=="P08")
    return {"phase":s.phase.value,"working_phase":s.working_phase,"me":{"id":pid,"name":me.name if me else None,"role":me.role.value if me and me.role else None,"team":me.team.value if me and me.team else None,"influence":me.influence if me else 0,"transferable_influence":max(0,me.influence-me.funding_committed-me.locked_influence+me.funding_locked_overlap) if me else 0},"cards":cards,"card_choices":card_choices,"blackmail":blackmail,"coalitions":coalitions,"extraordinary_requests":extraordinary_requests,"audits":audits,"intel":intel,"open_attempts":open_attempts,"seats":list(s.seats),"last_election":{"seat":s.seat_votes[-1].seat,"stage":s.seat_votes[-1].stage} if s.seat_votes else None,"offers":offers,"roster":roster,"attempt":attempt,"ballot":ballot,"committee_member":pid in s.seats,"my_committee_vote":s.committee_votes[pid].value if pid in s.committee_votes else None,"final_vote_open":s.phase==Phase.FINAL_VOTE,"my_final_vote":s.final_votes[pid].value if pid in s.final_votes else None,"my_final_weight":s.final_weights.get(pid,0)+final_bonus if s.phase==Phase.FINAL_VOTE else None,"result":public_view(game)["result"]}

def host_view(game):
    s=game.state
    players=[{"id":p.id,"name":p.name,"role":p.role.value if p.role else None,"team":p.team.value if p.team else None,"influence":p.influence,"funding_committed":p.funding_committed,"locked_influence":p.locked_influence,"seat":p.id in s.seats} for p in s.players.values()]
    return {
        "phase":s.phase.value,"working_phase":s.working_phase,
        "readiness":s.readiness,"committee_seats":game.config.committee_seats,
        "players":players,"seats":list(s.seats),
        "cards":[{"id":c.id,"owner":c.owner,"code":c.code,"spent":c.spent} for c in s.cards.values()],
        "card_plays":[{"actor":p["actor"],"code":p["code"],"contest":p["contest"],"args":p["args"],"event_id":p["event_id"]} for p in s.card_plays],
        "pending_decisions":{"blackmail":len(s.pending_blackmail),"coalition":len(s.pending_coalitions),"extraordinary":len(s.pending_extraordinary)},
        "attempts":[{"id":a.id,"a":a.a,"b":a.b,"goal":a.goal.value,"status":a.status,"outcome":a.outcome.value if a.outcome else None,"minigame":a.minigame,"movement":a.movement,"difficulty":a.difficulty,"funding":sum(a.funding.values())} for a in s.attempts.values()],
        "offers":[{"id":o.id,"sender":o.sender,"recipient":o.recipient,"amount":o.amount,"status":o.status} for o in s.offers.values()],
        "seat_votes":[__import__('centigrade.engine.audit',fromlist=['election_view']).election_view(game,i) for i in range(len(s.seat_votes))],
        "committee_votes":{k:v.value for k,v in s.committee_votes.items()},
        "final_votes":{k:v.value for k,v in s.final_votes.items()},
        "result":s.result.__dict__ if s.result else None,
        "public":public_view(game),
    }
