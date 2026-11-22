import argparse
from .params import SimParams
from .runner import run_many

def main(argv=None):
    ap=argparse.ArgumentParser()
    ap.add_argument('--players',type=int,default=30); ap.add_argument('--red-fraction',type=float,default=.5)
    ap.add_argument('--runs',type=int,default=500); ap.add_argument('--influence-per-aristocrat',type=int,default=5)
    a=ap.parse_args(argv)
    p=SimParams(players=a.players,red_fraction=a.red_fraction,config_overrides={"influence_per_aristocrat":a.influence_per_aristocrat})
    s=run_many(p,a.runs)
    print(f"Red: {s.winner_rate.get(__import__('centigrade.engine.types',fromlist=['Team']).Team.RED,0):.1%}")
    print(f"Blue: {s.winner_rate.get(__import__('centigrade.engine.types',fromlist=['Team']).Team.BLUE,0):.1%}")

if __name__=='__main__': main()
