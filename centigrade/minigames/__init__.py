from .schematic_matching import SchematicMatching
from .route_finding import RouteFinding
from .procedure_sequencing import ProcedureSequencing

REGISTRY = {game.name: game for game in
            (SchematicMatching, RouteFinding, ProcedureSequencing)}
