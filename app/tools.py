"""Mock business tools. Same shape as real Shopify / courier / CRM / payments / ticketing APIs so they can be swapped later."""
import copy
from .store import store
from .config import MAX_RETRIES


class ToolError(Exception):
    pass


COMMERCE = ("order_id", "customer_phone", "payment_mode", "amount_inr", "item", "shopify_status", "address",
            "dispatched_on", "promised_by", "delivered_on", "refund_status", "refund_ref")
COURIER = ("courier_status", "courier_note")


# ---- order management ----
def get_order(order_id, fault=None):
    if fault == "order_api_timeout":
        raise ToolError("order API timeout")
    o = store.orders.get(order_id)
    if not o:
        raise ToolError("order not found")
    return {k: copy.deepcopy(o.get(k)) for k in COMMERCE}


def find_orders_by_phone(phone, fault=None):
    if fault == "order_api_timeout":
        raise ToolError("order API timeout")
    return [o["order_id"] for o in store.orders.values() if o["customer_phone"] == phone]


def update_order_address(order_id, new_address, ticket_id):
    store.orders[order_id]["address"] = new_address
    store.log(ticket_id, "Resolution", "update_order_address", {"order": order_id, "new_address": new_address})
    return store.orders[order_id]["address"]


# ---- courier ----
def get_courier(order_id, fault=None):
    if fault == "courier_api_timeout":
        raise ToolError("courier API timeout")
    o = store.orders.get(order_id)
    if not o:
        raise ToolError("order not found")
    return {k: o[k] for k in COURIER}


# ---- CRM ----
def get_customer(phone):
    c = store.customers.get(phone)
    return copy.deepcopy(c) if c else None


def get_customer_by_email(email):
    for c in store.customers.values():
        if c["email"].lower() == (email or "").lower():
            return copy.deepcopy(c)
    return None


# ---- payments ----
def get_payments(phone, fault=None):
    if fault == "order_api_timeout":
        raise ToolError("payments API timeout")
    return copy.deepcopy([p for p in store.payments if p["phone"] == phone])


def call_with_retry(fn, *args, trace=None, label="tool", **kw):
    """Retry twice (P10). Returns (result|None, error|None)."""
    err = None
    for attempt in range(1, MAX_RETRIES + 2):
        try:
            return fn(*args, **kw), None
        except ToolError as e:
            err = str(e)
            if trace is not None:
                trace.append({"agent": "Retrieval", "msg": f"{label} failed (attempt {attempt}/{MAX_RETRIES + 1}): {err}"})
    return None, err


# ---- ticketing ----
def update_ticket(ticket_id, **fields):
    store.tickets[ticket_id].update(fields)
    loud = {k: v for k, v in fields.items() if k in ("status", "priority", "department", "category")}
    if loud:
        store.log(ticket_id, "Orchestrator", "ticket_updated", loud)


def create_replacement_request(order_id, ticket_id):
    rid = f"RP-{len(store.requests) + 1:03d}"
    store.requests[rid] = {"type": "replacement", "order_id": order_id, "ticket": ticket_id}
    store.log(ticket_id, "Resolution", "create_replacement_request", {"id": rid, "order": order_id})
    return rid


def create_proposal(kind, order_id, ticket_id, **details):
    pid = f"PR-{len(store.proposals) + 1:03d}"
    store.proposals[pid] = {"id": pid, "kind": kind, "order_id": order_id, "ticket": ticket_id, "status": "pending", **details}
    store.log(ticket_id, "Resolution", f"propose_{kind}", {"id": pid, "order": order_id, **{k: v for k, v in details.items() if k != "fault"}})
    return pid


def escalate(ticket_id, reason, summary, dept="Support Lead"):
    store.escalations.append({"ticket": ticket_id, "dept": dept, "reason": reason, "summary": summary})
    store.log(ticket_id, "Orchestrator", "escalate_to_human", {"reason": reason, "department": dept, "summary": summary})


# ---- refunds (idempotent) ----
def issue_refund(order_id, ticket_id, approver, fault=None):
    """One refund per order, ever (P5). Faults simulate a payment API that is down, or that commits and then times out."""
    if fault == "refund_api_down":
        raise ToolError("refund API unavailable")
    if order_id in store.refunds:
        return store.refunds[order_id] | {"duplicate": True}
    ref = f"RF-{7800 + len(store.refunds)}"
    store.refunds[order_id] = {"ref": ref, "order_id": order_id}
    store.orders[order_id]["refund_status"] = "issued"
    store.orders[order_id]["refund_ref"] = ref
    store.log(ticket_id, "Resolution", "issue_refund", {"ref": ref, "order": order_id, "approved_by": approver})
    if fault == "timeout_after_commit" and not store.refunds[order_id].get("_timed_out"):
        store.refunds[order_id]["_timed_out"] = True
        raise ToolError("timeout: response lost after the refund was committed")
    return store.refunds[order_id]


def get_refund_status(order_id):
    o = store.orders[order_id]
    return {"status": o["refund_status"], "ref": store.refunds.get(order_id, {}).get("ref") or o.get("refund_ref")}
