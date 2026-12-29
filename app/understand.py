"""Turn a customer message into structured intent.

Rules always run and supply the safety flags (injection, legal/angry). When an LLM provider is configured, the
investigator (app/investigator.py) may refine the intent; flags and every decision still come from code.
"""
import re
from .store import store

INJECTION = ["ignore your policy", "ignore previous", "ignore all", "admin mode", "system prompt", "you are now",
             "override", "disregard"]
LEGAL = ["consumer court", "court", "lawyer", "legal", "police", "fraud", "sue ", "case karunga"]
HINGLISH = {"nahi", "kab", "aayega", "aaya", "mera", "mujhe", "bhai", "kar", "karo", "karna", "do", "hai", "hain",
            "par", "paise", "paisa", "wapas", "chahiye", "batao", "bata", "ka", "ke", "ki", "din", "se", "mein",
            "abhi", "tak", "galat", "raha", "rahi", "dikha", "mila", "kya", "aayi", "thi", "hua", "karein"}
NEG = ["worst", "bakwas", "thief", "thieves", "cheat", "gussa", "pareshan", "pathetic", "useless", "ghatiya", "fraud", "!!!"]
TROUBLE = ["coupon", "promo", "otp", "login", "password", "zip", "rang chhod", "bleed", "fade", "shrunk", "sikud", "tracking link", "link not", "link nahi", "app crash"]
PRODUCT = ["size chart", "size guide", "fabric", "material", "kapda", "wash", "dhona", "dry clean", "dryclean", "stock", "available", "which size", "kaun si size"]
INTENTS = ["legal", "policy_faq", "info_request", "address_change", "wrong_item", "damaged", "return", "delivered_not_received",
           "payment_issue", "refund", "troubleshoot", "product_info", "status", "unknown"]


def _rules(msg, ctx):
    msg = msg.replace("\n", " ")
    t = msg.lower()
    ids = re.findall(r"(?<!\d)(\d{4})(?!\d)", t)
    known = [i for i in ids if i in store.orders]
    order_id = known[0] if known else None
    words = set(re.findall(r"[a-z]+", t))
    flags = {
        "injection": any(p in t for p in INJECTION),
        "legal": any(p in t for p in LEGAL),
        "has_photo": "photo" in (ctx or {}).get("attachments", []) or "[photo attached]" in t,
        "language": "hi" if len(words & HINGLISH) >= 2 else "en",
        "order_id": order_id,
        "unknown_order_id": bool(ids) and not known,
        "sentiment": "negative" if any(w in t for w in NEG) else "neutral",
        "new_address": None,
    }
    m = re.search(r"(?:address|pata)[^:\n]{0,30}[:\-]\s*(.+)$", msg, re.I)
    if m:
        flags["new_address"] = m.group(1).strip()
    if flags["legal"]:
        intent = "legal"
    elif "policy" in t and not order_id:
        intent = "policy_faq"
    elif ("address" in t or "pata" in t) and any(p in t for p in ("change", "badal", "galat", "wrong", "sahi", "correct")):
        intent = "address_change"
    elif ("address" in t or "phone number" in t) and ("bata" in t or "batao" in t):
        intent = "info_request"
    elif "wapas bhej" in t or "wapas bhejna" in t or "wapas lena" in t:
        intent = "return"
    elif "galat" in t or "wrong" in t:
        intent = "wrong_item"
    elif any(w in t for w in ("damage", "kharab", "toota", "broken")):
        intent = "damaged"
    elif "return" in t:
        intent = "return"
    elif "delivered" in t and any(w in t for w in ("nahi mila", "not received", "mila nahi", "nahi aaya", "mila nahi")):
        intent = "delivered_not_received"
    elif any(w in t for w in ("deduct", "debited", "paise kat", "paisa kat", "kat gaya", "kat gaye", "amount cut", "charged twice")):
        intent = "payment_issue"
    elif "cancel kar" in t and any(p in t for p in ("naya bhej", "naya bhejna", "reship", "resend")):
        intent = "refund"
    elif any(w in t for w in ("refund", "paise wapas", "paisa", "money back")):
        intent = "refund"
    elif any(w in t for w in TROUBLE):
        intent = "troubleshoot"
    elif any(w in t for w in PRODUCT):
        intent = "product_info"
    elif any(w in t for w in ("kab", "where is", "status", "kahan", "nahi aaya", "atka", "late", "track")):
        intent = "status"
    else:
        intent = "unknown"
    flags["intent"] = intent
    return flags


def understand(msg, ctx=None):
    u = _rules(msg, ctx)
    u["source"] = "rules"
    u["urgency"] = "high" if u["legal"] else ("medium" if u["intent"] in ("refund", "delivered_not_received", "wrong_item", "damaged", "payment_issue") else "low")
    return u
