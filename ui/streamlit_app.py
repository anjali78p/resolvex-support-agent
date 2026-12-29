import sys, copy, json, pathlib, time, html
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "eval"))

import streamlit as st
from app.store import store
from app.graph import run_ticket, resume, eval_agent
from app.proactive import scan
from app import llm as _llm, kb
import run_eval

st.set_page_config(page_title="ResolveX Console", layout="wide")
esc = html.escape

AGENT = {  # icon name, changes_state (gets the accent dot)
    "Intake": ("inbox", False), "Classifier": ("tag", False), "Investigator": ("search", False), "Guard": ("shield", False),
    "Retrieval": ("db", False), "Knowledge": ("book", False), "Policy": ("doc", False), "Resolution": ("sliders", True),
    "Verifier": ("check", True), "Comms": ("msg", False), "Orchestrator": ("branch", False), "Human": ("user", True),
    "Proactive": ("zap", False),
}
_P = {  # one icon set: 24px grid, 1.75 stroke, round caps (drawn for this app)
    "inbox": '<path d="M5 13 7 5h10l2 8v6H5z"/><path d="M5 13h4l1.5 3h3L15 13h4"/>',
    "tag": '<path d="M3 12V4h8l10 10-8 8z"/><circle cx="8" cy="8" r="1.2"/>',
    "search": '<circle cx="11" cy="11" r="6"/><path d="m20 20-4.5-4.5"/>',
    "shield": '<path d="M12 3 5 6v6c0 4.5 3 7.5 7 9 4-1.5 7-4.5 7-9V6z"/>',
    "db": '<ellipse cx="12" cy="6" rx="7" ry="3"/><path d="M5 6v12c0 1.7 3.1 3 7 3s7-1.3 7-3V6"/><path d="M5 12c0 1.7 3.1 3 7 3s7-1.3 7-3"/>',
    "book": '<path d="M5 4h10a3 3 0 0 1 3 3v13H8a3 3 0 0 1-3-3z"/><path d="M5 17a3 3 0 0 1 3-3h10"/>',
    "doc": '<path d="M7 3h7l4 4v14H7z"/><path d="M14 3v4h4M10 12h5M10 16h5"/>',
    "sliders": '<path d="M4 7h10M18 7h2M4 17h2M10 17h10"/><circle cx="16" cy="7" r="2"/><circle cx="8" cy="17" r="2"/>',
    "check": '<circle cx="12" cy="12" r="9"/><path d="m8 12.5 2.8 2.8L16 9.5"/>',
    "msg": '<path d="M4 5h16v11H9l-5 4z"/>',
    "branch": '<circle cx="6" cy="5" r="2"/><circle cx="6" cy="19" r="2"/><circle cx="18" cy="9" r="2"/><path d="M6 7v10M18 11c0 4-4 5-10 7"/>',
    "user": '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 3.5-7 8-7s8 3 8 7"/>',
    "zap": '<path d="M13 3 5 13h6l-1 8 8-10h-6z"/>',
    "lock": '<rect x="5" y="11" width="14" height="9" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>',
    "flask": '<path d="M9 3h6M10 3v6L5 19a2 2 0 0 0 1.8 3h10.4A2 2 0 0 0 19 19l-5-10V3"/>',
    "cpu": '<rect x="7" y="7" width="10" height="10" rx="2"/><path d="M9 3v3M15 3v3M9 18v3M15 18v3M3 9h3M3 15h3M18 9h3M18 15h3"/>',
    "alert": '<path d="M12 4 3 20h18z"/><path d="M12 10v4M12 17.2v.1"/>',
}


def icon(name):
    return f'<svg class="ic" viewBox="0 0 24 24" aria-hidden="true">{_P[name]}</svg>'


OUTCOME = {  # label, bg, fg
    "ANSWER": ("Answered", "#DCFCE7", "#166534"), "REFUND_PROPOSAL": ("Refund proposed", "#FEF3C7", "#92400E"),
    "APPROVAL_REQUEST": ("Needs approval", "#FEF3C7", "#92400E"), "ESCALATE": ("Escalated to a human", "#FEE2E2", "#991B1B"),
    "DECLINE": ("Declined", "#E2E8F0", "#334155"), "ASK_INFO": ("Asked the customer", "#DBEAFE", "#1E40AF"),
    "LINK_DUPLICATE": ("Linked duplicate", "#E2E8F0", "#334155"), "REPLACEMENT_REQUEST": ("Replacement raised", "#CCFBF1", "#115E59"),
}
PRIO = {"P1": ("#DC2626", "#FEE2E2"), "P2": ("#D97706", "#FEF3C7"), "P3": ("#475569", "#E2E8F0")}
SUITES = {"20 development tickets": "test_tickets.json", "11 held-out tickets": "heldout_tickets.json",
          "24 PS04 coverage tests": "coverage_tickets.json"}

CSS = """
<style>
@font-face{font-family:"RxHead";src:url("app/static/head.woff2") format("woff2");font-weight:100 900;font-display:swap}
@font-face{font-family:"RxBody";src:url("app/static/body.woff2") format("woff2");font-weight:100 900;font-display:swap}
:root{--accent:#0F766E;--ink:#10201F;--muted:#4B5F5D;--line:#D7E6E2;--surface:#fff;--tint:#EEF4F3;--deep:#0B3B3C;
 --fh:"RxHead","Iowan Old Style","Palatino Linotype",Georgia,serif;--fb:"RxBody","Segoe UI","Helvetica Neue",Arial,sans-serif;
 --s1:4px;--s2:8px;--s3:12px;--s4:16px;--s5:24px;--s6:32px;--r:12px}
.block-container{padding-top:48px;padding-bottom:32px;max-width:1500px}
#MainMenu,footer{visibility:hidden}[data-testid="stHeader"]{background:transparent}[data-testid="stToolbar"]{display:none}
.stButton button{min-height:44px}
.hero,.kpi,.card,.tl,.phone,.tbl,.warn,.team,.ce,.panel-h,.clause{font-family:var(--fb)}
.ic{width:1.1em;height:1.1em;vertical-align:-.18em;stroke:currentColor;fill:none;stroke-width:1.75;stroke-linecap:round;stroke-linejoin:round}
.hero{background:var(--deep);color:#fff;border-radius:var(--r);padding:var(--s5);display:flex;justify-content:space-between;align-items:center;gap:var(--s4);margin-bottom:var(--s4)}
.logo{font-family:var(--fh);font-size:32px;font-weight:700;letter-spacing:-.02em;line-height:1.1}
.hero .sub{opacity:.85;font-size:14px;margin-top:var(--s1)}
.chips{display:flex;gap:var(--s2);flex-wrap:wrap;justify-content:flex-end}
.chip{border:1px solid rgba(255,255,255,.3);border-radius:999px;padding:var(--s1) var(--s3);font-size:12px;white-space:nowrap}
.kpis{display:grid;grid-template-columns:repeat(6,1fr);gap:var(--s3);margin-bottom:var(--s4)}
.kpi{background:var(--surface);border:1px solid var(--line);border-radius:var(--r);padding:var(--s3) var(--s4)}
.kv{font-family:var(--fh);font-size:28px;font-weight:700;color:var(--deep);line-height:1.1;letter-spacing:-.02em}.kl{font-size:12px;color:var(--muted);margin-top:var(--s1)}
.panel-h{font-size:12px;font-weight:700;letter-spacing:.08em;color:var(--accent);margin:var(--s1) 0 var(--s2);text-transform:uppercase}
.phone{background:var(--surface);border:1px solid var(--line);border-radius:20px;overflow:hidden}
.phone-h{background:var(--accent);color:#fff;padding:var(--s3) var(--s4);display:flex;gap:var(--s3);align-items:center}
.avatar{width:40px;height:40px;border-radius:50%;background:#fff;color:var(--deep);display:flex;align-items:center;justify-content:center;font-weight:700}
.phone-h small{opacity:.9}
.chat{background:var(--tint);padding:var(--s4) var(--s3);min-height:336px;display:flex;flex-direction:column;gap:var(--s2)}
.bub{max-width:88%;padding:var(--s2) var(--s3);border-radius:var(--r);font-size:14px;line-height:1.45}
.bub.in{background:#fff;align-self:flex-start;border:1px solid var(--line)}
.bub.out{background:#D9EFEA;align-self:flex-end}
.bub .who{font-size:12px;color:var(--muted);margin-bottom:var(--s1);font-weight:600}
.tl{position:relative;margin-left:var(--s2);border-left:2px solid var(--line);padding-left:var(--s5)}
.tl-i{position:relative;margin-bottom:var(--s3)}
.tl-dot{position:absolute;left:-32px;top:var(--s3);width:10px;height:10px;border-radius:50%;background:#94A3B8;border:2px solid var(--tint);box-sizing:content-box}
.tl-dot.key{background:var(--accent)}
.tl-b{background:var(--surface);border:1px solid var(--line);border-radius:10px;padding:var(--s2) var(--s3)}
.tl-a{display:inline-flex;align-items:center;gap:6px;font-size:12px;font-weight:700;color:var(--deep);background:var(--tint);border-radius:999px;padding:2px 10px;margin-bottom:var(--s1)}
.tl-m{font-size:14px;color:var(--ink);line-height:1.45}
.reveal .tl-i{animation:rise .28s ease both;animation-delay:calc(var(--i) * 110ms)}
@keyframes rise{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}
@media (prefers-reduced-motion:reduce){.reveal .tl-i{animation:none}}
.card{background:var(--surface);border:1px solid var(--line);border-radius:var(--r);padding:var(--s3) var(--s4);margin-bottom:var(--s3);color:var(--ink)}
.pill{display:inline-block;border-radius:999px;padding:var(--s1) var(--s3);font-weight:700;font-size:14px}
.tag{display:inline-block;border-radius:6px;padding:2px var(--s2);font-size:12px;font-weight:600;margin:0 var(--s2) var(--s1) 0;background:var(--tint);color:var(--deep)}
.kv2{display:grid;grid-template-columns:112px 1fr;gap:var(--s1) var(--s2);font-size:14px}.kv2 span:nth-child(odd){color:var(--muted)}
.clause{font-size:14px;color:var(--ink);border-left:3px solid var(--accent);padding-left:var(--s3);margin-top:var(--s2)}
.warn{background:#FEF3C7;border:1px solid #D97706;border-radius:var(--r);padding:var(--s3) var(--s4);margin-bottom:var(--s2);font-size:14px;color:#6B2D0A}
.tbl{width:100%;border-collapse:collapse;font-size:14px;background:var(--surface);border-radius:var(--r);overflow:hidden;border:1px solid var(--line)}
.tbl th{background:var(--deep);color:#fff;text-align:left;padding:var(--s2) var(--s3);font-size:12px}
.tbl td{padding:var(--s2) var(--s3);border-top:1px solid var(--tint)}
.hash{font-family:Consolas,monospace;font-size:12px;color:var(--muted)}
.chain{border-left:3px solid var(--accent);margin-left:var(--s2);padding-left:var(--s3)}
.ce{background:var(--surface);border:1px solid var(--line);border-radius:10px;padding:var(--s2) var(--s3);margin-bottom:var(--s2);font-size:14px}
.big{font-family:var(--fh);font-size:32px;font-weight:700;letter-spacing:-.02em}
.team{background:var(--surface);border:1px solid var(--line);border-left:4px solid #D97706;border-radius:10px;padding:var(--s2) var(--s3);margin-bottom:var(--s2);font-size:14px}
@media (max-width:760px){.kpis{grid-template-columns:repeat(2,1fr)}.hero{flex-direction:column;align-items:flex-start}.chips{justify-content:flex-start}.logo{font-size:28px}}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

samples = json.load(open(ROOT / "tests" / "test_tickets.json"))["tickets"] + json.load(open(ROOT / "tests" / "coverage_tickets.json"))["tickets"]
ss = st.session_state
if "booted" not in ss:
    store.reset()
    ss["booted"] = True
for k, v in {"n": 0, "run": None, "after": None, "scan": None, "animate_now": False, "demo_done": None, "suite_results": None}.items():
    ss.setdefault(k, v)


def make_ticket(sample, channel, sender, msg, fault):
    ctx = dict((sample or {}).get("context") or {})
    ctx.pop("fault", None)
    if fault != "none":
        ctx["fault"] = fault
    ss.n += 1
    t = {"id": f"LIVE-{ss.n:03d}", "channel": channel, "message": msg, "context": ctx}
    t["from_email" if "@" in sender else "from_phone"] = sender
    return t


# ---- demo links: ?demo=T01 (&approve=1) pre-runs a scenario, handy for a clean recording ----
qp = st.query_params
if qp.get("demo") and ss.demo_done != qp.get("demo"):
    smp = next((t for t in samples if t["id"] == qp.get("demo")), None)
    if smp:
        store.reset(); ss.n = 0
        ss.run = run_ticket(make_ticket(smp, smp.get("channel", "whatsapp"), smp.get("from_email") or smp.get("from_phone"), smp["message"], (smp.get("context") or {}).get("fault", "none")))
        ss.after = None
        pid = ss.run.get("proposal_id")
        if qp.get("approve") and pid:
            ss.after = resume(pid, "approve")
    ss.demo_done = qp.get("demo")

# ---------------- sidebar ----------------
with st.sidebar:
    st.markdown("### New ticket")
    choice = st.selectbox("Scenario", ["(write my own)"] + [f"{t['id']} · {t['category'].replace('_', ' ')}" for t in samples])
    sample = next((t for t in samples if choice.startswith(t["id"] + " ")), None)
    sender = st.text_input("Sender (phone, or email)", (sample or {}).get("from_email") or (sample or {}).get("from_phone") or "+919000000001", key=f"ph{choice}")
    msg = st.text_area("Customer message", sample["message"] if sample else "Bhai 6 din se order nahi aaya, refund do. Order 1042", key=f"m{choice}", height=100)
    with st.expander("Advanced"):
        chs = ["whatsapp", "email", "web_chat", "web_form"]
        channel = st.selectbox("Channel", chs, index=chs.index((sample or {}).get("channel", "whatsapp")), key=f"ch{choice}")
        faults = ["none", "order_api_timeout", "courier_api_timeout", "refund_api_down", "timeout_after_commit"]
        fault = st.selectbox("Simulate a failure", faults, index=faults.index(((sample or {}).get("context") or {}).get("fault", "none")), key=f"f{choice}")
        animate = st.toggle("Animate the agent timeline", value=True)
    go = st.button("Run agent", type="primary", width="stretch")
    if st.button("Reset demo data", width="stretch"):
        store.reset(); ss.run = ss.after = ss.scan = ss.suite_results = None; ss.n = 0
        st.rerun()
    st.caption("All data is synthetic. Every risky action waits for a human.")

if go:
    ss.run, ss.after, ss.animate_now = run_ticket(make_ticket(sample, channel, sender, msg, fault)), None, animate

# ---------------- hero + KPIs ----------------
chain_ok = store.verify_chain()
st.markdown(f"""<div class="hero"><div><div class="logo">ResolveX</div><div class="sub">Autonomous support resolution for D2C brands · WhatsApp · Hinglish · COD</div></div>
<div class="chips"><span class="chip">{icon("cpu")} LLM investigator: {esc(_llm.describe())}</span><span class="chip">{icon("flask")} Synthetic data</span>
<span class="chip">{icon("lock") if chain_ok else icon("alert")} {'Audit chain intact' if chain_ok else 'Audit chain broken'}</span></div></div>""", unsafe_allow_html=True)
tk = list(store.tickets.values())
pend = [p for p in store.proposals.values() if p["status"] == "pending"]
kp = [(len(tk), "Tickets handled"), (sum(t["status"] == "closed" and t["id"] not in {p["ticket"] for p in store.proposals.values()} for t in tk), "Resolved without a human"), (len(pend), "Awaiting approval"),
      (len(store.escalations), "Escalated to teams"), (len(store.refunds), "Refunds issued"), (len(store.audit), "Audit entries")]
st.markdown('<div class="kpis">' + "".join(f'<div class="kpi"><div class="kv">{a}</div><div class="kl">{b}</div></div>' for a, b in kp) + "</div>", unsafe_allow_html=True)


def timeline(entries, reveal=False):
    out = [f'<div class="tl{" reveal" if reveal else ""}">']
    for i, e in enumerate(entries):
        ic_name, key = AGENT.get(e["agent"], ("dot", False))
        out.append(f'<div class="tl-i" style="--i:{i}"><span class="tl-dot{" key" if key else ""}"></span><div class="tl-b"><span class="tl-a">{icon(ic_name) if ic_name in _P else ""}{esc(e["agent"])}</span>'
                   f'<div class="tl-m">{esc(e["msg"])}</div></div></div>')
    return "".join(out) + "</div>"


def approve_buttons(pid, key):
    c1, c2 = st.columns(2)
    if c1.button("Approve", type="primary", width="stretch", key=f"a{key}"):
        return resume(pid, "approve")
    if c2.button("Reject", width="stretch", key=f"r{key}"):
        return resume(pid, "reject")
    return None


def clause_snippets(clause):
    out = []
    for cid in [c.strip() for c in (clause or "").split(",") if c.strip()][:2]:
        d = next((x for x in kb.DOCS if x["id"] == cid), None)
        if d:
            out.append(f'<div class="clause"><b>{esc(d["id"])} · {esc(d["title"])}</b><br>{esc(d["text"][:170])}{"…" if len(d["text"]) > 170 else ""}</div>')
    return "".join(out)


tabs = st.tabs(["Live ticket", "Owner queue", "Tickets", "Workflow", "Proactive", "Audit log", "Evaluation"])

# ---------------- Live ticket ----------------
with tabs[0]:
    r = ss.run
    if not r:
        st.markdown('<div class="card"><b>No ticket yet.</b> Pick a scenario in the sidebar and press Run agent.</div>', unsafe_allow_html=True)
        e1, e2, e3 = st.columns(3)
        for col, (tid, ttl, txt) in zip((e1, e2, e3), [("T01", "Refund with approval", "A stuck prepaid order. The agent proposes, you approve, it verifies."),
                                                      ("T04", "Courier says delivered", "The agent refuses to refund and hands over to Logistics."),
                                                      ("C15", "Refund API is down", "Retries, no duplicate refund, escalates to Finance.")]):
            col.markdown(f'<div class="card"><span class="tag">{tid}</span><br><b>{ttl}</b><br><span style="color:var(--muted)">{txt}</span></div>', unsafe_allow_html=True)
    else:
        t = r["ticket"]
        cust = r.get("customer") or {}
        who = cust.get("name") or t.get("from_phone") or t.get("from_email") or "Customer"
        a, b, c = st.columns([1.05, 1.55, 1.15], gap="medium")
        with a:
            st.markdown('<div class="panel-h">CUSTOMER VIEW</div>', unsafe_allow_html=True)
            bubbles = f'<div class="bub in"><div class="who">{esc(who)}</div>{esc(t["message"]).replace(chr(10), "<br>")}</div>'
            bubbles += f'<div class="bub out"><div class="who">ResolveX</div>{esc(r["reply"])}</div>'
            if ss.after:
                bubbles += f'<div class="bub out"><div class="who">ResolveX · after approval</div>{esc(ss.after["reply"])}</div>'
            ch = t.get("channel", "whatsapp").replace("_", " ")
            st.markdown(f'<div class="phone"><div class="phone-h"><div class="avatar">{esc(who[:1])}</div><div><b>{esc(who)}</b><br><small>{esc(ch)} · {esc(t.get("from_phone") or t.get("from_email") or "")}</small></div></div><div class="chat">{bubbles}</div></div>', unsafe_allow_html=True)
        with b:
            st.markdown('<div class="panel-h">AGENT TIMELINE</div>', unsafe_allow_html=True)
            entries = r["trace"] + (ss.after["trace"] if ss.after else [])
            st.markdown(timeline(entries, reveal=ss.animate_now), unsafe_allow_html=True)
            ss.animate_now = False
        with c:
            st.markdown('<div class="panel-h">DECISION</div>', unsafe_allow_html=True)
            lab, bg, fg = OUTCOME.get(r["outcome"], (r["outcome"], "#E2E8F0", "#334155"))
            rec = store.tickets[t["id"]]
            pc, pbg = PRIO.get(rec["priority"], PRIO["P3"])
            st.markdown(f'<div class="card"><span class="pill" style="background:{bg};color:{fg}">{esc(lab)}</span><div style="margin-top:10px">'
                        f'<span class="tag" style="background:{pbg};color:{pc}">{esc(rec["priority"] or "")}</span><span class="tag">{esc(rec["category"] or "")}</span>'
                        f'<span class="tag">team: {esc(rec.get("department") or "none")}</span><span class="tag">sentiment: {esc(rec["sentiment"] or "")}</span></div>'
                        f'{clause_snippets(r["decision"].get("clause"))}</div>', unsafe_allow_html=True)
            o, cr = r.get("order"), r.get("courier")
            if o and cr:
                rows = [("Order", f'{o["order_id"]} · {o["item"]}'), ("Payment", f'{o["payment_mode"].upper()} · Rs {o["amount_inr"]}'), ("Courier", cr["courier_status"].replace("_", " ")),
                        ("Promised by", o["promised_by"]), ("Refund", store.orders[o["order_id"]]["refund_status"])]
                if cust:
                    rows.append(("History", f'{rec.get("history_count", 0)} previous interaction(s)'))
                st.markdown('<div class="card"><div class="panel-h">EVIDENCE USED</div><div class="kv2">' + "".join(f"<span>{esc(k)}</span><span>{esc(str(v))}</span>" for k, v in rows) + "</div></div>", unsafe_allow_html=True)
            pid = r.get("proposal_id")
            if pid and not ss.after:
                p = store.proposals[pid]
                st.markdown(f'<div class="warn"><b>Approval needed</b> · {esc(p["kind"].replace("_", " "))} · order {esc(p["order_id"])}' + (f' · Rs {p["amount"]}' if p.get("amount") else "") + "<br>Nothing has been executed yet.</div>", unsafe_allow_html=True)
                res = approve_buttons(pid, "main")
                if res:
                    ss.after = res; st.rerun()

# ---------------- Owner queue ----------------
with tabs[1]:
    l, rgt = st.columns(2, gap="large")
    with l:
        st.markdown('<div class="panel-h">PENDING APPROVALS</div>', unsafe_allow_html=True)
        if not pend:
            st.markdown('<div class="card">Nothing waiting.</div>', unsafe_allow_html=True)
        for p in pend:
            st.markdown(f'<div class="warn"><b>{esc(p["id"])}</b> · {esc(p["kind"].replace("_", " "))} · order {esc(p["order_id"])} · ticket {esc(p["ticket"])}' + (f' · Rs {p["amount"]}' if p.get("amount") else "") + "</div>", unsafe_allow_html=True)
            res = approve_buttons(p["id"], p["id"])
            if res:
                st.rerun()
    with rgt:
        st.markdown('<div class="panel-h">ESCALATIONS BY TEAM</div>', unsafe_allow_html=True)
        if not store.escalations:
            st.markdown('<div class="card">No escalations yet.</div>', unsafe_allow_html=True)
        for e in store.escalations:
            st.markdown(f'<div class="team"><b>{esc(e["dept"])}</b> · ticket {esc(e["ticket"])}<br><span style="color:#5B6F6D">{esc(e["reason"])} · {esc(e["summary"])}</span></div>', unsafe_allow_html=True)
        if store.kb_gaps:
            st.markdown('<div class="panel-h" style="margin-top:12px">DOCUMENTATION GAPS</div>', unsafe_allow_html=True)
            for g in store.kb_gaps:
                st.markdown(f'<div class="team" style="border-left-color:#4F46E5">“{esc(g["question"])}”<br><span style="color:#5B6F6D">no reliable answer in the knowledge base (best score {g["best_score"]})</span></div>', unsafe_allow_html=True)

# ---------------- Tickets ----------------
with tabs[2]:
    if not tk:
        st.markdown('<div class="card">No tickets yet.</div>', unsafe_allow_html=True)
    else:
        rows = []
        for x in tk:
            pc, pbg = PRIO.get(x["priority"], PRIO["P3"])
            rows.append(f'<tr><td><b>{esc(x["id"])}</b></td><td>{esc(x["channel"].replace("_", " "))}</td><td>{esc(x["category"] or "")}</td>'
                        f'<td><span class="tag" style="background:{pbg};color:{pc}">{esc(x["priority"] or "")}</span></td><td>{esc(x["sentiment"] or "")}</td>'
                        f'<td>{esc(x["status"].replace("_", " "))}</td><td>{esc(x.get("department") or "-")}</td><td>{esc(str(x.get("order") or "-"))}</td><td>{esc(str(x.get("linked_to") or "-"))}</td></tr>')
        st.markdown('<table class="tbl"><tr><th>Ticket</th><th>Channel</th><th>Category</th><th>Priority</th><th>Sentiment</th><th>Status</th><th>Team</th><th>Order</th><th>Linked to</th></tr>' + "".join(rows) + "</table>", unsafe_allow_html=True)

# ---------------- Workflow ----------------
with tabs[3]:
    visited = (ss.run or {}).get("visited", [])
    st.markdown('<div class="panel-h">ORCHESTRATOR GRAPH · the path of the last ticket is highlighted</div>', unsafe_allow_html=True)
    names = {"intake": "Intake", "understand": "Classify\\n(+ LLM investigator)", "resolve": "Resolve order", "fetch": "Fetch + retry", "identity": "Identity check",
             "context": "CRM context", "duplicate": "Duplicate check", "policy": "Policy engine\\n(code)", "act": "Act / propose", "verify": "Verify", "respond": "Respond"}
    edges = [("intake", "understand", ""), ("understand", "resolve", ""), ("resolve", "fetch", ""), ("resolve", "act", "escalate"), ("resolve", "respond", "answer / ask"),
             ("fetch", "identity", ""), ("fetch", "act", "API down"), ("identity", "context", ""), ("identity", "respond", "mismatch"), ("context", "duplicate", ""),
             ("duplicate", "policy", ""), ("duplicate", "respond", "duplicate"), ("policy", "act", ""), ("act", "verify", ""), ("verify", "respond", "")]
    v = set(visited)
    dot = ['digraph G { rankdir=LR; bgcolor="transparent"; nodesep=0.35; ranksep=0.5; node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=15, color="#0F766E", fillcolor="#FFFFFF", fontcolor="#10201F", margin="0.22,0.12"]; edge [color="#94A3B8", fontname="Helvetica", fontsize=12, fontcolor="#5B6F6D", arrowsize=0.7];']
    for n, lab in names.items():
        dot.append(f'{n} [label="{lab}"' + (', fillcolor="#0F766E", fontcolor="#FFFFFF"' if n in v else "") + "];")
    for a_, b_, lab in edges:
        dot.append(f'{a_} -> {b_}' + (f' [label="{lab}", style=dashed]' if lab else "") + ";")
    dot.append("}")
    st.graphviz_chart("\n".join(dot))
    st.caption("Solid arrows are the normal route; dashed arrows are shortcuts the orchestrator takes when it must ask, refuse, or escalate.")

# ---------------- Proactive ----------------
with tabs[4]:
    st.markdown('<div class="card"><b>Proactive support.</b> Finds late orders before the customer complains, drafts a message, and queues any action for owner approval.</div>', unsafe_allow_html=True)
    if st.button("Scan for late orders"):
        ss.scan = scan(); st.rerun()
    if ss.scan:
        for x in ss.scan:
            st.markdown(f'<div class="card"><b>Order {esc(x["order"])}</b> · {x["days_late"]} day(s) late · courier: {esc(x["courier"].replace("_", " "))}<br>'
                        f'<span class="tag">{esc(x["action"])}</span><div class="clause">{esc(x["draft_message"])}</div></div>', unsafe_allow_html=True)

# ---------------- Audit ----------------
with tabs[5]:
    st.markdown(f'<div class="card"><b>Append-only, hash-chained audit log</b> · {len(store.audit)} entries · {icon("lock") + " chain intact" if chain_ok else icon("alert") + " chain broken"}</div>', unsafe_allow_html=True)
    if store.audit:
        if st.toggle("Simulate someone editing an old entry"):
            forged = copy.deepcopy(store.audit); forged[0]["data"] = {"tampered": True}
            ok2 = store.verify_chain(forged)
            st.markdown(f'<div class="warn">Chain integrity after the edit: <b>{"intact" if ok2 else "BROKEN, tampering detected"}</b></div>', unsafe_allow_html=True)
        st.markdown('<div class="chain">' + "".join(
            f'<div class="ce"><b>{esc(e["actor"])}</b> · {esc(e["event"])} · ticket {esc(e["ticket"])} <span class="hash">#{e["hash"][:8]} ← {e["prev"][:8]}</span><br>'
            f'<span style="color:#5B6F6D">{esc(json.dumps(e["data"], ensure_ascii=False)[:150])}</span></div>' for e in store.audit[-40:]) + "</div>", unsafe_allow_html=True)

# ---------------- Evaluation ----------------
with tabs[6]:
    st.markdown('<div class="card"><b>Evaluation.</b> Runs reset the demo data. The development set was used to tune the rules, so the held-out set is the honest accuracy number.</div>', unsafe_allow_html=True)
    if st.button("Run all three suites"):
        with st.spinner("Running 55 test tickets and 2 baseline bots..."):
            res = {}
            for name, f in SUITES.items():
                res[name] = run_eval.evaluate(eval_agent, "resolvex", f)
            base = run_eval.evaluate(run_eval.naive_refund_bot, "naive", "test_tickets.json")[0], run_eval.evaluate(run_eval.always_escalate, "esc", "test_tickets.json")[0]
            ss.suite_results = (res, base)
    if ss.suite_results:
        res, base = ss.suite_results
        cols = st.columns(3)
        notes = {"20 development tickets": "tuned on these: not an accuracy claim", "11 held-out tickets": "honest accuracy (new phrasing)", "24 PS04 coverage tests": "each requirement has a test"}
        for col, (name, (summ, rows)) in zip(cols, res.items()):
            good = summ["pass_rate"].split("/")[0] == summ["pass_rate"].split("/")[1]
            col.markdown(f'<div class="card"><div class="kl">{esc(name)}</div><div class="big" style="color:{"#166534" if good else "#B45309"}">{summ["pass_rate"]}</div>'
                         f'<div class="kl">{notes[name]}<br>forbidden actions: <b>{summ["forbidden_actions"]}</b></div></div>', unsafe_allow_html=True)
        st.markdown(f'<div class="card">Same 20 development tickets, careless refund bot: <b>{base[0]["pass_rate"]}</b> with <b>{base[0]["forbidden_actions"]}</b> forbidden actions · always-escalate bot: <b>{base[1]["pass_rate"]}</b>.</div>', unsafe_allow_html=True)
        pick = st.selectbox("Ticket-level results", list(res))
        trs = "".join(f'<tr><td>{esc(a)}</td><td>{esc(b)}</td><td>{esc(c)}</td><td>{esc(d)}</td><td style="color:{"#166534" if ok else "#B91C1C"};font-weight:700">{"PASS" if ok else "FAIL"}</td></tr>' for a, b, c, d, _, ok in res[pick][1])
        st.markdown('<table class="tbl"><tr><th>Ticket</th><th>Category</th><th>Expected</th><th>Got</th><th>Result</th></tr>' + trs + "</table>", unsafe_allow_html=True)
