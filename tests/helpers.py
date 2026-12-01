from centigrade.engine.game import Game

def make_started_game(picks, config=None, clock=None):
    g = Game(config=config, clock=(clock.time if clock else None))
    for i, (role, team) in enumerate(picks, 1):
        g.add_player("host1", f"P{i}")
    g.lock_roster("host1")
    g.begin_game("host1")
    for i, (role, team) in enumerate(picks, 1):
        g.choose(f"p{i}", role, team)
    g.close_selection("host1")
    return g

HOST = "host1"

class FakeClock:
    def __init__(self, now=1000.0): self.now = now
    def time(self): return self.now
    def advance(self, seconds): self.now += seconds
