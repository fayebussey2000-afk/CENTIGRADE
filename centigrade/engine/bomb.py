from .types import *
from .events import register
from centigrade.minigames import REGISTRY

def _open(a): return a.status in ("PENDING","ACTIVE")
def start_attempt(self, initiator, partner, goal):
    if self.state.phase != Phase.OPEN_FLOOR: raise RuleError("Attempts not open")
    a=self.state.players.get(initiator); b=self.state.players.get(partner)
    if not a or not b: raise RuleError("Unknown player")
    if a.role != Role.ENGINEER or b.role != Role.ENGINEER: raise RuleError("Both must be engineers")
    if initiator==partner: raise RuleError("Choose a partner")
    if any(at.status in ("PENDING","ACTIVE") and initiator in (at.a,at.b) for at in self.state.attempts.values()): raise RuleError("Engineer already has an open attempt")
    if any(at.status in ("PENDING","ACTIVE") and partner in (at.a,at.b) for at in self.state.attempts.values()): raise RuleError("Partner already has an open attempt")
    count=sum(1 for at in self.state.attempts.values() if at.a==initiator or at.b==initiator)
    if self.config.attempt_limit is not None and count >= self.config.attempt_limit: raise RuleError("Attempt limit reached")
    now=self.clock(); recent=[at.started_at for at in self.state.attempts.values() if at.a==initiator or at.b==initiator]
    if recent and now-max(recent)<self.config.attempt_cooldown_s: raise RuleError("Attempt cooldown")
    if not isinstance(goal,Goal): goal=Goal(goal)
    name=self.rng.choice(sorted(REGISTRY))
    game=REGISTRY[name]; rnd=game.new_round(self.rng)
    eid=len(self.events)+1
    self._append("attempt_started",initiator,{"attempt_id":eid,"partner":partner,"goal":goal.value,"minigame":name,"round":rnd})
    return eid

def accept_attempt(self, partner, attempt_id):
    at=self.state.attempts.get(attempt_id)
    if not at or at.status != "PENDING" or at.b != partner: raise RuleError("Cannot accept attempt")
    self._append("attempt_accepted",partner,{"attempt_id":attempt_id})

def finish_attempt(self, attempt_id, success):
    at=self.state.attempts.get(attempt_id)
    if not at or at.status not in ("PENDING","ACTIVE"):
        raise RuleError("Attempt not open")
    self._append("attempt_finished", "host1", {"attempt_id":attempt_id,"outcome":"success" if success else "failure"})

def tick(self, now=None):
    now=self.clock() if now is None else now
    for at in list(self.state.attempts.values()):
        if at.status in ("PENDING","ACTIVE") and now-at.started_at >= self.config.attempt_timeout_s:
            self._append("attempt_timeout", "system", {"attempt_id":at.id})

def submit_attempt(self, attempt_id, player_id, payload):
    at=self.state.attempts.get(attempt_id)
    if not at or at.status != "ACTIVE": raise RuleError("Attempt not active")
    slot="a" if at.a==player_id else "b" if at.b==player_id else None
    if not slot: raise RuleError("Not in attempt")
    game=REGISTRY.get(at.minigame)
    if not game: raise RuleError("Unknown minigame")
    resolved=game.submit(at.round,slot,payload)
    self._append("attempt_submission",player_id,{"attempt_id":attempt_id,"payload":payload,"slot":slot})
    if resolved is not None:
        self.finish_attempt(attempt_id,resolved)

def attempt_started(state,ev):
    if state.phase != Phase.OPEN_FLOOR: raise InvalidEvent
    d=ev.data; aid=d["attempt_id"]
    if aid in state.attempts: raise InvalidEvent
    state.attempts[aid]=Attempt(aid,ev.actor,d["partner"],Goal(d["goal"]),d["minigame"],"PENDING",None,ev.ts,d.get("round",{}))
register("attempt_started",attempt_started)
def attempt_accepted(state,ev):
    aid=ev.data["attempt_id"]; at=state.attempts.get(aid)
    if not at or at.status!="PENDING" or at.b!=ev.actor: raise InvalidEvent
    at.status="ACTIVE"
register("attempt_accepted",attempt_accepted)
def attempt_submission(state,ev):
    aid=ev.data["attempt_id"]; at=state.attempts.get(aid)
    if not at or at.status!="ACTIVE": raise InvalidEvent
    game=REGISTRY.get(at.minigame)
    if not game: raise InvalidEvent
    game.submit(at.round,ev.data["slot"],ev.data["payload"])
register("attempt_submission",attempt_submission)
def attempt_finished(state,ev):
    aid=ev.data["attempt_id"]; at=state.attempts.get(aid)
    if not at or at.status not in ("PENDING","ACTIVE"): raise InvalidEvent
    outcome=Outcome(ev.data["outcome"])
    at.status="DONE"; at.outcome=outcome
    if outcome==Outcome.SUCCESS:
        state.readiness += state.config.bomb_step if at.goal==Goal.READY else -state.config.bomb_step
    else:
        state.readiness += -state.config.bomb_step if at.goal==Goal.READY else state.config.bomb_step
register(["attempt_finished","attempt_timeout","attempt_cancelled"],lambda state,ev: resolve_attempt(state,ev))
def resolve_attempt(state,ev):
    aid=ev.data["attempt_id"]; at=state.attempts.get(aid)
    if not at or at.status not in ("PENDING","ACTIVE"): raise InvalidEvent
    at.status="DONE"; at.outcome=Outcome.FAILURE
    # Timeout/cancel has no readiness change except regular finish. Cancel explicitly handled audit.
    if ev.type=="attempt_finished":
        at.outcome=Outcome(ev.data["outcome"])
        if at.outcome==Outcome.SUCCESS:
            state.readiness += state.config.bomb_step if at.goal==Goal.READY else -state.config.bomb_step
        else:
            state.readiness += -state.config.bomb_step if at.goal==Goal.READY else state.config.bomb_step
register("attempt_timeout",resolve_attempt)
