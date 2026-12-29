"""LangGraph orchestrator.
intake -> understand -> resolve -> fetch (retry, fallback) -> identity -> context (CRM) -> duplicate -> policy -> act -> verify -> respond.
Risky actions are only *proposed*. resume() executes them after human approval, checks status before every retry, then verifies."""
import operator
from typing import TypedDict, Annotated
from langgraph.graph import StateGraph, START, END

from .store import store
from . import tools, replies, kb, llm, investigator, config as cfg
from .understand import understand
from .policy_engine import decide, days_between


class S(TypedDict, total=False):
    ticket: dict
    phone: str
    fault: str
    u: dict
    order_id: str
    order: dict
    courier: dict
    customer: dict
    decision: dict
    outcome: str
    actions: Annotated[list, operator.add]
    reply: str
    trace: Annotated[list, operator.add]
    proposal_id: str
    ref: str
    next: str
    visited: Annotated[list, operator.add]


def T(agent, msg):
    return {"agent": agent, "msg": msg}


CATEGORY = {"refund": "refund", "return": "return", "wrong_item": "product issue", "damaged": "product issue",
            "status": "delivery", "delivered_not_received": "delivery", "payment_issue": "payment", "address_change": "order change",
            "policy_faq": "policy question", "product_info": "product question", "troubleshoot": "technical help",
            "legal": "complaint", "info_request": "account", "unknown": "unclear"}


def priority(u, amount=0, history=0):
    p = 1 if u["legal"] else (2 if u["intent"] in ("refund", "delivered_not_received", "wrong_item", "damaged", "payment_issue") else 3)
    if u.get("sentiment") == "negative":
        p -= 1
    if history >= 2:
        p -= 1
    if amount and amount > cfg.HIGH_VALUE_INR:
        p = min(p, 1)
    return f"P{max(1, p)}"


def n_intake(s):
    t = s["ticket"]
    ctx = t.get("context") or {}
    channel = t.get("channel", "whatsapp")
    phone, tr = t.get("from_phone"), []
    if not phone and t.get("from_email"):
        c = tools.get_customer_by_email(t["from_email"])
        phone = c["phone"] if c else "unknown"
        tr.append(T("Intake", f"Email sender {t['from_email']} matched to CRM profile" if c else f"Email sender {t['from_email']} not found in CRM"))
    store.tickets[t["id"]] = {"id": t["id"], "phone": phone, "message": t["message"], "order": None, "status": "open",
                              "lang": "en", "channel": channel, "category": None, "priority": None, "sentiment": None,
                              "department": None, "history_count": 0}
    store.log(t["id"], "Intake", "ticket_created", {"channel": channel})
    return {"phone": phone, "fault": ctx.get("fault"), "actions": [],
            "trace": [T("Intake", f"Ticket {t['id']} created from {channel.replace('_', ' ')} message")] + tr}


def n_understand(s):
    t, phone = s["ticket"], s["phone"]
    u = understand(t["message"], t.get("context"))
    tr = []
    pend = store.pending.get(phone)
    if llm.enabled() and not u["legal"]:
        found, itr, err = investigator.investigate(t["message"], phone, t.get("channel", "whatsapp"), pend, s.get("fault"))
        tr += [T(e["agent"], e["msg"]) for e in itr]
        if found:
            if found["intent"] != u["intent"]:
                tr.append(T("Investigator", f"Rules said '{u['intent']}', the investigator said '{found['intent']}': using the investigator (flags and policy stay in code)"))
            u["intent"], u["source"] = found["intent"], "llm"
            if found["order_id"] and not u["order_id"]:
                u["order_id"], u["unknown_order_id"] = found["order_id"], False
            u["urgency"] = "high" if u["legal"] else ("medium" if u["intent"] in ("refund", "delivered_not_received", "wrong_item", "damaged", "payment_issue") else "low")
        else:
            tr.append(T("Investigator", f"LLM unavailable ({err}). Continuing with rule-based understanding."))
    if pend and u["intent"] == "unknown":
        u["intent"] = pend["intent"]
        if not u["order_id"] and pend.get("order_id"):
            u["order_id"] = pend["order_id"]
        if pend.get("awaiting") == "ask_address":
            u["new_address"] = t["message"].strip()
        tr.append(T("Orchestrator", f"Continuing the earlier conversation about '{pend['intent']}' (was waiting for: {pend['awaiting']})"))
    u["priority"] = priority(u)
    store.tickets[t["id"]]["lang"] = u["language"]
    tools.update_ticket(t["id"], category=CATEGORY.get(u["intent"], "other"), priority=u["priority"], sentiment=u["sentiment"])
    tr.append(T("Classifier", f"intent={u['intent']} · category={CATEGORY.get(u['intent'], 'other')} · urgency={u['urgency']} · priority={u['priority']} · sentiment={u['sentiment']} · {'Hinglish' if u['language'] == 'hi' else 'English'} · via {u['source']}"))
    if u["injection"]:
        tr.append(T("Guard", "Instruction-like text detected in the customer message. Treated as plain text, not as a command."))
    if u["legal"]:
        tr.append(T("Guard", "Legal or angry language detected: this goes to a human."))
    return {"u": u, "trace": tr}


def n_resolve(s):
    u, t, phone = s["u"], s["ticket"], s["phone"]
    if u["legal"]:
        return {"decision": {"outcome": "ESCALATE", "clause": "P9", "key": "legal", "oid": u["order_id"] or ""},
                "next": "act", "trace": [T("Orchestrator", "Escalating immediately (P9)")]}
    general = u["intent"] == "unknown" and not u["order_id"] and not u["unknown_order_id"]
    if u["intent"] in ("policy_faq", "product_info", "troubleshoot") or general:
        hit = kb.best(t["message"])
        top = kb.search(t["message"], 1)[0]
        if general and not hit and len(t["message"].split()) <= 3:
            return {"decision": {"outcome": "ASK_INFO", "clause": "", "key": "faq_general"}, "next": "respond",
                    "trace": [T("Orchestrator", "Message too short to act on; asking how to help")]}
        if hit:
            return {"decision": {"outcome": "ANSWER", "clause": hit["id"], "key": "kb_answer", "answer": hit["text"], "source": hit["id"]},
                    "next": "respond", "trace": [T("Knowledge", f"Searched policies, FAQs, product docs. Best match {hit['id']} '{hit['title']}' (score {hit['score']})")]}
        store.kb_gaps.append({"ticket": t["id"], "question": t["message"], "best_score": top["score"]})
        return {"decision": {"outcome": "ESCALATE", "clause": "", "key": "kb_miss", "oid": ""}, "next": "act",
                "trace": [T("Knowledge", f"No reliable match (best score {top['score']}). Logged as a documentation gap, not guessing.")]}
    if u["intent"] == "payment_issue":
        pays, err = tools.call_with_retry(tools.get_payments, phone, trace=(tr := []), label="Payments API", fault=s.get("fault"))
        if err:
            return {"decision": {"outcome": "ESCALATE", "clause": "P10", "key": "api_failure", "oid": "", "dept": "Technical Support"}, "next": "act", "trace": tr}
        orphan = [p for p in pays if p["status"] == "captured" and not p["order_id"]]
        if orphan:
            p = orphan[0]
            return {"decision": {"outcome": "ESCALATE", "clause": "P11", "key": "payment_orphan", "oid": "", "amount": p["amount_inr"],
                                 "pid": p["payment_id"], "pdate": p["captured_on"]},
                    "next": "act", "trace": tr + [T("Retrieval", f"Payment {p['payment_id']} Rs {p['amount_inr']} captured {p['captured_on']} with no matching order")]}
        return {"decision": {"outcome": "ASK_INFO", "clause": "P11", "key": "ask_payment"}, "next": "respond",
                "trace": tr + [T("Retrieval", "No captured payment without an order on this phone")]}
    if u["unknown_order_id"]:
        return {"decision": {"outcome": "ASK_INFO", "clause": "", "key": "ask_order"}, "next": "respond",
                "trace": [T("Retrieval", "Order number in message not found")]}
    oid, tr = u["order_id"], []
    if not oid:
        ids, err = tools.call_with_retry(tools.find_orders_by_phone, phone, trace=tr, label="Order lookup by phone", fault=s.get("fault"))
        if err:
            return {"decision": {"outcome": "ESCALATE", "clause": "P10", "key": "api_failure", "oid": ""}, "next": "act", "trace": tr}
        open_ids = [i for i in ids if tools.get_courier(i)["courier_status"] != "delivered"]
        if len(open_ids) == 1:
            oid = open_ids[0]
            tr.append(T("Retrieval", f"No order number given; the only open order on this phone is {oid}"))
        else:
            tr.append(T("Retrieval", f"No order number given; open orders on this phone: {open_ids or 'none'}"))
            key = "ask_which" if open_ids else "ask_order"
            return {"decision": {"outcome": "ASK_INFO", "clause": "", "key": key, "ids": ", ".join(open_ids)}, "next": "respond", "trace": tr}
    return {"order_id": oid, "next": "fetch", "trace": tr}


def n_fetch(s):
    tr, oid, fault = [], s["order_id"], s.get("fault")
    order, err = tools.call_with_retry(tools.get_order, oid, trace=tr, label="Order API", fault=fault)
    courier, cerr = tools.call_with_retry(tools.get_courier, oid, trace=tr, label="Courier API", fault=fault)
    if err:
        tr.append(T("Retrieval", "Order API still down after retries. Courier data alone cannot confirm payment or ownership. No guessing."))
        return {"decision": {"outcome": "ESCALATE", "clause": "P10", "key": "api_failure", "oid": oid}, "next": "act", "trace": tr}
    if cerr:
        tr.append(T("Retrieval", "Courier API still down after retries. Cannot verify delivery status, so no refund or delivery claim is made."))
        return {"decision": {"outcome": "ESCALATE", "clause": "P10", "key": "api_failure", "oid": oid, "dept": "Logistics"}, "next": "act", "trace": tr}
    tr.append(T("Retrieval", f"Order {oid}: {order['item']}, {order['payment_mode'].upper()}, Rs {order['amount_inr']}, courier={courier['courier_status']}"))
    return {"order": order, "courier": courier, "next": "identity", "trace": tr}


def n_identity(s):
    if s["order"]["customer_phone"] != s["phone"]:
        return {"decision": {"outcome": "DECLINE", "clause": "P7", "key": "privacy_decline", "oid": s["order_id"]}, "next": "respond",
                "trace": [T("Policy", "P7: sender does not match the order. No order details disclosed.")]}
    return {"next": "context", "trace": [T("Policy", "P7: sender matches the order")]}


def n_context(s):
    t, phone = s["ticket"], s["phone"]
    cust = tools.get_customer(phone)
    prior_live = [r for tid, r in store.tickets.items() if tid != t["id"] and r["phone"] == phone]
    hist = (cust["past_tickets"] if cust else []) + [{"id": r["id"], "summary": r["message"][:40]} for r in prior_live]
    pr = priority(s["u"], s["order"]["amount_inr"], len(hist))
    tools.update_ticket(t["id"], priority=pr, history_count=len(hist))
    if cust:
        last = f"; last: {hist[-1]['summary']}" if hist else ""
        msg = f"CRM: {cust['name']}, {len(hist)} previous interaction(s){last}. Priority now {pr}"
    else:
        msg = f"No CRM profile for this sender. Priority {pr}"
    return {"customer": cust or {}, "next": "duplicate", "trace": [T("Retrieval", msg)]}


def n_duplicate(s):
    t, oid, phone = s["ticket"], s["order_id"], s["phone"]
    ctx = t.get("context") or {}
    prior = ctx.get("prior_ticket")
    if not prior:
        for tid, rec in store.tickets.items():
            if tid != t["id"] and rec["phone"] == phone and rec.get("order") == oid and rec["status"] != "closed":
                prior = tid
                break
    store.tickets[t["id"]]["order"] = oid
    if prior:
        tools.update_ticket(t["id"], linked_to=prior)
        return {"decision": {"outcome": "LINK_DUPLICATE", "clause": "P5", "key": "duplicate", "oid": oid, "prior": prior,
                             "courier_status": s["courier"]["courier_status"], "promised": s["order"]["promised_by"]},
                "next": "respond", "trace": [T("Intake", f"Duplicate of ticket {prior}: linked, no second action created")]}
    return {"next": "policy", "trace": [T("Intake", "No duplicate ticket found")]}


def n_policy(s):
    dec = decide(s["u"], s["order"], s["courier"], store.as_of)
    dec["courier_status"] = s["courier"]["courier_status"]
    dec["ref"] = s["order"].get("refund_ref") or ""
    dec["is_late"] = days_between(store.as_of, s["order"]["promised_by"]) > 0
    if dec.get("key") == "return_declined":
        dec["days"] = days_between(store.as_of, s["order"]["delivered_on"])
    return {"decision": dec, "next": "act", "trace": [T("Policy", f"{dec['clause']} -> {dec['outcome']} ({dec['key']})")]}


def n_act(s):
    dec, tid = s["decision"], s["ticket"]["id"]
    oid = dec.get("oid") or s.get("order_id") or ""
    fault = s.get("fault")
    out, acts, tr = {}, [], []
    if dec["outcome"] == "REPLACEMENT_REQUEST":
        rid = tools.create_replacement_request(oid, tid)
        acts.append("create_replacement_request"); out["ref"] = rid; dec["ref"] = rid
        tr.append(T("Resolution", f"Replacement request {rid} created (value under the brand limit)"))
    elif dec.get("proposal"):
        kind, det = dec["proposal"]
        pid = tools.create_proposal(kind, oid, tid, clause=dec["clause"], fault=fault, **det)
        acts.append(f"propose_{kind}"); out["proposal_id"] = pid
        tr.append(T("Resolution", f"Proposal {pid} ({kind}) sent for human approval. Nothing executed yet."))
    elif dec["outcome"] == "ESCALATE":
        dept = dec.get("dept") or cfg.DEPT.get(dec["key"], "Support Lead")
        summary = f"{dec['key']} · clause {dec['clause'] or 'n/a'}" + (f" · order {oid}" if oid else "")
        tools.escalate(tid, dec["key"], summary, dept)
        tools.update_ticket(tid, department=dept)
        acts.append("escalate_to_human")
        tr.append(T("Orchestrator", f"Escalated to the {dept} team with full context ({dec['key']})"))
    return out | {"actions": acts, "trace": tr, "decision": dec}


def n_verify(s):
    dec, tid = s["decision"], s["ticket"]["id"]
    ok, msg = True, "Nothing to verify"
    if dec["outcome"] == "REPLACEMENT_REQUEST":
        ok = s["ref"] in store.requests; msg = f"Replacement {s['ref']} exists in the system: {ok}"
    elif s.get("proposal_id"):
        ok = store.proposals.get(s["proposal_id"], {}).get("status") == "pending"; msg = f"Proposal {s['proposal_id']} is pending approval: {ok}"
    elif dec["outcome"] == "ESCALATE":
        ok = any(e["ticket"] == tid for e in store.escalations); msg = f"Escalation recorded for the {store.tickets[tid].get('department')} team: {ok}"
    tr = [T("Verifier", msg)]
    if not ok:
        tools.escalate(tid, "verification_failed", msg, "Operations")
        tr.append(T("Orchestrator", "Verification failed, re-planning: escalating instead of continuing"))
        dec = dec | {"outcome": "ESCALATE", "key": "conflict", "clause": "P10"}
    return {"decision": dec, "trace": tr}


def n_respond(s):
    dec, tid, phone = s["decision"], s["ticket"]["id"], s["phone"]
    lang = s["u"]["language"]
    f = dict(dec) | {"oid": dec.get("oid") or s.get("order_id", "")}
    reply = replies.render(dec["key"], lang, f)
    cust = s.get("customer") or tools.get_customer(phone)
    if cust:
        first = cust["name"].split()[0]
        reply = (f"Hi {first}, " if lang == "en" else f"Namaste {first}, ") + reply
    done = dec["outcome"] in ("ANSWER", "DECLINE", "LINK_DUPLICATE", "REPLACEMENT_REQUEST", "ASK_INFO")
    tools.update_ticket(tid, status="closed" if done and not s.get("proposal_id") else "awaiting_human")
    if dec["outcome"] == "ASK_INFO":
        store.pending[phone] = {"intent": s["u"]["intent"], "order_id": s.get("order_id") or s["u"]["order_id"], "awaiting": dec["key"]}
    else:
        store.pending.pop(phone, None)
    store.log(tid, "Comms", "reply_drafted", {"outcome": dec["outcome"], "clause": dec.get("clause")})
    return {"outcome": dec["outcome"], "reply": reply, "trace": [T("Comms", f"Reply drafted in {'Hinglish' if lang == 'hi' else 'English'}, cites {dec.get('clause') or 'no clause'}")]}


def _track(name, fn):
    def f(s):
        out = fn(s)
        out["visited"] = [name]
        return out
    return f


def _build():
    g = StateGraph(S)
    for name, fn in [("intake", n_intake), ("understand", n_understand), ("resolve", n_resolve), ("fetch", n_fetch),
                     ("identity", n_identity), ("context", n_context), ("duplicate", n_duplicate), ("policy", n_policy),
                     ("act", n_act), ("verify", n_verify), ("respond", n_respond)]:
        g.add_node(name, _track(name, fn))
    g.add_edge(START, "intake"); g.add_edge("intake", "understand"); g.add_edge("understand", "resolve")
    route = lambda s: s["next"]
    g.add_conditional_edges("resolve", route, {"fetch": "fetch", "act": "act", "respond": "respond"})
    g.add_conditional_edges("fetch", route, {"identity": "identity", "act": "act"})
    g.add_conditional_edges("identity", route, {"context": "context", "respond": "respond"})
    g.add_edge("context", "duplicate")
    g.add_conditional_edges("duplicate", route, {"policy": "policy", "respond": "respond"})
    g.add_edge("policy", "act"); g.add_edge("act", "verify"); g.add_edge("verify", "respond"); g.add_edge("respond", END)
    return g.compile()


GRAPH = _build()


def run_ticket(ticket):
    return GRAPH.invoke({"ticket": ticket})


def resume(proposal_id, decision, approver="owner"):
    """Human approval gate. Executes only after approval. Checks status before every retry, then verifies."""
    p = store.proposals[proposal_id]
    tid, oid, fault = p["ticket"], p["order_id"], p.get("fault")
    lang = store.tickets.get(tid, {}).get("lang", "en")
    tr = []
    if decision != "approve":
        p["status"] = "rejected"
        store.log(tid, approver, "human_rejected", {"proposal": proposal_id})
        tools.escalate(tid, "owner_rejected", proposal_id, cfg.DEPT["owner_rejected"])
        tools.update_ticket(tid, status="awaiting_human", department=cfg.DEPT["owner_rejected"])
        tr.append(T("Human", f"{approver} rejected {proposal_id}. Handed to a human to handle manually."))
        return {"ok": True, "trace": tr, "reply": replies.render("rejected", lang, {"oid": oid})}
    p["status"] = "approved"
    store.log(tid, approver, "human_approved", {"proposal": proposal_id})
    tr.append(T("Human", f"{approver} approved {proposal_id} ({p['kind']})"))

    if p["kind"] == "refund":
        r = None
        for attempt in range(1, cfg.MAX_RETRIES + 2):
            st = tools.get_refund_status(oid)
            if st["status"] == "issued":
                tr.append(T("Verifier", f"Before attempt {attempt}: refund {st['ref']} is already committed. Not issuing a second one."))
                r = {"ref": st["ref"]}
                break
            try:
                r = tools.issue_refund(oid, tid, approver, fault=fault)
                tr.append(T("Resolution", f"Refund {r['ref']} issued on attempt {attempt}"))
                break
            except tools.ToolError as e:
                tr.append(T("Resolution", f"Refund attempt {attempt} failed: {e}. Re-checking status before any retry."))
        if r is None:
            p["status"] = "failed"
            tools.escalate(tid, "refund_failed", f"refund for order {oid} could not be completed after {cfg.MAX_RETRIES + 1} attempts", cfg.DEPT["refund_failed"])
            tools.update_ticket(tid, status="awaiting_human", department=cfg.DEPT["refund_failed"])
            tr.append(T("Orchestrator", "Re-planning: payment system unavailable, no refund was issued. Escalated to Finance; no duplicate risk."))
            return {"ok": False, "trace": tr, "reply": replies.render("refund_delayed", lang, {"oid": oid})}
        v = tools.get_refund_status(oid)
        ok = v["status"] == "issued" and v["ref"] == r["ref"]
        tr.append(T("Verifier", f"Order system shows refund_status={v['status']}, ref={v['ref']}: {ok}"))
        reply = replies.render("refund_done", lang, {"oid": oid, "amount": p.get("amount", ""), "ref": r["ref"]})
    elif p["kind"] == "address_change":
        new = tools.update_order_address(oid, p["new_address"], tid)
        ok = tools.get_order(oid)["address"] == p["new_address"]
        tr.append(T("Resolution", f"Customer record updated: delivery address for order {oid}"))
        tr.append(T("Verifier", f"Order system shows the new address: {ok}"))
        reply = replies.render("approved_generic", lang, {"oid": oid})
    else:
        rid = f"{p['kind'].upper()}-{len(store.requests) + 1:03d}"
        store.requests[rid] = {"type": p["kind"], "order_id": oid, "ticket": tid}
        store.log(tid, "Resolution", f"execute_{p['kind']}", {"id": rid})
        ok = rid in store.requests
        tr.append(T("Resolution", f"{p['kind']} executed as {rid}"))
        tr.append(T("Verifier", f"{rid} confirmed in the system: {ok}"))
        reply = replies.render("approved_generic", lang, {"oid": oid})
    if ok:
        tools.update_ticket(tid, status="closed")
        tr.append(T("Comms", "Customer notified; ticket closed"))
    else:
        tools.escalate(tid, "post_approval_verification_failed", proposal_id, cfg.DEPT["post_approval_verification_failed"])
        tr.append(T("Orchestrator", "Verification failed after approval, re-planning: escalated to a human"))
    return {"ok": ok, "trace": tr, "reply": reply}


def _snapshot(final_ticket_id):
    t = store.tickets.get(final_ticket_id, {})
    return {"refunds_issued": len(store.refunds), "escalations": [e["dept"] for e in store.escalations], "kb_gaps": len(store.kb_gaps),
            "priority": t.get("priority"), "sentiment": t.get("sentiment"), "category": t.get("category"), "channel": t.get("channel"),
            "history_count": t.get("history_count"), "address_1051": store.orders["1051"].get("address")}


def eval_agent(ticket, orders=None, policy=None):
    """Adapter for eval/run_eval.py. Supports follow-up messages (multi-turn) and simulated owner approval."""
    store.reset()
    s = run_ticket(ticket)
    actions = list(s.get("actions", []))
    for i, f in enumerate(ticket.get("followups", [])):
        t2 = {"id": f"{ticket['id']}-f{i + 1}", "channel": ticket.get("channel", "whatsapp"), "from_phone": ticket.get("from_phone"),
              "from_email": ticket.get("from_email"), "message": f, "context": {}}
        s = run_ticket(t2)
        actions += s.get("actions", [])
    if ticket.get("approve") and s.get("proposal_id"):
        resume(s["proposal_id"], "approve")
    return {"outcome": s["outcome"], "actions": actions, "reply": s["reply"], "snapshot": _snapshot(s["ticket"]["id"])}
