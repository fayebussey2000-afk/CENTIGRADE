"""Engineering attempts, their preparation windows, and device movement."""

from .events import register
from .types import Attempt, Goal, InvalidEvent, Outcome, Phase, Role, RuleError
from centigrade.minigames import REGISTRY


OPEN_STATUSES = ("PENDING", "PREPARING", "SELECTED", "ACTIVE")
ATTEMPT_IN_PROGRESS_MESSAGE = (
    "Another Engineer attempt is already in progress. "
    "Please wait for it to finish before starting a new one."
)


def _experience(state, pid):
    return sum(at.completed and not at.voided and pid in (at.a, at.b)
               for at in state.attempts.values())


def _difficulty(state, a, b):
    experience = _experience(state, a) + _experience(state, b)
    return 1 if experience <= 1 else 2 if experience <= 3 else 3


def _effective_effects(at):
    insulated = any(effect["code"] == "E03" for effect in at.effects)
    return [effect for effect in at.effects if not (
        insulated and effect["code"].startswith("E")
        and effect["actor"] not in (at.a, at.b)
    )]


def start_attempt(self, initiator, partner, goal):
    if self.state.phase != Phase.OPEN_FLOOR:
        raise RuleError("Attempts not open")
    a, b = self.state.players.get(initiator), self.state.players.get(partner)
    if not a or not b or a.role != Role.ENGINEER or b.role != Role.ENGINEER:
        raise RuleError("Both players must be Engineers")
    if initiator == partner:
        raise RuleError("Choose another Engineer")
    if any(at.status in OPEN_STATUSES and (initiator in (at.a, at.b) or partner in (at.a, at.b))
           for at in self.state.attempts.values()):
        raise RuleError("An Engineer already has an open attempt")
    if any(at.status in OPEN_STATUSES for at in self.state.attempts.values()):
        raise RuleError(ATTEMPT_IN_PROGRESS_MESSAGE)
    if self.config.attempt_limit is not None:
        for pid in (initiator, partner):
            count = sum(pid in (at.a, at.b) and not at.overtime and not at.voided
                        for at in self.state.attempts.values())
            if count >= self.config.attempt_limit:
                raise RuleError("Ordinary attempt limit reached")
    recent = [at.started_at for at in self.state.attempts.values()
              if not at.voided and (initiator in (at.a, at.b) or partner in (at.a, at.b))]
    if recent and self.clock() - max(recent) < self.config.attempt_cooldown_s:
        raise RuleError("Attempt cooldown")
    if not isinstance(goal, Goal):
        goal = Goal(goal)
    aid = len(self.events) + 1
    self._append("attempt_started", initiator, {"attempt_id": aid, "partner": partner, "goal": goal.value})
    return aid


def accept_attempt(self, partner, attempt_id):
    at = self.state.attempts.get(attempt_id)
    if not at or at.status != "PENDING" or at.b != partner:
        raise RuleError("Cannot accept attempt")
    self._append("attempt_accepted", partner, {"attempt_id": attempt_id})


def decline_attempt(self, player_id, attempt_id):
    at = self.state.attempts.get(attempt_id)
    if not at or at.status != "PENDING" or player_id not in (at.a, at.b):
        raise RuleError("Only an invited Engineer may decline or cancel a pending attempt")
    self._append("attempt_cancelled", player_id, {"attempt_id": attempt_id})


def commit_funding(self, player_id, attempt_id, amount):
    at = self.state.attempts.get(attempt_id)
    player = self.state.players.get(player_id)
    if not at or at.status != "PREPARING" or player_id not in (at.a, at.b):
        raise RuleError("Funding is only available before attempt lock-in")
    if not player or amount <= 0 or amount > player.influence - player.funding_committed:
        raise RuleError("Insufficient unused Influence")
    if sum(at.funding.values()) + amount > self.config.funding_limit:
        raise RuleError("Attempt funding limit reached")
    self._append("funding_committed", player_id, {"attempt_id": attempt_id, "amount": amount})


def lock_funding(self, player_id, attempt_id):
    at = self.state.attempts.get(attempt_id)
    if not at or at.status != "PREPARING" or player_id not in (at.a, at.b):
        raise RuleError("Attempt is not ready for lock-in")
    name = self.rng.choice(sorted(REGISTRY))
    difficulty = _difficulty(self.state, at.a, at.b)
    difficulty = max(1, difficulty - sum(effect["code"] == "E04" for effect in _effective_effects(at)))
    round_data = REGISTRY[name].new_round(self.rng, difficulty)
    self._append("attempt_locked", player_id, {
        "attempt_id": attempt_id, "minigame": name,
        "round": round_data, "difficulty": difficulty,
    })


def begin_attempt(self, player_id, attempt_id):
    at = self.state.attempts.get(attempt_id)
    if not at or at.status != "SELECTED" or player_id not in (at.a, at.b):
        raise RuleError("Attempt is not ready to begin")
    if player_id in at.ready:
        raise RuleError("You are already ready")
    self._append("attempt_ready", player_id, {"attempt_id": attempt_id})


def finish_attempt(self, attempt_id, success):
    at = self.state.attempts.get(attempt_id)
    if not at or at.status != "ACTIVE":
        raise RuleError("Attempt is not active")
    self._append("attempt_finished", "host1", {
        "attempt_id": attempt_id, "outcome": "success" if success else "failure"
    })


def tick(self, now=None):
    now = self.clock() if now is None else now
    for at in list(self.state.attempts.values()):
        if at.status == "ACTIVE" and at.active_at is not None and now - at.active_at >= at.time_limit:
            self._append("attempt_timeout", "system", {"attempt_id": at.id})


def submit_attempt(self, attempt_id, player_id, payload):
    at = self.state.attempts.get(attempt_id)
    if not at or at.status != "ACTIVE":
        raise RuleError("Attempt not active")
    slot = "a" if at.a == player_id else "b" if at.b == player_id else None
    if not slot:
        raise RuleError("Not in attempt")
    if self.clock() - at.active_at >= at.time_limit:
        self._append("attempt_timeout", "system", {"attempt_id": at.id})
        raise RuleError("Time expired")
    game = REGISTRY.get(at.minigame)
    if not game:
        raise RuleError("Unknown minigame")
    resolved = game.submit(at.round, slot, payload)
    self._append("attempt_submission", player_id, {
        "attempt_id": attempt_id, "payload": payload, "slot": slot,
    })
    if resolved is not None:
        self.finish_attempt(attempt_id, resolved)


def attempt_started(state, event):
    data = event.data
    if (state.phase != Phase.OPEN_FLOOR or data["attempt_id"] in state.attempts
            or any(at.status in OPEN_STATUSES for at in state.attempts.values())):
        raise InvalidEvent
    state.attempts[data["attempt_id"]] = Attempt(
        data["attempt_id"], event.actor, data["partner"], Goal(data["goal"]),
        "", "PENDING", None, event.ts,
    )


def attempt_accepted(state, event):
    at = state.attempts.get(event.data["attempt_id"])
    if not at or at.status != "PENDING" or at.b != event.actor:
        raise InvalidEvent
    at.status = "PREPARING"


def funding_committed(state, event):
    at = state.attempts.get(event.data["attempt_id"])
    player = state.players.get(event.actor)
    amount = event.data["amount"]
    if (not at or at.status != "PREPARING" or event.actor not in (at.a, at.b)
            or not player or amount <= 0
            or amount > player.influence - player.funding_committed
            or sum(at.funding.values()) + amount > state.config.funding_limit):
        raise InvalidEvent
    at.funding[event.actor] = at.funding.get(event.actor, 0) + amount
    player.funding_locked_overlap += min(amount, player.locked_influence - player.funding_locked_overlap)
    player.funding_committed += amount


def attempt_locked(state, event):
    at = state.attempts.get(event.data["attempt_id"])
    if not at or at.status != "PREPARING" or event.actor not in (at.a, at.b):
        raise InvalidEvent
    at.minigame = event.data["minigame"]
    at.round = event.data["round"]
    at.difficulty = event.data["difficulty"]
    at.status = "SELECTED"


def attempt_ready(state, event):
    at = state.attempts.get(event.data["attempt_id"])
    if (not at or at.status != "SELECTED" or event.actor not in (at.a, at.b)
            or event.actor in at.ready):
        raise InvalidEvent
    at.ready.append(event.actor)
    if len(at.ready) < 2:
        return
    at.status = "ACTIVE"
    at.active_at = event.ts
    effects = [effect["code"] for effect in _effective_effects(at)]
    adjustment = effects.count("E01") - effects.count("E05")
    at.time_limit = max(1.0, state.config.attempt_timeout_s * (1 + adjustment * 0.25))


def attempt_submission(state, event):
    at = state.attempts.get(event.data["attempt_id"])
    if not at or at.status != "ACTIVE" or event.actor not in (at.a, at.b):
        raise InvalidEvent
    game = REGISTRY.get(at.minigame)
    if not game:
        raise InvalidEvent
    game.submit(at.round, event.data["slot"], event.data["payload"])


def resolve_attempt(state, event):
    at = state.attempts.get(event.data["attempt_id"])
    if not at or at.status not in OPEN_STATUSES:
        raise InvalidEvent
    at.status = "DONE"
    at.voided = event.type == "attempt_cancelled"
    at.completed = at.active_at is not None and not at.voided
    at.outcome = Outcome(event.data["outcome"]) if event.type == "attempt_finished" else Outcome.FAILURE
    if event.type == "attempt_cancelled" or at.active_at is None:
        return
    direction = 1 if at.goal == Goal.READY else -1
    effects = [effect["code"] for effect in _effective_effects(at)]
    if at.outcome == Outcome.SUCCESS:
        commissions = sum(state.technical_commissions.get(pid, 0) for pid in (at.a, at.b))
        raw_bonus = (sum(at.funding.values()) + effects.count("A02")
                     + 3 * effects.count("A07") + 3 * effects.count("E07")
                     + 2 * commissions)
        bonus = min(state.config.successful_bonus_cap, raw_bonus)
        state.technical_commissions[at.a] = 0
        state.technical_commissions[at.b] = 0
        if "E08" in effects:
            movement = -state.config.bomb_failure_step - bonus // 2
        else:
            movement = state.config.bomb_step + bonus
    else:
        if "A04" in effects:
            movement = 0
        else:
            movement = (-state.config.bomb_failure_step
                        - state.config.bomb_failure_step * effects.count("E07")
                        - 2 * effects.count("A07"))
    at.movement = direction * movement
    state.readiness += at.movement


register("attempt_started", attempt_started)
register("attempt_accepted", attempt_accepted)
register("funding_committed", funding_committed)
register("attempt_locked", attempt_locked)
register("attempt_ready", attempt_ready)
register("attempt_submission", attempt_submission)
register(["attempt_finished", "attempt_timeout", "attempt_cancelled"], resolve_attempt)
