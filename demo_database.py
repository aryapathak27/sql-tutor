import sqlite3


def build_demo_database() -> bytes:
    """Build the practice database and return it for the existing query runner."""
    db = sqlite3.connect(":memory:")

    try:
        db.executescript("""
            PRAGMA foreign_keys = ON;

            CREATE TABLE customers (
                customer_id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                city TEXT NOT NULL
            );

            CREATE TABLE orders (
                order_id INTEGER PRIMARY KEY,
                customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
                amount INTEGER NOT NULL CHECK (amount >= 0)
            );

            INSERT INTO customers (customer_id, name, city) VALUES
                (1, 'Asha', 'Pune'),
                (2, 'Ravi', 'Mumbai'),
                (3, 'Neha', 'Pune');

            INSERT INTO orders (order_id, customer_id, amount) VALUES
                (101, 1, 500),
                (102, 1, 300),
                (103, 2, 400);
        """)
        return db.serialize()
    finally:
        db.close()