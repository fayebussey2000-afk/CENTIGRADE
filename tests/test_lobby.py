import pytest
from centigrade.engine.game import Game
from centigrade.engine.types import *
from centigrade.engine.events import reduce
from tests.helpers import make_started_game, HOST

def test_roster_locks_before_begin():
 g=Game(); g.add_player(HOST,'Ann'); g.lock_roster(HOST)
 with pytest.raises(RuleError): g.add_player(HOST,'Bob')
def test_picks_editable_until_selection_closed():
 g=Game(); pid=g.add_player(HOST,'Ann'); g.lock_roster(HOST); g.begin_game(HOST)
 g.choose(pid,Role.ENGINEER,Team.RED); g.choose(pid,Role.POLITICIAN,Team.BLUE)
 assert g.state.players[pid].role==Role.POLITICIAN
 g.close_selection(HOST)
 with pytest.raises(RuleError): g.choose(pid,Role.ENGINEER,Team.RED)
def test_no_caps():
 g=make_started_game([(Role.ARISTOCRAT,Team.RED)]*20); assert g.state.phase==Phase.OPEN_FLOOR
def test_start_readiness():
 g=make_started_game([(Role.ENGINEER,Team.RED)]*6+[(Role.ENGINEER,Team.BLUE)]*4)
 assert g.state.readiness==-10.0
 g=make_started_game([(Role.ENGINEER,Team.RED)]*3+[(Role.ENGINEER,Team.BLUE)]*5)
 assert g.state.readiness==10.0
 g=make_started_game([(Role.ENGINEER,Team.RED)]*4+[(Role.ARISTOCRAT,Team.RED)]*3
                     +[(Role.ENGINEER,Team.BLUE)]*2+[(Role.ARISTOCRAT,Team.BLUE)])
 assert g.state.readiness==-16.0
 g=make_started_game([(Role.POLITICIAN,Team.RED)]*2+[(Role.ENGINEER,Team.RED)]
                     +[(Role.ENGINEER,Team.BLUE)]*2)
 assert g.state.readiness==0.0
 g=make_started_game([(Role.ENGINEER,Team.RED)]*2+[(Role.ENGINEER,Team.BLUE)]*2)
 assert g.state.readiness==0.0
def test_replay():
 g=make_started_game([(Role.ENGINEER,Team.RED)]*2)
 assert reduce(g.config,g.events).players==g.state.players
