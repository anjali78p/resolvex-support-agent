"""Knowledge search over policy clauses + FAQ + product docs + troubleshooting.
Pure-python TF-IDF so it runs anywhere. Swap for pgvector embeddings (RAG) in the full product."""
import json, math, re
from collections import Counter
from .store import ROOT
from .config import KB_MIN_SCORE

STOP = set("""a an the is are to of and in for on with my i do does how can it this that you we your please kya hai ka ke ki ko se mein
policy par ya aur karna kar sakte sakta hain ho to bhi mera mujhe hum aap batao bata hoon tha thi hota me""".split())
ALIAS = {"dho": "wash", "dhona": "wash", "dhoye": "wash", "dhulai": "wash", "washing": "wash", "washed": "wash",
         "dryclean": "dry", "kapda": "fabric", "material": "fabric", "rang": "colour", "color": "colour", "colors": "colour",
         "colours": "colour", "sizes": "size", "promo": "coupon", "code": "coupon", "codes": "coupon", "coupons": "coupon",
         "cancellation": "cancel", "charge": "charges", "fee": "charges", "paise": "payment", "ghar": "home"}


def toks(text):
    out = []
    for w in re.findall(r"[a-z0-9]+", text.lower()):
        w = ALIAS.get(w, w)
        if len(w) > 4 and w.endswith("s") and not w.endswith("ss"):
            w = w[:-1]
        if w not in STOP and len(w) > 1:
            out.append(w)
    return out


def _docs():
    docs = []
    for line in open(ROOT / "data" / "policy.md", encoding="utf-8"):
        m = re.match(r"\*\*(P\d+b?)\s+([^*]+?)\.?\*\*\s*(.*)", line.strip())
        if m:
            docs.append({"id": m.group(1), "title": m.group(2), "text": m.group(3)})
    docs += json.load(open(ROOT / "data" / "kb.json"))["entries"]
    return docs


DOCS = _docs()
_TF = [Counter(toks(d["title"] + " " + d["title"] + " " + d["title"] + " " + d["text"])) for d in DOCS]
_DF = Counter(w for tf in _TF for w in tf)
_N = len(DOCS)
_IDF = {w: math.log((1 + _N) / (1 + c)) + 1 for w, c in _DF.items()}


def _vec(tf):
    v = {w: (1 + math.log(c)) * _IDF.get(w, 1.0) for w, c in tf.items()}
    n = math.sqrt(sum(x * x for x in v.values())) or 1.0
    return {w: x / n for w, x in v.items()}


_VECS = [_vec(tf) for tf in _TF]


def search(query, k=3):
    q = _vec(Counter(toks(query)))
    scored = []
    for d, v in zip(DOCS, _VECS):
        s = sum(q[w] * v.get(w, 0.0) for w in q)
        scored.append({"id": d["id"], "title": d["title"], "text": d["text"], "score": round(s, 3)})
    scored.sort(key=lambda x: -x["score"])
    return scored[:k]


def best(query):
    hits = search(query, 1)
    return hits[0] if hits and hits[0]["score"] >= KB_MIN_SCORE else None
