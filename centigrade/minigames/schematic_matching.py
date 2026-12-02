class SchematicMatching:
    name = "schematic_matching"

    @staticmethod
    def describe(spec):
        return (
            f"A {spec['outer']} contains a {spec['inner']} with a gap on its "
            f"{spec['gap']} side. A dot sits outside the {spec['outer']} on its "
            f"{spec['dot']} side."
        )

    def new_round(self, rng, tier=1):
        target = {
            "outer": rng.choice(["triangle", "hexagon"]),
            "inner": rng.choice(["circle", "square outline"]),
            "gap": rng.choice(["top", "right", "bottom", "left"]),
            "dot": rng.choice(["top", "right", "bottom", "left"]),
        }
        variants = [target]
        changes = {
            "outer": "hexagon" if target["outer"] == "triangle" else "triangle",
            "inner": "square outline" if target["inner"] == "circle" else "circle",
            "gap": {"top": "bottom", "bottom": "top", "left": "right", "right": "left"}[target["gap"]],
            "dot": {"top": "bottom", "bottom": "top", "left": "right", "right": "left"}[target["dot"]],
        }
        decoys = [{**target, field: value} for field, value in changes.items()]
        decoys.extend([
            {**target, "gap": changes["gap"], "dot": changes["dot"]},
            {**target, "outer": changes["outer"], "inner": changes["inner"]},
        ])
        variants.extend(rng.sample(decoys, 2 + max(1, min(tier, 3))))
        rng.shuffle(variants)
        alternatives = [
            {"code": f"S{i + 1}", "description": self.describe(spec)}
            for i, spec in enumerate(variants)
        ]
        correct = next(
            option["code"] for option, spec in zip(alternatives, variants)
            if spec == target
        )
        return {"target": self.describe(target), "alternatives": alternatives, "answer": correct}

    def views(self, round):
        common = {
            "objective": "Describe the target schematic and find its exact match among the alternatives.",
            "submission": "Submit the matching answer code (for example, S1).",
        }
        return {
            "a": {**common, "target": round["target"]},
            "b": {**common, "alternatives": round["alternatives"]},
        }

    def submit(self, round, slot, payload):
        code = payload.get("code")
        return isinstance(code, str) and code.strip().upper() == round["answer"]


SchematicMatching = SchematicMatching()
