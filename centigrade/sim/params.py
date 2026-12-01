from dataclasses import dataclass, field
from centigrade.engine.config import Config

@dataclass
class SimParams:
    players: int = 30
    red_fraction: float = 0.5
    engineer_fraction: float = 0.34
    politician_fraction: float = 0.33
    aristocrat_fraction: float = 0.33
    trustworthiness: float = 0.8
    giving_willingness: float = 0.7
    attempts_per_engineer: int = 2
    seats: int = 3
    seed: int = 0
    config_overrides: dict = field(default_factory=dict)
