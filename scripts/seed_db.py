"""Seed the local SQLite database with realistic-looking sample data.

Run once before testing the server:
    python scripts/seed_db.py
"""

from __future__ import annotations

import asyncio
import random
from datetime import datetime, timedelta

from sqlalchemy import text

import sys
import pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from mcp_enterprise.database import get_engine  # noqa: E402

SCHEMA = """
DROP TABLE IF EXISTS order_items;
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS inventory;
DROP TABLE IF EXISTS products;
DROP TABLE IF EXISTS customers;

CREATE TABLE customers (
    id INTEGER PRIMARY KEY,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL,
    phone TEXT,
    city TEXT,
    created_at DATETIME NOT NULL
);

CREATE TABLE products (
    id INTEGER PRIMARY KEY,
    sku TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    unit_price REAL NOT NULL
);

CREATE TABLE inventory (
    id INTEGER PRIMARY KEY,
    product_id INTEGER NOT NULL REFERENCES products(id),
    warehouse_id INTEGER NOT NULL,
    quantity INTEGER NOT NULL
);

CREATE TABLE orders (
    id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(id),
    status TEXT NOT NULL,
    total_amount REAL NOT NULL,
    created_at DATETIME NOT NULL
);

CREATE TABLE order_items (
    id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL REFERENCES orders(id),
    product_id INTEGER NOT NULL REFERENCES products(id),
    quantity INTEGER NOT NULL,
    unit_price REAL NOT NULL
);
"""

CITIES = ["Istanbul", "Ankara", "Izmir", "Bursa", "Antalya", "Adana", "Konya", "Gaziantep"]
FIRST_NAMES = ["Ahmet", "Mehmet", "Ayse", "Fatma", "Ali", "Zeynep", "Mustafa", "Elif", "Hasan", "Emine"]
LAST_NAMES = ["Yilmaz", "Kaya", "Demir", "Sahin", "Celik", "Yildiz", "Ozturk", "Aydin", "Ozdemir", "Arslan"]
PRODUCTS = [
    ("VHC-001", "Brake Pad Set",       45.00),
    ("VHC-002", "Oil Filter",           12.50),
    ("VHC-003", "Air Filter",           18.75),
    ("VHC-004", "Spark Plug (4-pack)",  32.00),
    ("VHC-005", "Engine Oil 5L",        58.00),
    ("VHC-006", "Wiper Blade Pair",     22.00),
    ("VHC-007", "Battery 60Ah",        145.00),
    ("VHC-008", "Headlight Bulb H7",    14.50),
    ("VHC-009", "Cabin Air Filter",     19.90),
    ("VHC-010", "Timing Belt Kit",     185.00),
]


async def seed() -> None:
    engine = get_engine()
    rng = random.Random(42)
    now = datetime.utcnow()

    async with engine.begin() as conn:
        # Schema
        for stmt in SCHEMA.strip().split(";"):
            stmt = stmt.strip()
            if stmt:
                await conn.execute(text(stmt))

        # Customers
        for i in range(1, 51):
            name = f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}"
            await conn.execute(
                text(
                    "INSERT INTO customers (id, full_name, email, phone, city, created_at) "
                    "VALUES (:id, :n, :e, :p, :c, :t)"
                ),
                {
                    "id": i,
                    "n": name,
                    "e": f"user{i}@example.com",
                    "p": f"+90 5{rng.randint(10, 59)} {rng.randint(100, 999)} {rng.randint(1000, 9999)}",
                    "c": rng.choice(CITIES),
                    "t": (now - timedelta(days=rng.randint(1, 365))).isoformat(),
                },
            )

        # Products + inventory
        for i, (sku, name, price) in enumerate(PRODUCTS, start=1):
            await conn.execute(
                text("INSERT INTO products (id, sku, name, unit_price) VALUES (:id, :s, :n, :p)"),
                {"id": i, "s": sku, "n": name, "p": price},
            )
            for wh in (1, 2):
                await conn.execute(
                    text(
                        "INSERT INTO inventory (product_id, warehouse_id, quantity) "
                        "VALUES (:p, :w, :q)"
                    ),
                    {"p": i, "w": wh, "q": rng.randint(0, 80)},
                )

        # Orders
        order_id = 1
        for _ in range(200):
            customer_id = rng.randint(1, 50)
            created = now - timedelta(days=rng.randint(0, 60), hours=rng.randint(0, 23))
            status = rng.choice(["pending", "confirmed", "shipped", "delivered", "cancelled"])

            line_count = rng.randint(1, 4)
            chosen = rng.sample(range(1, len(PRODUCTS) + 1), line_count)
            total = 0.0
            for pid in chosen:
                qty = rng.randint(1, 3)
                price = PRODUCTS[pid - 1][2]
                total += qty * price

            await conn.execute(
                text(
                    "INSERT INTO orders (id, customer_id, status, total_amount, created_at) "
                    "VALUES (:id, :c, :s, :t, :ts)"
                ),
                {"id": order_id, "c": customer_id, "s": status, "t": round(total, 2), "ts": created.isoformat()},
            )
            for pid in chosen:
                qty = rng.randint(1, 3)
                price = PRODUCTS[pid - 1][2]
                await conn.execute(
                    text(
                        "INSERT INTO order_items (order_id, product_id, quantity, unit_price) "
                        "VALUES (:o, :p, :q, :u)"
                    ),
                    {"o": order_id, "p": pid, "q": qty, "u": price},
                )
            order_id += 1

    print(f"Seeded {order_id - 1} orders, 50 customers, {len(PRODUCTS)} products.")


if __name__ == "__main__":
    asyncio.run(seed())
