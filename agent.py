"""Tool-calling loop: the model writes SQL, we run it safely, it explains the result."""
import json
import os
from datetime import date

import httpx

from db import SCHEMA, run_query

URL = "https://api.groq.com/openai/v1/chat/completions"
MAX_STEPS = 4
TOOLS = [{"type": "function", "function": {
    "name": "run_sql",
    "description": "Run one read-only SQLite SELECT on the shop database.",
    "parameters": {"type": "object", "properties": {"sql": {"type": "string"}},
                   "required": ["sql"]}}}]


class AgentError(Exception):
    pass


def call_llm(messages):
    key = os.getenv("GROQ_API_KEY")
    if not key:
        raise AgentError("GROQ_API_KEY is missing. Add it to your .env file.")
    try:
        res = httpx.post(URL, timeout=60, headers={"Authorization": f"Bearer {key}"}, json={
            "model": os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"),
            "messages": messages, "tools": TOOLS, "temperature": 0})
    except httpx.HTTPError:
        raise AgentError("Could not reach Groq. Check your internet connection.")
    if res.status_code == 429:
        raise AgentError("Free-tier rate limit reached. Wait a minute and ask again.")
    if res.status_code != 200:
        raise AgentError(f"Groq returned error {res.status_code}: {res.text[:200]}")
    return res.json()["choices"][0]["message"]


def ask(question, history=(), llm=call_llm, query=run_query):
    system = (f"You answer questions about a small shop. Today is {date.today()}. "
              f"Prices are in Philippine pesos. Schema:\n{SCHEMA}\n"
              "Always get numbers with run_sql, never guess. Select a label column first "
              "and a numeric column last. Reply in 1-3 plain sentences without tables. "
              "If the data cannot answer the question, say so. "
              "Earlier turns are context for follow-ups; run a new query for new numbers.")
    messages = [{"role": "system", "content": system}]
    for turn in history:
        messages.append({"role": "user", "content": turn["question"]})
        messages.append({"role": "assistant",
                         "content": f"{turn['answer']}\nSQL used: {turn['sql']}"})
    messages.append({"role": "user", "content": question})
    sql, data = None, None
    for _ in range(MAX_STEPS):
        msg = llm(messages)
        calls = msg.get("tool_calls")
        if not calls:
            return {"answer": msg.get("content") or "No answer.", "sql": sql, "data": data}
        messages.append({"role": "assistant", "content": msg.get("content") or "",
                         "tool_calls": calls})
        for call in calls:
            try:
                attempted = json.loads(call["function"]["arguments"])["sql"]
                result = query(attempted)
                sql, data = attempted, result
            except Exception as exc:  # send the error back so the model can fix its SQL
                result = {"error": str(exc)}
            messages.append({"role": "tool", "tool_call_id": call["id"],
                             "content": json.dumps(result)})
    raise AgentError("I couldn't build a working query. Try rephrasing the question.")
