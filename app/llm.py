"""Provider-agnostic chat client for free LLM tiers (Gemini, Groq, OpenRouter). All three speak the OpenAI chat-completions format.
Plain stdlib HTTP, retries on 429/5xx, and an on-disk cache so repeated runs (and demos) do not burn the free quota."""
import os, json, hashlib, time, pathlib, urllib.request, urllib.error

ROOT = pathlib.Path(__file__).resolve().parent.parent
CACHE_FILE = ROOT / ".llm_cache.json"
PROVIDERS = {
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai", "GEMINI_API_KEY"),
    "groq": ("https://api.groq.com/openai/v1", "GROQ_API_KEY"),
    "openrouter": ("https://openrouter.ai/api/v1", "OPENROUTER_API_KEY"),
}


class LLMError(Exception):
    pass


def enabled():
    return bool(os.getenv("RESOLVEX_LLM"))


def describe():
    return f"{os.getenv('RESOLVEX_LLM')} / {os.getenv('RESOLVEX_MODEL') or 'MODEL NOT SET'}" if enabled() else "off (rule-based only)"


def _cfg():
    prov = os.getenv("RESOLVEX_LLM", "").lower()
    base, keyvar = PROVIDERS.get(prov, (None, "RESOLVEX_API_KEY"))
    base = os.getenv("RESOLVEX_LLM_BASE_URL", base)
    key, model = os.getenv(keyvar), os.getenv("RESOLVEX_MODEL")
    if not base:
        raise LLMError(f"unknown provider '{prov}': use gemini, groq or openrouter")
    if not key:
        raise LLMError(f"environment variable {keyvar} is not set")
    if not model:
        raise LLMError("environment variable RESOLVEX_MODEL is not set (pick a free, tool-capable model from your provider)")
    return base.rstrip("/"), key, model


def _cache_load():
    try:
        return json.load(open(CACHE_FILE))
    except Exception:
        return {}


def chat(messages, tools=None):
    """Returns the assistant message dict ({content, tool_calls})."""
    base, key, model = _cfg()
    payload = {"model": model, "messages": messages, "temperature": 0}
    if tools:
        payload["tools"], payload["tool_choice"] = tools, "auto"
    h = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
    use_cache = os.getenv("RESOLVEX_LLM_CACHE", "1") != "0"
    cache = _cache_load() if use_cache else {}
    if h in cache:
        return cache[h]
    req = urllib.request.Request(base + "/chat/completions", data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
    err = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                data = json.loads(r.read())
            msg = data["choices"][0]["message"]
            if use_cache:
                cache[h] = msg
                json.dump(cache, open(CACHE_FILE, "w"))
            return msg
        except urllib.error.HTTPError as e:
            body = e.read().decode(errors="ignore")[:300]
            err = f"HTTP {e.code}: {body}"
            if e.code in (429, 500, 502, 503, 504) and attempt < 2:
                time.sleep(2 ** (attempt + 1))
                continue
            raise LLMError(err)
        except Exception as e:  # network, timeout, bad JSON
            err = str(e)
            if attempt < 2:
                time.sleep(2)
                continue
    raise LLMError(err or "unknown error")
