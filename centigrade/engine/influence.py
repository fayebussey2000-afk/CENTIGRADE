from .types import RuleError, InvalidEvent, Phase, Offer
from .events import register

def offer_influence(self, sender_id, recipient_id, amount):
    if self.state.phase not in (Phase.OPEN_FLOOR,Phase.BETWEEN_PHASES,Phase.EXTRAORDINARY_WINDOW,Phase.INVESTIGATION): raise RuleError("Influence is frozen")
    s=self.state.players.get(sender_id); r=self.state.players.get(recipient_id)
    if not s or not r: raise RuleError("Unknown player")
    if amount <= 0 or s.influence - s.funding_committed - s.locked_influence + s.funding_locked_overlap < amount: raise RuleError("Insufficient transferable influence")
    eid=self._append("influence_offered", sender_id,{"recipient":recipient_id,"amount":amount})
    return eid

def accept_offer(self, player_id, offer_id):
    if self.state.phase not in (Phase.OPEN_FLOOR,Phase.BETWEEN_PHASES,Phase.EXTRAORDINARY_WINDOW,Phase.INVESTIGATION): raise RuleError("Influence is frozen")
    o=self.state.offers.get(offer_id)
    if not o or o.recipient != player_id: raise RuleError("Not recipient")
    if o.status != "PENDING": raise RuleError("Offer is no longer pending")
    self._append("offer_accepted", player_id,{"offer_id":offer_id})

def decline_offer(self, player_id, offer_id):
    if self.state.phase not in (Phase.OPEN_FLOOR,Phase.BETWEEN_PHASES,Phase.EXTRAORDINARY_WINDOW,Phase.INVESTIGATION): raise RuleError("Influence is frozen")
    o=self.state.offers.get(offer_id)
    if not o or o.recipient != player_id: raise RuleError("Not recipient")
    if o.status != "PENDING": raise RuleError("Offer is no longer pending")
    self._append("offer_declined", player_id,{"offer_id":offer_id})

def offered(state, ev):
    if state.phase not in (Phase.OPEN_FLOOR,Phase.BETWEEN_PHASES,Phase.EXTRAORDINARY_WINDOW,Phase.INVESTIGATION): raise InvalidEvent
    sender=state.players.get(ev.actor); recipient=state.players.get(ev.data["recipient"])
    amount=int(ev.data["amount"])
    if not sender or not recipient or amount<=0 or sender.influence-sender.funding_committed-sender.locked_influence+sender.funding_locked_overlap<amount: raise InvalidEvent
    oid=ev.id
    sender.influence-=amount
    state.offers[oid]=Offer(oid,ev.actor,ev.data["recipient"],amount,"PENDING")
register("influence_offered", offered)
def accepted(state, ev):
    oid=ev.data["offer_id"]; o=state.offers.get(oid)
    if not o or o.status != "PENDING" or o.recipient != ev.actor: raise InvalidEvent
    o.status="ACCEPTED"; state.players[o.recipient].influence += o.amount
register("offer_accepted", accepted)
def declined(state, ev):
    oid=ev.data["offer_id"]; o=state.offers.get(oid)
    if not o or o.status != "PENDING" or o.recipient != ev.actor: raise InvalidEvent
    o.status="DECLINED"; state.players[o.sender].influence += o.amount
register("offer_declined", declined)
def cancelled(state, ev):
    oid=ev.data["offer_id"]; o=state.offers.get(oid)
    if not o or o.status != "PENDING": raise InvalidEvent
    o.status="CANCELLED"; state.players[o.sender].influence += o.amount
register("offer_cancelled", cancelled)
