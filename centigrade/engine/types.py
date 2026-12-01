from enum import Enum
from dataclasses import dataclass, field
from typing import Optional

class Role(str, Enum):
    ENGINEER = "engineer"
    POLITICIAN = "politician"
    ARISTOCRAT = "aristocrat"
class Team(str, Enum):
    RED = "red"
    BLUE = "blue"
class Phase(str, Enum):
    LOBBY = "lobby"
    LOCKED = "locked"
    SELECTION = "selection"
    OPEN_FLOOR = "open_floor"
    FINAL_VOTE = "final_vote"
    FINISHED = "finished"
class Goal(str, Enum):
    READY = "ready"
    NOT_READY = "not_ready"
class Outcome(str, Enum):
    SUCCESS = "success"
    FAILURE = "failure"
class RuleError(Exception): pass
class InvalidEvent(Exception): pass

@dataclass
class Player:
    id: str
    name: str
    role: Optional[Role] = None
    team: Optional[Team] = None
    influence: int = 0
    backing: int = 0
    claimed: bool = False

@dataclass
class Offer:
    id: int
    sender: str
    recipient: str
    amount: int
    status: str = "pending"

@dataclass
class Attempt:
    id: int
    a: str
    b: str
    goal: Goal
    minigame: str
    status: str
    outcome: Optional[Outcome]
    started_at: float
    round: dict = field(default_factory=dict)

@dataclass
class SeatVote:
    seat: int
    open: bool
    ballots: dict = field(default_factory=dict)
    backing: list = field(default_factory=list)
    winner: Optional[str] = None

@dataclass
class Result:
    bomb: Team
    committee: Team
    final: Team
    winner: Team
    red_weight: int
    blue_weight: int

@dataclass
class GameState:
    config: object
    phase: Phase = Phase.LOBBY
    players: dict = field(default_factory=dict)
    offers: dict = field(default_factory=dict)
    attempts: dict = field(default_factory=dict)
    readiness: float = 0.0
    seats: list = field(default_factory=list)
    seat_votes: list = field(default_factory=list)
    final_votes: dict = field(default_factory=dict)
    final_weights: dict = field(default_factory=dict)
    skipped: list = field(default_factory=list)
    result: Optional[Result] = None

@dataclass
class Event:
    id: int
    type: str
    actor: str
    data: dict
    ts: float
    voided: bool = False
