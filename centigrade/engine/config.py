from dataclasses import dataclass
from .types import Team

@dataclass
class Config:
    committee_seats: int = 3
    influence_supply: int = 100
    influence_per_aristocrat: int = 5
    bomb_start_factor: float = 0.0
    bomb_step: float = 3.0
    bomb_failure_step: float = 1.0
    funding_limit: int = 4
    successful_bonus_cap: int = 5
    bomb_threshold: float = 0.0
    attempt_timeout_s: float = 60.0
    attempt_cooldown_s: float = 0.0
    attempt_limit: int | None = 3
    name_the_pair: bool = False
    tie_winner: Team = Team.BLUE
