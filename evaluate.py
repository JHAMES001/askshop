"""Accuracy test: compare the agent's data with a hand-written reference query."""
import tempfile
import time
from pathlib import Path

from dotenv import load_dotenv

from agent import AgentError, ask
from db import run_query, seed

J = "FROM sales s JOIN products p ON p.id=s.product_id"
LAST = "strftime('%Y-%m',s.sold_on)=strftime('%Y-%m','now','localtime','start of month','-1 month')"
CASES = [
    ("How many products are there?", "SELECT COUNT(*) FROM products"),
    ("How many sales records are there?", "SELECT COUNT(*) FROM sales"),
    ("How many product categories are there?", "SELECT COUNT(DISTINCT category) FROM products"),
    ("Which single product is the most expensive?", "SELECT name FROM products ORDER BY price DESC LIMIT 1"),
    ("Which single product is the cheapest?", "SELECT name FROM products ORDER BY price LIMIT 1"),
    ("What is the average product price?", "SELECT AVG(price) FROM products"),
    ("List the names of the products in the Drinks category.", "SELECT name FROM products WHERE category='Drinks'"),
    ("How many total units have been sold?", "SELECT SUM(quantity) FROM sales"),
    ("What is the total revenue of all time?", f"SELECT SUM(s.quantity*p.price) {J}"),
    ("Which single product sold the most units?", f"SELECT p.name {J} GROUP BY p.id ORDER BY SUM(s.quantity) DESC LIMIT 1"),
    ("Which single category earned the most revenue?", f"SELECT p.category {J} GROUP BY 1 ORDER BY SUM(s.quantity*p.price) DESC LIMIT 1"),
    ("Show the revenue of each category.", f"SELECT p.category, SUM(s.quantity*p.price) {J} GROUP BY 1"),
    ("Show the top 3 products by revenue.", f"SELECT p.name {J} GROUP BY p.id ORDER BY SUM(s.quantity*p.price) DESC LIMIT 3"),
    ("What was the total revenue in the last calendar month?", f"SELECT SUM(s.quantity*p.price) {J} WHERE {LAST}"),
    ("How many units were sold in the last calendar month?", f"SELECT SUM(s.quantity) FROM sales s WHERE {LAST}"),
]


def norm(value):
    return round(float(value), 2) if isinstance(value, (int, float)) else str(value).lower()


def matches(expected, actual):
    """Same number of rows, and each expected row's values appear in a distinct actual row."""
    if actual is None or len(actual) != len(expected):
        return False
    left = [[norm(v) for v in row] for row in actual]
    for row in expected:
        hit = next((a for a in left if all(norm(v) in a for v in row)), None)
        if hit is None:
            return False
        left.remove(hit)
    return True


def main():
    load_dotenv()
    lines, passed = [], 0
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "eval.db"
        seed(path)
        for number, (question, reference) in enumerate(CASES, 1):
            for attempt in range(3):
                try:
                    result = ask(question, query=lambda sql: run_query(sql, path))
                    break
                except AgentError as exc:
                    if "rate limit" not in str(exc) or attempt == 2:
                        raise SystemExit(f"Stopped at question {number}: {exc}")
                    print("Rate limited, waiting 60 seconds...")
                    time.sleep(60)
            data = result["data"]
            ok = matches(run_query(reference, path)["rows"], data and data["rows"])
            passed += ok
            lines.append(f"- {'PASS' if ok else 'FAIL'}: {question}" + ("" if ok else f" (SQL: {result['sql']})"))
            print(lines[-1])
            time.sleep(12)  # stay under the free tier's per-minute limit
    summary = f"Score: {passed}/{len(CASES)}"
    Path("eval_results.md").write_text(summary + "\n\n" + "\n".join(lines) + "\n", encoding="utf-8")
    print(summary)


if __name__ == "__main__":
    main()
