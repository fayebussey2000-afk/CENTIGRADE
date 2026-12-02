class ProcedureSequencing:
    name = "procedure_sequencing"
    operations = ["Purge", "Align", "Seal", "Charge", "Test", "Vent", "Calibrate"]

    def new_round(self, rng, tier=1):
        operations = self.operations[:4 + max(1, min(tier, 3))]
        order = rng.sample(operations, len(operations))
        rules = [f"{order[i + 1]} immediately follows {order[i]}."
                 for i in range(len(order) - 1)]
        return {
            "operations": list(operations),
            "order": order,
            "a_rules": [f"{order[0]} is first."] + rules[::2],
            "b_rules": rules[1::2],
        }

    def views(self, round):
        common = {
            "objective": "Share your ordering rules and put every operation in a sequence satisfying all of them.",
            "submission": "Submit every listed operation once, separated by commas (for example, Purge, Align, Seal, Charge, Test).",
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
