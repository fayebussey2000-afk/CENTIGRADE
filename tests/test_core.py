import pytest
from tests.helpers import make_started_game, FakeClock, HOST
from centigrade.engine.types import *
from centigrade.engine.config import Config
from centigrade.minigames import REGISTRY

def test_influence_and_bomb():
 g=make_started_game([(Role.ARISTOCRAT,Team.RED),(Role.ENGINEER,Team.BLUE),(Role.ENGINEER,Team.RED)])
 oid=g.offer_influence('p1','p2',3); assert g.state.players['p1'].influence==2
 g.accept_offer('p2',oid); assert g.state.players['p2'].influence==3
 aid=g.start_attempt('p2','p3',Goal.READY); g.accept_attempt('p3',aid)
 before=g.state.readiness; g.finish_attempt(aid,True); assert g.state.readiness==before+g.config.bomb_step

def test_timeout():
 c=FakeClock(); g=make_started_game([(Role.ENGINEER,Team.RED),(Role.ENGINEER,Team.BLUE)],clock=c)
 aid=g.start_attempt('p1','p2',Goal.READY); g.accept_attempt('p2',aid)
 c.advance(301); g.tick(); assert g.state.attempts[aid].outcome==Outcome.FAILURE

def test_committee_and_finale():
 g=make_started_game([(Role.POLITICIAN,Team.RED),(Role.POLITICIAN,Team.BLUE),(Role.ARISTOCRAT,Team.RED),(Role.ENGINEER,Team.BLUE)])
 g.offer_influence('p3','p3',1) if False else None
 g.open_seat_vote(HOST); g.cast_vote('p4','p1'); g.cast_influence('p3','p1',5)
 assert g.state.players['p3'].influence==0
 w=g.close_seat_vote(HOST); assert w=='p1' and g.state.seats==['p1']
 g.end_open_floor(HOST); assert g.state.phase==Phase.FINAL_VOTE
 g.cast_final_vote('p1',Team.RED); g.cast_final_vote('p2',Team.BLUE); g.cast_final_vote('p3',Team.RED); g.cast_final_vote('p4',Team.BLUE)
 r=g.close_final_vote(HOST); assert r is not None

def test_minigames():
 for name,game in REGISTRY.items():
  rnd=game.new_round(__import__('random').Random(1)); views=game.views(rnd)
  assert 'a' in views and 'b' in views

def test_sim():
 from centigrade.sim.runner import run_game
 from centigrade.sim.params import SimParams
 p=SimParams(players=10,seed=42)
 assert run_game(p)==run_game(p)
