import secrets


class IdentityStore:
    def __init__(self): self.tokens={}; self.sid_to_pid={}; self.pid_to_sid={}
    def claim(self,sid,name,game):
        existing=next((pid for pid,p in game.state.players.items() if p.name.lower()==name.strip().lower()),None)
        if existing:
            return existing
        pid=game.add_player("host1",name)
        token=secrets.token_urlsafe(32)
        self.tokens[token]=pid; self.sid_to_pid[sid]=pid; self.pid_to_sid[pid]=sid
        return pid
    def rejoin(self,sid,token):
        pid=self.tokens.get(token)
        if pid:
            self.sid_to_pid[sid]=pid; self.pid_to_sid[pid]=sid
        return pid
