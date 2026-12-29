"""Proactive support: find late orders before the customer complains, draft the message, and queue any action for approval."""
from .store import store
from . import tools, config as cfg
from .policy_engine import decide, days_between

MSG = {"en": "Hi {name}, your order {oid} is running {late} day(s) late ({status}). We are chasing the courier and will update you. {extra}",
       "hi": "Namaste {name}, aapka order {oid} {late} din late chal raha hai ({status}). Hum courier se baat kar rahe hain, jaldi update denge. {extra}"}
STATUS = {"stuck_at_hub": ("held up at a courier hub", "courier hub par atka hai"), "ndr": ("a delivery attempt failed", "delivery attempt fail hua"),
          "in_transit": ("still in transit", "abhi transit mein hai"), "exception": ("a delivery exception", "delivery mein dikkat")}


def scan():
    out = []
    for o in list(store.orders.values()):
        oid = o["order_id"]
        courier = tools.get_courier(oid)
        if courier["courier_status"] in ("delivered", "not_dispatched") or o["refund_status"] == "issued":
            continue
        late = days_between(store.as_of, o["promised_by"])
        if late < 1:
            continue
        order = tools.get_order(oid)
        cust = tools.get_customer(o["customer_phone"]) or {"name": "there", "preferred_language": "en"}
        lang = cust["preferred_language"]
        dec = decide({"intent": "refund", "has_photo": False, "new_address": None}, order, courier, store.as_of)
        tid = f"PRO-{oid}"
        store.tickets[tid] = {"id": tid, "phone": o["customer_phone"], "message": f"(proactive) order {oid} is {late} day(s) late", "order": oid,
                              "status": "awaiting_human", "lang": lang, "channel": "proactive", "category": "delivery",
                              "priority": "P2", "sentiment": "neutral", "department": None, "history_count": 0}
        store.log(tid, "Proactive", "late_order_detected", {"order": oid, "days_late": late, "courier": courier["courier_status"]})
        action, extra = "notify only", ""
        if dec.get("proposal"):
            kind, det = dec["proposal"]
            pid = tools.create_proposal(kind, oid, tid, clause=dec["clause"], **det)
            action, extra = f"proposal {pid} ({kind}) for owner approval", "We are also arranging the next step for you."
        elif dec["outcome"] == "ESCALATE":
            dept = cfg.DEPT.get(dec["key"], "Support Lead")
            tools.escalate(tid, dec["key"], f"proactive: order {oid}", dept)
            tools.update_ticket(tid, department=dept)
            action = f"escalated to {dept}"
        st = STATUS.get(courier["courier_status"], ("delayed", "late hai"))[0 if lang == "en" else 1]
        out.append({"order": oid, "days_late": late, "courier": courier["courier_status"], "action": action,
                    "draft_message": MSG[lang].format(name=cust["name"].split()[0], oid=oid, late=late, status=st, extra=extra).strip()})
    return out
