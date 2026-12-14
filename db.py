import sqlite3
import os

DB_PATH = "data/bakery.db"

def get_db():
    os.makedirs("data", exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    conn = get_db()

    conn.executescript("""
        CREATE TABLE IF NOT EXISTS breads (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            production INTEGER NOT NULL DEFAULT 0,
            stock INTEGER NOT NULL DEFAULT 0,
            CHECK (production >= 0),
            CHECK (stock >= 0)
        );

        CREATE TABLE IF NOT EXISTS queue (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT '대기',
            created_at TEXT DEFAULT (
                datetime('now', '+9 hours')
            )
        );

        CREATE TABLE IF NOT EXISTS reservations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            queue_id INTEGER NOT NULL,
            bread_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL CHECK (quantity > 0),
            FOREIGN KEY (queue_id) REFERENCES queue(id),
            FOREIGN KEY (bread_id) REFERENCES breads(id)
        );
    """)

    breads = [
        ("튀김소보로",),
        ("부추빵",),
        ("튀소구마",),
        ("명란바게트",),
        ("소금빵",)
    ]

    conn.executemany(
        "INSERT OR IGNORE INTO breads (name) VALUES (?)",
        breads
    )

    conn.commit()
    conn.close()

if __name__ == "__main__":
    init_db()
    print("Database initialized successfully")