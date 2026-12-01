from dataclasses import dataclass
from .types import Team

@dataclass
class Config:
    committee_seats: int = 3
    influence_supply: int = 100
    influence_per_aristocrat: int = 5
    bomb_start_factor: float = 0.5
    bomb_step: float = 1.0
    bomb_threshold: float = 0.0
    attempt_timeout_s: float = 300.0
    attempt_cooldown_s: float = 0.0
    attempt_limit: int | None = None
    name_the_pair: bool = False
    tie_winner: Team = Team.BLUE
