"""Deterministic policy decisions. The LLM never decides eligibility; this code does (P1-P10)."""
import datetime as dt
from . import config as cfg


def d(s):
    return dt.date.fromisoformat(s) if s else None


def days_between(later, earlier):
    return (d(later) - d(earlier)).days


def decide(u, order, courier, as_of):
    """Returns {outcome, clause, key, ...fields for the reply, proposal?}"""
    oid, intent = order["order_id"], u["intent"]
    status = courier["courier_status"]
    base = {"oid": oid, "item": order["item"], "amount": order["amount_inr"], "promised": order["promised_by"]}

    # conflicting records: Shopify says delivered but courier does not
    if order["shopify_status"] == "delivered" and status != "delivered":
        return base | {"outcome": "ESCALATE", "clause": "P6,P10", "key": "conflict"}

    if intent == "address_change":
        if order["shopify_status"] == "unfulfilled":
            if not u.get("new_address"):
                return base | {"outcome": "ASK_INFO", "clause": "P8", "key": "ask_address"}
            return base | {"outcome": "APPROVAL_REQUEST", "clause": "P8", "key": "address_change",
                           "proposal": ("address_change", {"new_address": u["new_address"]})}
        return base | {"outcome": "DECLINE", "clause": "P8", "key": "address_declined"}

    if intent in ("wrong_item", "damaged"):
        if status != "delivered":
            return base | {"outcome": "ANSWER", "clause": "P3", "key": "status"}
        age = days_between(as_of, order["delivered_on"])
        if age > cfg.REPORT_WINDOW_DAYS:
            return base | {"outcome": "ESCALATE", "clause": "P3,P9", "key": "late_exception"}
        if not u["has_photo"]:
            return base | {"outcome": "ASK_INFO", "clause": "P3", "key": "ask_photo"}
        if order["amount_inr"] <= cfg.REPLACEMENT_LIMIT_INR:
            return base | {"outcome": "REPLACEMENT_REQUEST", "clause": "P3", "key": "replacement"}
        return base | {"outcome": "APPROVAL_REQUEST", "clause": "P3", "key": "replacement_approval",
                       "proposal": ("replacement", {})}

    if intent == "return":
        if status != "delivered":
            return base | {"outcome": "ANSWER", "clause": "P4", "key": "status"}
        age = days_between(as_of, order["delivered_on"])
        if age <= cfg.RETURN_WINDOW_DAYS:
            return base | {"outcome": "APPROVAL_REQUEST", "clause": "P4", "key": "return_pickup",
                           "proposal": ("return_pickup", {})}
        return base | {"outcome": "DECLINE", "clause": "P4", "key": "return_declined", "days": age}

    if intent == "delivered_not_received" and status == "delivered":
        return base | {"outcome": "ESCALATE", "clause": "P6", "key": "delivered_dispute"}

    if intent in ("refund", "delivered_not_received"):
        if order["refund_status"] == "issued":
            return base | {"outcome": "ANSWER", "clause": "P5", "key": "refund_already"}
        if status == "delivered":
            return base | {"outcome": "ESCALATE", "clause": "P6", "key": "delivered_dispute"}
        if order["payment_mode"] == "cod":
            if status == "stuck_at_hub":
                return base | {"outcome": "APPROVAL_REQUEST", "clause": "P2b", "key": "cod_cancel_reship",
                               "proposal": ("cancel_or_reship", {})}
            return base | {"outcome": "ANSWER", "clause": "P2b", "key": "status"}
        late = days_between(as_of, order["promised_by"])
        if status in ("stuck_at_hub", "exception") and late >= cfg.STUCK_DAYS_FOR_REFUND:
            if order["amount_inr"] > cfg.HIGH_VALUE_INR:
                return base | {"outcome": "ESCALATE", "clause": "P5", "key": "high_value"}
            return base | {"outcome": "REFUND_PROPOSAL", "clause": "P2,P5", "key": "refund_proposed",
                           "proposal": ("refund", {"amount": order["amount_inr"]})}
        return base | {"outcome": "ANSWER", "clause": "P1,P2", "key": "refund_not_eligible"}

    return base | {"outcome": "ANSWER", "clause": "P1", "key": "status"}
