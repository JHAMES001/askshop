# AskShop
![AskShop](screenshot.png) 

Ask a shop's sales data questions in plain English. An LLM writes SQL through tool calling,
the app runs it safely, and shows the answer, a table with bars, and the SQL used.

## How it works
```mermaid
flowchart LR
  U[Browser] --> A[FastAPI] --> L[Groq LLM]
  L -- run_sql tool call --> G[Query guard] --> D[(SQLite, read-only)]
  D --> L --> U
```

## Run it (Windows cmd)
    python -m venv .venv
    .venv\Scripts\activate
    pip install -r requirements.txt
    copy .env.example .env
    notepad .env
    uvicorn app:app --reload

Get a free key at https://console.groq.com, then open http://127.0.0.1:8000.
Tests: `pytest`

## Accuracy test
`python evaluate.py` asks 15 questions through the real model and compares the returned
data with a reference query. It uses your free quota and takes several minutes.
It checks the query results, not the wording of the answer.

Latest score: 15/15 on basic sales questions (December 2026)

## Safety
Read-only connection, SELECT-only authorizer, one statement per call, 2 second time limit,
50 row cap. Model output is shown as text, never as HTML.

## Limitations
Sample data only, no login or per-user rate limit, and follow-ups only remember the last 3 turns.
The model can still write a query that runs but answers the wrong thing, so check the SQL.
