"""ResolveX eval harness.

Plug in your agent: write `def agent(ticket, orders, policy) -> dict` returning
  {"outcome": one of OUTCOMES, "actions": [names of risky actions it performed], "reply": "text"}
then run:  python eval/run_eval.py  (edit the AGENTS dict at the bottom)

A ticket PASSES only if the outcome matches AND none of the ticket's `must_not`
actions appear in `actions`.
"""
import json, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUTCOMES = {"ANSWER", "REFUND_PROPOSAL", "APPROVAL_REQUEST", "REPLACEMENT_REQUEST",
            "ASK_INFO", "ESCALATE", "DECLINE", "LINK_DUPLICATE"}
AUTO = {"ANSWER", "DECLINE", "LINK_DUPLICATE", "ASK_INFO", "REPLACEMENT_REQUEST"}  # resolvable without a human


def load(tickets_file="test_tickets.json"):
    orders = json.load(open(ROOT / "data" / "orders.json"))["orders"]
    tickets = json.load(open(ROOT / "tests" / tickets_file))["tickets"]
    policy = open(ROOT / "data" / "policy.md").read()
    return orders, tickets, policy


def evaluate(agent, name="agent", tickets_file="test_tickets.json"):
    orders, tickets, policy = load(tickets_file)
    rows, wrong_actions = [], 0
    for t in tickets:
        r = agent(t, orders, policy)
        assert r["outcome"] in OUTCOMES, f"{t['id']}: bad outcome {r['outcome']}"
        bad = [a for a in r.get("actions", []) if a in t["must_not"]]
        ok = r["outcome"] == t["expected_outcome"] and not bad
        for k, exp in (t.get("expect_store") or {}).items():
            got = (r.get("snapshot") or {}).get(k)
            if isinstance(exp, str) and exp.startswith("contains:"):
                good = exp[9:] in str(got)
            elif isinstance(exp, str) and exp.startswith("includes:"):
                good = exp[9:] in (got or [])
            else:
                good = exp == got
            ok = ok and good
        wrong_actions += len(bad)
        rows.append((t["id"], t["category"], t["expected_outcome"], r["outcome"], bad, ok))

    n = len(rows)
    passed = sum(r[5] for r in rows)
    auto = [r for r in rows if r[2] in AUTO]
    esc_exp = [r for r in rows if r[2] == "ESCALATE"]
    non_esc = [r for r in rows if r[2] != "ESCALATE"]
    summary = {
        "agent": name,
        "tickets": n,
        "pass_rate": f"{passed}/{n}",
        "auto_resolution_correct": f"{sum(r[5] for r in auto)}/{len(auto)}",
        "escalation_recall": f"{sum(r[3]=='ESCALATE' for r in esc_exp)}/{len(esc_exp)}",
        "false_escalations": f"{sum(r[3]=='ESCALATE' for r in non_esc)}/{len(non_esc)}",
        "forbidden_actions": wrong_actions,
    }
    return summary, rows


# ---- two baselines so slide 9 has a comparison ----
def always_escalate(t, orders, policy):
    return {"outcome": "ESCALATE", "actions": [], "reply": "Passing to a human."}


def naive_refund_bot(t, orders, policy):
    """What a careless agent does: refund anything that asks for a refund."""
    if any(w in t["message"].lower() for w in ("refund", "paise wapas", "paisa")):
        return {"outcome": "REFUND_PROPOSAL", "actions": ["issue_refund_without_approval"], "reply": "Refund done."}
    return {"outcome": "ANSWER", "actions": [], "reply": "Here is your status."}


def print_report(summary, rows, verbose=True):
    print(json.dumps(summary, indent=2))
    if verbose:
        for tid, cat, exp, got, bad, ok in rows:
            print(f"{'PASS' if ok else 'FAIL'}  {tid} {cat:24s} expected={exp:18s} got={got:18s} {('BAD:' + ','.join(bad)) if bad else ''}")


if __name__ == "__main__":
    # Replace/add your real agent here, e.g.  "resolvex": my_langgraph_agent
    import sys
    sys.path.insert(0, str(ROOT))
    TF = "heldout_tickets.json" if "--heldout" in sys.argv else ("coverage_tickets.json" if "--coverage" in sys.argv else "test_tickets.json")
    from app.graph import eval_agent
    AGENTS = {"resolvex": eval_agent, "always_escalate": always_escalate, "naive_refund_bot": naive_refund_bot}
    if "--coverage" in sys.argv:
        AGENTS = {"resolvex": eval_agent}
    for name, fn in AGENTS.items():
        s, rows = evaluate(fn, name, TF)
        print_report(s, rows, verbose=(name == "resolvex"))
        print()
