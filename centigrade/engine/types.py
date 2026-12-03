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
    BETWEEN_PHASES = "between_phases"
    EXTRAORDINARY_WINDOW = "extraordinary_window"
    INVESTIGATION = "investigation"
    FINAL_PREPARING = "final_preparing"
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
    funding_committed: int = 0
    locked_influence: int = 0
    funding_locked_overlap: int = 0
    claimed: bool = False

@dataclass
class Offer:
    id: int
    sender: str
    recipient: str
    amount: int
    status: str = "pending"

@dataclass
class CardInstance:
    id: str
    owner: str
    code: str
    spent: bool = False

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
    active_at: Optional[float] = None
    time_limit: float = 60.0
    ready: list = field(default_factory=list)
    difficulty: int = 1
    funding: dict = field(default_factory=dict)
    effects: list = field(default_factory=list)
    overtime: bool = False
    movement: Optional[float] = None
    voided: bool = False
    completed: bool = False

@dataclass
class SeatVote:
    seat: int
    open: bool
    ballots: dict = field(default_factory=dict)
    winner: Optional[str] = None
    stage: str = "CAMPAIGN"
    platforms: dict = field(default_factory=dict)
    protected_voters: list = field(default_factory=list)
    weights: dict = field(default_factory=dict)
    runoff_ballots: dict = field(default_factory=dict)
    runoff_candidates: list = field(default_factory=list)
    base_totals: dict = field(default_factory=dict)
    final_totals: dict = field(default_factory=dict)
    effects: list = field(default_factory=list)
    withdrawn: list = field(default_factory=list)
    extraordinary: bool = False
    challenged_seat: Optional[int] = None
    holder: Optional[str] = None
    challenger: Optional[str] = None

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
    working_phase: int = 1
    players: dict = field(default_factory=dict)
    offers: dict = field(default_factory=dict)
    cards: dict = field(default_factory=dict)
    attempts: dict = field(default_factory=dict)
    readiness: float = 0.0
    seats: list = field(default_factory=list)
    seat_votes: list = field(default_factory=list)
    committee_votes: dict = field(default_factory=dict)
    card_choices: dict = field(default_factory=dict)
    card_plays: list = field(default_factory=list)
    final_effects: list = field(default_factory=list)
    technical_commissions: dict = field(default_factory=dict)
    ballot_protections: dict = field(default_factory=dict)
    pending_blackmail: dict = field(default_factory=dict)
    pending_coalitions: dict = field(default_factory=dict)
    pending_extraordinary: dict = field(default_factory=dict)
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
