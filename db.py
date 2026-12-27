"""Sample shop database and the read-only query guard."""
import random
import sqlite3
import time
from datetime import date, timedelta
from pathlib import Path

DB_PATH = Path(__file__).with_name("shop.db")
MAX_ROWS = 50

SCHEMA = """
CREATE TABLE products(id INTEGER PRIMARY KEY, name TEXT, category TEXT, price REAL);
CREATE TABLE sales(id INTEGER PRIMARY KEY, product_id INTEGER REFERENCES products(id),
                   quantity INTEGER, sold_on TEXT);
"""
PRODUCTS = [("Rice 5kg", "Grocery", 285), ("Instant noodles", "Grocery", 15),
            ("Canned sardines", "Grocery", 25), ("Iced coffee", "Drinks", 45),
            ("Bottled water", "Drinks", 20), ("Soft drink 1.5L", "Drinks", 80),
            ("Notebook", "School", 35), ("Ballpen", "School", 12),
            ("Shampoo sachet", "Care", 8), ("Bath soap", "Care", 38)]


def seed(path=DB_PATH):
    """Create sample data covering the last 180 days (only if missing)."""
    if Path(path).exists():
        return
    rng = random.Random(7)
    con = sqlite3.connect(path)
    con.executescript(SCHEMA)
    con.executemany("INSERT INTO products(name,category,price) VALUES(?,?,?)", PRODUCTS)
    rows = [(rng.randint(1, len(PRODUCTS)), rng.randint(1, 6),
             (date.today() - timedelta(days=rng.randint(0, 179))).isoformat())
            for _ in range(2500)]
    con.executemany("INSERT INTO sales(product_id,quantity,sold_on) VALUES(?,?,?)", rows)
    con.commit()
    con.close()


def run_query(sql, path=DB_PATH, seconds=2.0):
    """Run one SELECT. Anything that could change or escape the database is refused."""
    allowed = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION}
    con = sqlite3.connect(f"{Path(path).resolve().as_uri()}?mode=ro", uri=True)
    try:
        con.set_authorizer(lambda action, *_: sqlite3.SQLITE_OK if action in allowed
                           else sqlite3.SQLITE_DENY)
        deadline = time.monotonic() + seconds
        con.set_progress_handler(lambda: time.monotonic() > deadline, 1000)
        cur = con.execute(sql)  # sqlite3 rejects more than one statement
        if cur.description is None:
            raise ValueError("Only SELECT queries are allowed.")
        rows = cur.fetchmany(MAX_ROWS + 1)
        return {"columns": [c[0] for c in cur.description],
                "rows": [list(r) for r in rows[:MAX_ROWS]],
                "truncated": len(rows) > MAX_ROWS}
    finally:
        con.close()
