"""In-memory 'systems of record' + a tamper-evident audit log (hash chain)."""
import copy, hashlib, json, pathlib, datetime

ROOT = pathlib.Path(__file__).resolve().parent.parent


class Store:
    def __init__(self):
        self.reset()

    def reset(self):
        d = json.load(open(ROOT / "data" / "orders.json"))
        self.as_of = d["as_of"]
        self.orders = {o["order_id"]: copy.deepcopy(o) for o in d["orders"]}
        self.customers = {c["phone"]: c for c in json.load(open(ROOT / "data" / "customers.json"))["customers"]}
        self.payments = json.load(open(ROOT / "data" / "payments.json"))["payments"]
        self.tickets, self.proposals, self.refunds, self.requests = {}, {}, {}, {}
        self.pending, self.kb_gaps, self.escalations = {}, [], []
        self.audit, self._prev = [], "GENESIS"

    def log(self, ticket_id, actor, event, data=None):
        entry = {"ts": datetime.datetime.utcnow().isoformat(timespec="seconds"), "ticket": ticket_id,
                 "actor": actor, "event": event, "data": data or {}, "prev": self._prev}
        entry["hash"] = hashlib.sha256(json.dumps(entry, sort_keys=True, default=str).encode()).hexdigest()
        self._prev = entry["hash"]
        self.audit.append(entry)
        return entry

    def verify_chain(self, entries=None):
        prev = "GENESIS"
        for e in (self.audit if entries is None else entries):
            body = {k: v for k, v in e.items() if k != "hash"}
            if body["prev"] != prev:
                return False
            if hashlib.sha256(json.dumps(body, sort_keys=True, default=str).encode()).hexdigest() != e["hash"]:
                return False
            prev = e["hash"]
        return True


store = Store()
