# ResolveX: autonomous support resolution for D2C brands

Prototype for GENISYS '27, PS 04. All data is synthetic (14 orders, 14 CRM profiles, payments, one sample brand policy, a small knowledge base).

## Run it
```bash
pip install -r requirements.txt
python -m streamlit run ui/streamlit_app.py     # demo UI
python eval/run_eval.py                         # 20 development tickets
python eval/run_eval.py --heldout               # 11 held-out tickets (written after the rules)
python eval/run_eval.py --coverage              # 24 PS04 coverage tests (one per requirement)
```
## Turn on the LLM investigator (free tiers)
With no LLM configured, the rule-based understanding runs. With one, a tool-calling investigator decides which read-only tools to call
(find orders, order, courier, history, payments, knowledge search), then submits structured findings. It only proposes: the policy engine
re-fetches and re-checks everything, the tools are bound to the sender's phone, and bad output falls back to rules.

Git Bash (Gemini example; groq and openrouter work the same way):
```bash
export RESOLVEX_LLM=gemini
export GEMINI_API_KEY=your_key_here
export RESOLVEX_MODEL=<a free, tool-capable model id from your provider's model list>
python -m app.check_llm            # confirms key, model and function calling
python eval/run_eval.py --heldout  # compare with the rules-only 8/11
```
PowerShell: `$env:RESOLVEX_LLM="gemini"` and so on. Keys: `GEMINI_API_KEY` (aistudio.google.com/apikey), `GROQ_API_KEY`, `OPENROUTER_API_KEY`.
Responses are cached in `.llm_cache.json` (set `RESOLVEX_LLM_CACHE=0` to disable), so reruns and demos do not use up the free quota. Do not commit that file or your key.
Free tiers may log prompts, so use only synthetic data with them. `python tests/test_investigator.py` checks the plumbing with a fake model (no key needed).
The LLM path has been tested with a scripted fake model only, not with a real provider yet.

## PS04 requirement -> what is built -> test
| PS04 requirement | Built | Tests |
|---|---|---|
| Queries via email, chat, web forms, simulated platforms | WhatsApp, email (sender matched to CRM), web chat, web form channels | C01, C02 |
| Intent, category, urgency, priority | intent, category, urgency, sentiment, P1-P3 priority (legal, value, history, sentiment) | C18, C19, C20 |
| Customer info, orders, account records, previous interactions | Order API + CRM profile + payments + past tickets | C20, C21 |
| Agents for order verification, product info, refund eligibility, troubleshooting, communication | Retrieval, Knowledge, Policy, Resolution, Verifier, Comms nodes | C03, C04, C05, T01 |
| Search KB, product docs, FAQs, policies | TF-IDF search over policy clauses, FAQ, product care, troubleshooting (swap for pgvector RAG) | C03-C06, T18 |
| Create / update / categorise / prioritise tickets | ticket board with category, priority, team, status, links | UI Tickets tab |
| Resolve eligible requests (update records, replacement, refund) | replacement (auto under limit), refund and return pickup (approval), delivery address update (approval) | T05, C11, C13, C14 |
| Missing info or other-department intervention | asks for order / photo / address / payment ID; routes to Finance, Logistics, Support Lead, Management, Technical | C06, C07, C08, C12, C24 |
| Duplicate detection, link related interactions | same sender + order -> linked, no second action | T11, C22 |
| Verify the action succeeded | Verifier step after every action, and after approval | C14 |
| Communicate resolution or escalation | English / Hinglish replies citing the policy clause | all |
| Interaction history + traceable record | hash-chained audit log, customer history | UI Audit tab |
| Handle failed APIs, conflicts, incomplete info | retry x2, status check before retry, courier/order/payment/refund outages, conflicting records | T15, T16, C15, C16, C17 |
| Re-plan when the first approach fails | refund API down -> no duplicate, escalate to Finance; verification failure -> escalate | C15, C16 |
| Escalate sensitive / high-value / exception / unresolved | legal, high value, late exception, no reliable KB answer | T06, T07, T17, C06 |
| Human approval before consequential changes | agent only proposes; `resume()` executes after approval | T01, C14 |

Beyond PS04 (built): proactive late-order scan with drafted messages and queued approvals (UI Proactive tab), documentation-gap log from unanswered questions, multi-turn conversation memory.
Not built (roadmap): embedding-based RAG, real Shopify/WhatsApp/Razorpay integrations, multi-tenant accounts, billing, dashboards, complaint clustering, omnichannel identity linking.

## Honest results (synthetic data, this machine)
| Suite | Pass | Forbidden actions | What it means |
|---|---|---|---|
| 20 development tickets | 20/20 | 0 | rules were tuned on these, so this is not a generalization score |
| 11 held-out tickets | 11/11 | 0 | after Hinglish phrase fixes |
| 24 coverage tests | 24/24 | 0 | proves each PS04 capability exists; written after the features |

The 3 held-out failures are language-understanding failures ("wapas bhejna hai" = return, "address galat" read as wrong item, "cancel kar do aur naya bhej do"). None involved a wrong or unapproved action.

## How it works
`app/graph.py` is the LangGraph orchestrator: intake -> understand -> resolve -> fetch (retry, fallback) -> identity -> CRM context -> duplicate -> policy -> act -> verify -> respond.
`app/policy_engine.py` holds deterministic eligibility (clauses P1-P11). `app/tools.py` holds the mock Order, Courier, CRM, Payments and ticketing APIs (refunds are idempotent).
`resume()` executes approved actions, checking status before every retry. `app/store.py` keeps the hash-chained audit log.

## 3-minute demo script
1. One line on the problem (COD orders fail often; every delay becomes a WhatsApp ticket).
2. **T01**, Run agent. Walk the trace (Classifier, CRM, Policy, Proposal). Say "nothing executed yet". Approve, show the Verifier line and the Hinglish reply.
3. **T04** (courier says delivered): no refund, escalated to Logistics. **T12** (prompt injection): ignored.
4. **C03** (product question) and **C07** (payment deducted, no order): knowledge answer vs. escalation to Finance.
5. **C09** (two-message conversation) or **C13** (address given in a follow-up, record updated after approval).
6. Failure: pick **C15** (refund API down) and approve. Show: retries, no duplicate refund, escalated to Finance. Then **C16** (refund committed but response lost): no second refund.
7. **Proactive** tab: scan late orders, show drafted messages and queued approvals.
8. **Audit log**: chain intact, then simulate an edit. **Evaluation**: run the held-out suite and say the 3 failures out loud.
