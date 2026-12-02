from itertools import combinations, permutations


class ProcedureSequencing:
    name = "procedure_sequencing"
    operations = ["Purge", "Align", "Seal", "Charge", "Test", "Vent", "Calibrate"]

    @staticmethod
    def _matches(order, clue):
        positions = {operation: index for index, operation in enumerate(order)}
        kind, *items = clue
        if kind == "before":
            return positions[items[0]] < positions[items[1]]
        if kind == "immediately_before":
            return positions[items[1]] == positions[items[0]] + 1
        if kind == "two_before":
            return positions[items[1]] == positions[items[0]] + 2
        if kind == "not_adjacent":
            return abs(positions[items[0]] - positions[items[1]]) > 1
        if kind == "between":
            return min(positions[items[1]], positions[items[2]]) < positions[items[0]] < max(
                positions[items[1]], positions[items[2]]
            )
        if kind == "first":
            return positions[items[0]] == 0
        if kind == "last":
            return positions[items[0]] == len(order) - 1
        raise ValueError(f"Unknown procedure sequencing clue: {kind}")

    @staticmethod
    def _text(clue):
        kind, *items = clue
        if kind == "before":
            return f"{items[0]} happens before {items[1]}."
        if kind == "immediately_before":
            return f"{items[0]} immediately precedes {items[1]}."
        if kind == "two_before":
            return f"{items[0]} is two positions before {items[1]}."
        if kind == "not_adjacent":
            return f"{items[0]} and {items[1]} are not consecutive."
        if kind == "between":
            return f"{items[0]} occurs between {items[1]} and {items[2]}."
        if kind == "first":
            return f"{items[0]} is first."
        if kind == "last":
            return f"{items[0]} is last."
        raise ValueError(f"Unknown procedure sequencing clue: {kind}")

    @staticmethod
    def _true_clues(order):
        clues = []
        for earlier_index, earlier in enumerate(order):
            if earlier_index == 0:
                clues.append(("first", earlier))
            if earlier_index == len(order) - 1:
                clues.append(("last", earlier))
            for later_index in range(earlier_index + 1, len(order)):
                later = order[later_index]
                clues.append(("before", earlier, later))
                if later_index == earlier_index + 1:
                    clues.append(("immediately_before", earlier, later))
                elif later_index == earlier_index + 2:
                    clues.append(("two_before", earlier, later))
            for right_index in range(earlier_index + 2, len(order)):
                clues.append(("not_adjacent", earlier, order[right_index]))
        for left, middle, right in combinations(order, 3):
            clues.append(("between", middle, left, right))
        return clues

    def new_round(self, rng, tier=1):
        operations = self.operations[:4 + max(1, min(tier, 3))]
        order = rng.sample(operations, len(operations))
        clues = self._true_clues(order)
        rng.shuffle(clues)

        possible_orders = list(permutations(operations))
        selected = []
        for clue in clues:
            reduced = [candidate for candidate in possible_orders
                       if self._matches(candidate, clue)]
            if len(reduced) < len(possible_orders):
                selected.append(clue)
                possible_orders = reduced
            if len(possible_orders) == 1:
                break

        if len(possible_orders) != 1:
            raise RuntimeError("Could not generate a uniquely solvable procedure sequence")

        clue_types = {clue[0] for clue in selected}
        for kind in ("before", "immediately_before", "two_before",
                     "not_adjacent", "between", "first", "last"):
            if len(clue_types) >= 3:
                break
            if kind not in clue_types:
                clue = rng.choice([item for item in clues if item[0] == kind])
                selected.append(clue)
                clue_types.add(kind)

        rng.shuffle(selected)
        a_rules = [self._text(clue) for clue in selected[::2]]
        b_rules = [self._text(clue) for clue in selected[1::2]]
        return {
            "operations": list(operations),
            "order": order,
            "constraints": selected,
            "a_rules": a_rules,
            "b_rules": b_rules,
        }

    def views(self, round):
        common = {
            "objective": "Share your ordering rules and put every operation in a sequence satisfying all of them.",
            "submission": "Tap each operation in order, then lock in your answer. Clear removes the whole sequence.",
            "operations": round["operations"],
        }
        return {
            "a": {**common, "rules": round["a_rules"]},
            "b": {**common, "rules": round["b_rules"]},
        }

    def submit(self, round, slot, payload):
        sequence = payload.get("sequence")
        if not isinstance(sequence, str):
            return False
        submitted = [part.strip().casefold() for part in sequence.split(",")]
        return submitted == [operation.casefold() for operation in round["order"]]


ProcedureSequencing = ProcedureSequencing()
