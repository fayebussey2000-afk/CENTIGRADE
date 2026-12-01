import time, random
from dataclasses import replace
from .config import Config
from .types import *
from .events import reduce, register
from .types import Event

class Game:
    def __init__(self, config=None, rng=None, clock=None):
        self.config = config or Config()
        self.rng = rng or random.Random()
        self.clock = clock or time.time
        self.events = []
        self._state = reduce(self.config, self.events)

    @property
    def state(self):
        return self._state

    def _append(self, typ, actor, data=None):
        eid = len(self.events) + 1
        ev = Event(eid, typ, actor, data or {}, self.clock(), False)
        self.events.append(ev)
        trial = reduce(self.config, self.events)
        # Only append commands should be valid; callers validate first.
        self._state = trial
        return eid

    def void(self, host, event_id):
        if host not in (None,) and event_id:
            pass
        for ev in self.events:
            if ev.id == event_id:
                ev.voided = True
        self._state = reduce(self.config, self.events)

    def void_event(self, host, event_id):
        self.void(host, event_id)

    def add_player(self, host, name):
        if self.state.phase not in (Phase.LOBBY,): raise RuleError("Roster is not open")
        name = name.strip()
        if not name: raise RuleError("Name required")
        if any(p.name.lower() == name.lower() for p in self.state.players.values()): raise RuleError("Name taken")
        pid = f"p{len(self.state.players)+1}"
        self._append("player_added", host, {"id": pid, "name": name})
        return pid

    def lock_roster(self, host):
        if self.state.phase != Phase.LOBBY: raise RuleError("Roster already locked")
        self._append("roster_locked", host, {})

    def begin_game(self, host):
        if self.state.phase != Phase.LOCKED: raise RuleError("Lock the roster first")
        self._append("game_started", host, {})

    def choose(self, player_id, role, team):
        if self.state.phase != Phase.SELECTION: raise RuleError("Not in selection")
        if player_id not in self.state.players: raise RuleError("Unknown player")
        if not isinstance(role, Role): role = Role(role)
        if not isinstance(team, Team): team = Team(team)
        self._append("pick", player_id, {"role": role.value, "team": team.value})

    def close_selection(self, host):
        if self.state.phase != Phase.SELECTION: raise RuleError("Not in selection")
        red = sum(p.team == Team.RED for p in self.state.players.values() if p.team)
        blue = sum(p.team == Team.BLUE for p in self.state.players.values() if p.team)
        readiness = -self.config.bomb_start_factor * (red-blue)
        self._append("selection_closed", host, {"readiness": readiness})

    def set_role(self, host, pid, role):
        if pid not in self.state.players: raise RuleError("Unknown player")
        self._append("set_role", host, {"id": pid, "role": Role(role).value})

    def set_team(self, host, pid, team):
        if pid not in self.state.players: raise RuleError("Unknown player")
        self._append("set_team", host, {"id": pid, "team": Team(team).value})

# Lobby handlers

def player_added(state, ev):
    d=ev.data
    if d["id"] in state.players: raise InvalidEvent
    state.players[d["id"]] = Player(d["id"], d["name"])
register("player_added", player_added)
def roster_locked(state, ev):
    if state.phase != Phase.LOBBY: raise InvalidEvent
    state.phase = Phase.LOCKED
register("roster_locked", roster_locked)
def game_started(state, ev):
    if state.phase != Phase.LOCKED: raise InvalidEvent
    state.phase = Phase.SELECTION
register("game_started", game_started)
def pick(state, ev):
    if state.phase != Phase.SELECTION: raise InvalidEvent
    p=state.players.get(ev.actor)
    if not p: raise InvalidEvent
    p.role=Role(ev.data["role"]); p.team=Team(ev.data["team"]); p.claimed=True
register("pick", pick)
def selection_closed(state, ev):
    if state.phase != Phase.SELECTION: raise InvalidEvent
    state.phase=Phase.OPEN_FLOOR
    state.readiness=float(ev.data["readiness"])
    from .types import Role
    for p in state.players.values():
        if p.role == Role.ARISTOCRAT:
            p.influence += state.config.influence_per_aristocrat
register("selection_closed", selection_closed)

# Import domain handlers and expose their commands
from . import influence as _influence
from . import bomb as _bomb
from . import committee as _committee
from . import finale as _finale
from . import audit as _audit

# Delegate methods by attaching module functions
Game.offer_influence = _influence.offer_influence
Game.accept_offer = _influence.accept_offer
Game.decline_offer = _influence.decline_offer
Game.start_attempt = _bomb.start_attempt
Game.accept_attempt = _bomb.accept_attempt
Game.finish_attempt = _bomb.finish_attempt
Game.tick = _bomb.tick
Game.submit_attempt = _bomb.submit_attempt
Game.open_seat_vote = _committee.open_seat_vote
Game.cast_vote = _committee.cast_vote
Game.cast_influence = _committee.cast_influence
Game.close_seat_vote = _committee.close_seat_vote
Game.end_open_floor = _finale.end_open_floor
Game.cast_final_vote = _finale.cast_final_vote
Game.close_final_vote = _finale.close_final_vote
Game.result = lambda self: self.state.result
Game.void_attempt = _audit.void_attempt
