class EchoCode:
    name="echo_code"
    def new_round(self,rng):
        code="".join(rng.choice("ABCDEFGH") for _ in range(4)); return {"code":code,"submitted":{}}
    def views(self,round): return {"a":{"code":round["code"]},"b":{"prompt":"Enter the code"}}
    def submit(self,round,slot,payload):
        if slot=="b": return payload.get("code")==round["code"]
        return None
EchoCode=EchoCode()
