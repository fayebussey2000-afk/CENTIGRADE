import argparse

from centigrade.engine.types import Team

from .params import SimParams
from .runner import run_many


def main(argv=None):
    parser = argparse.ArgumentParser(description="Simulate Centigrade games.")
    parser.add_argument("--players", type=int, default=30)
    parser.add_argument("--red-fraction", type=float, default=0.5)
    parser.add_argument("--runs", type=int, default=500)
    parser.add_argument("--influence-per-aristocrat", type=int, default=5)
    args = parser.parse_args(argv)
    if args.players < 1:
        parser.error("--players must be at least 1")
    if args.runs < 1:
        parser.error("--runs must be at least 1")
    if not 0 <= args.red_fraction <= 1:
        parser.error("--red-fraction must be between 0 and 1")

    params = SimParams(
        players=args.players,
        red_fraction=args.red_fraction,
        config_overrides={
            "influence_per_aristocrat": args.influence_per_aristocrat
        },
    )
    summary = run_many(params, args.runs)
    print(f"Red: {summary.winner_rate.get(Team.RED, 0):.1%}")
    print(f"Blue: {summary.winner_rate.get(Team.BLUE, 0):.1%}")


if __name__ == "__main__":
    main()
