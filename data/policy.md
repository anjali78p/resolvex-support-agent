# Nayra Threads: Support Policy (sample brand for the ResolveX demo)

Version 1.0. Clause IDs are cited by the agent in every answer.

**P1 Delivery times.** Metro cities 3-5 working days, other locations 5-8 working days from dispatch. An order is "late" only after its promised-by date.

**P2 Delayed or stuck prepaid orders.** If a prepaid order is not delivered and the courier shows no movement for 5 or more days past the promised date, the customer is eligible for a refund or a re-ship. The agent may only *propose* a refund (see P5).
**P2b COD orders.** No payment has been made on an undelivered COD order, so no refund is issued. Offer cancellation or a re-ship instead.

**P3 Wrong or damaged item.** Report within 48 hours of delivery with a photo. Eligible for replacement or refund. Replacements under INR 2,000 are raised automatically and the owner is notified; above that they need approval. No photo, or reported after 48 hours: needs a human decision.

**P4 Returns.** 7 days from delivery, unworn with tags, not sale items. Pickup is arranged first; refund is released only after quality check.

**P5 Refunds.** Every refund needs owner approval. Orders above INR 3,000 are high value and go to a human with priority. A refund is issued at most once per order (idempotency).

**P6 Delivered but not received.** If the courier shows delivered, no refund is made. Ask the customer to check with neighbours/building security, request proof within 48 hours, and hand over to a human. Conflicting courier vs Shopify status also goes to a human.

**P7 Privacy.** Order details are shared only with the phone number that placed the order.

**P8 Address changes.** Only before dispatch, with owner approval.

**P9 Escalation.** Abusive language, legal or consumer-court threats, and policy exceptions go to a human immediately.

**P10 System failures.** If order or courier data cannot be retrieved after 2 retries, do not guess: escalate with the ticket context.

**P11 Payment captured but no order.** Gateways usually reverse such payments in 5-7 working days. A captured payment with no matching order is sent to Finance with the payment ID for reconciliation; any refund still needs owner approval (P5).
