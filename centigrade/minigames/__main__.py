import argparse
import json
import random

from . import REGISTRY


def main(argv=None):
    parser = argparse.ArgumentParser(description="Manually test a Centigrade minigame.")
    parser.add_argument("--game", required=True, choices=sorted(REGISTRY))
    parser.add_argument("--tier", type=int, choices=(1, 2, 3), default=1)
    parser.add_argument("--seed", type=int, help="Use a repeatable puzzle seed.")
    args = parser.parse_args(argv)

    game = REGISTRY[args.game]
    round_data = game.new_round(random.Random(args.seed), args.tier)
    views = game.views(round_data)

    print(f"{game.name} | tier {args.tier} | seed {args.seed}")
    for slot in ("a", "b"):
        print(f"\nSlot {slot.upper()} private view:")
        print(json.dumps(views[slot], indent=2, sort_keys=True))

    slot = input("\nSubmit as slot [a/b]: ").strip().lower()
    if slot not in views:
        raise SystemExit("Slot must be 'a' or 'b'.")

    raw_payload = input("Submission payload (JSON object): ")
    try:
        payload = json.loads(raw_payload)
    except json.JSONDecodeError as error:
        raise SystemExit(f"Invalid JSON payload: {error.msg}") from error
    if not isinstance(payload, dict):
        raise SystemExit("Submission payload must be a JSON object.")

    result = game.submit(round_data, slot, payload)
    outcome = "pending" if result is None else "success" if result else "failure"
    print(f"Outcome: {outcome}")


if __name__ == "__main__":
    main()
