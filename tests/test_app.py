import json

import pytest

from agent import ask
from evaluate import matches
from db import run_query, seed


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "t.db"
    seed(path)
    return path


def test_select_works(db):
    assert run_query("SELECT COUNT(*) FROM products", db)["rows"] == [[10]]


@pytest.mark.parametrize("sql", [
    "DELETE FROM sales", "DROP TABLE products", "UPDATE products SET price=0",
    "SELECT 1; DELETE FROM sales", "ATTACH 'x.db' AS x", "PRAGMA table_info(sales)"])
def test_unsafe_sql_is_refused(db, sql):
    with pytest.raises(Exception):
        run_query(sql, db)
    assert run_query("SELECT COUNT(*) FROM sales", db)["rows"] == [[2500]]


def test_row_cap(db):
    result = run_query("SELECT id FROM sales", db)
    assert len(result["rows"]) == 50 and result["truncated"]


def tool_call(sql):
    return {"tool_calls": [{"id": "1", "type": "function", "function": {
        "name": "run_sql", "arguments": json.dumps({"sql": sql})}}]}


def test_agent_recovers_from_bad_sql(db):
    replies = iter([tool_call("SELECT nope FROM products"),
                    tool_call("SELECT COUNT(*) FROM products"),
                    {"content": "There are 10 products."}])
    result = ask("How many products?", llm=lambda m: next(replies),
                 query=lambda s: run_query(s, db))
    assert result["data"]["rows"] == [[10]]
    assert result["sql"] == "SELECT COUNT(*) FROM products"


def test_history_is_sent_to_model(db):
    seen = []
    ask("And last month?", [{"question": "Top product?", "answer": "Rice.", "sql": "SELECT 1"}],
        llm=lambda m: seen.extend(m) or {"content": "ok"})
    assert [m["role"] for m in seen] == ["system", "user", "assistant", "user"]


def test_scoring():
    assert matches([["Rice", 10.0]], [[1, "Rice", 10]])
    assert not matches([["Rice", 10]], [["Soap", 10]])
    assert not matches([["Rice", 10]], [["Rice", 10], ["Soap", 4]])
    assert not matches([["Rice", 10]], None)
