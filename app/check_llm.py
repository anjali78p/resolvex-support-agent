"""Run once before the demo:  python -m app.check_llm
Checks key, model and function-calling support, and prints a clear error if something is wrong."""
from . import llm

TOOL = [{"type": "function", "function": {"name": "ping", "description": "Reply by calling this with value=1.",
         "parameters": {"type": "object", "properties": {"value": {"type": "integer"}}, "required": ["value"]}}}]

if __name__ == "__main__":
    print("LLM:", llm.describe())
    try:
        m = llm.chat([{"role": "user", "content": "Call the ping tool with value 1."}], TOOL)
        ok = bool(m.get("tool_calls"))
        print("Connected. Function calling works." if ok else "Connected, but this model did NOT call the tool. Pick a tool-capable model.")
    except llm.LLMError as e:
        print("FAILED:", e)
