import random
from dataclasses import dataclass
from centigrade.engine.game import Game
from centigrade.engine.types import *
from centigrade.engine.config import Config
from centigrade.engine.finale import score
from .params import SimParams

@dataclass
class SimOutcome:
    result: Result
    readiness: float
    seats: list

@dataclass
class Summary:
    winner_rate: dict
    elector_rates: dict

def run_game(p: SimParams):
    rng=random.Random(p.seed)
    cfg=Config(committee_seats=p.seats,**p.config_overrides)
    g=Game(cfg,rng=rng)
    for i in range(p.players): g.add_player("host1",f"Player{i+1}")
    g.lock_roster("host1"); g.begin_game("host1")
    roles=[]
    for i in range(p.players):
        x=rng.random()
        role=Role.ENGINEER if x<p.engineer_fraction else Role.POLITICIAN if x<p.engineer_fraction+p.politician_fraction else Role.ARISTOCRAT
        team=Team.RED if rng.random()<p.red_fraction else Team.BLUE
        roles.append((role,team)); g.choose(f"p{i+1}",role,team)
    g.close_selection("host1")
    engineers=[pid for pid,p in g.state.players.items() if p.role==Role.ENGINEER]
    for _ in range(p.attempts_per_engineer):
        for i,a in enumerate(engineers):
            if i+1>=len(engineers): break
            b=engineers[i+1]
            if any(at.status in ("PENDING","ACTIVE") and (a in (at.a,at.b) or b in (at.a,at.b)) for at in g.state.attempts.values()): continue
            if cfg.attempt_limit is not None and any(
                sum(pid in (at.a, at.b) for at in g.state.attempts.values()) >= cfg.attempt_limit
                for pid in (a, b)
            ): continue
            goal=Goal.READY if rng.random()<.5 else Goal.NOT_READY
            aid=g.start_attempt(a,b,goal); g.accept_attempt(b,aid)
            g.lock_funding(a,aid); g.begin_attempt(a,aid); g.begin_attempt(b,aid)
            success=rng.random()<p.trustworthiness
            if g.state.players[a].team!=g.state.players[b].team: success=rng.random()<p.trustworthiness
            g.finish_attempt(aid,success)
    politicians=[pid for pid,p in g.state.players.items() if p.role==Role.POLITICIAN]
    for _ in range(cfg.committee_seats):
        if g.state.phase==Phase.BETWEEN_PHASES: g.begin_next_phase("host1")
        eligible=[pid for pid in politicians if pid not in g.state.seats]
        if not eligible or p.players < 2: break
        g.open_seat_vote("host1")
        for candidate in eligible:
            endorsers=[pid for pid in g.state.players if pid!=candidate]
            g.nominate(candidate,rng.choice(endorsers))
        g.begin_seat_vote("host1")
        for pid in g.state.players:
            rng_candidate=rng.choice(eligible); g.cast_vote(pid,rng_candidate)
        if g.close_seat_vote("host1") is None:
            tied=g.state.seat_votes[-1].runoff_candidates
            for pid,player in g.state.players.items():
                if player.role==Role.POLITICIAN: g.cast_vote(pid,rng.choice(tied))
            g.close_seat_vote("host1")
    if g.state.phase != Phase.FINAL_PREPARING:
        g.end_open_floor("host1")
    g.open_final_vote("host1")
    for pid in g.state.seats:
        g.cast_committee_vote(pid,Team.RED if rng.random()<p.red_fraction else Team.BLUE)
    for pid in g.state.players:
        team=Team.RED if p.red_fraction >= 1.0 or rng.random()<.5 else Team.BLUE
        g.cast_final_vote(pid,team)
    result=g.close_final_vote("host1")
    return SimOutcome(result,g.state.readiness,list(g.state.seats))

def run_many(p,n):
    wins={Team.RED:0,Team.BLUE:0}; electors={Team.RED:0,Team.BLUE:0}
    for i in range(n):
        q=SimParams(**{**p.__dict__,"seed":p.seed+i})
        o=run_game(q); wins[o.result.winner]+=1
    return Summary({k:v/n for k,v in wins.items()},{})
