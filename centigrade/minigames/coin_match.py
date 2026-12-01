class CoinMatch:
    name="coin_match"
    def new_round(self,rng): return {"submitted":{}}
    def views(self,round): return {"a":{"choices":["heads","tails"]},"b":{"choices":["heads","tails"]}}
    def submit(self,round,slot,payload):
        round["submitted"][slot]=payload.get("side")
        if set(round["submitted"])=={"a","b"}: return round["submitted"]["a"]==round["submitted"]["b"]
        return None
CoinMatch=CoinMatch()
