import os
import pymysql

def get_db():
    return pymysql.connect(
        host=os.getenv("DB_HOST", "bakery-mysql"),
        port=3306,
        user="bakeryuser",
        password=os.environ["DB_PASSWORD"],
        database="bakery",
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=False,
        init_command="SET time_zone = '+09:00'"
    )

def init_db():
    conn = get_db()
    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS breads (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    name VARCHAR(100) NOT NULL UNIQUE,
                    production INT NOT NULL DEFAULT 0,
                    stock INT NOT NULL DEFAULT 0,
                    CHECK (production >= 0),
                    CHECK (stock >= 0)
                ) ENGINE=InnoDB
            """)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS queue (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    source VARCHAR(20) NOT NULL,
                    status VARCHAR(20) NOT NULL DEFAULT '대기',
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                ) ENGINE=InnoDB
            """)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS reservations (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    queue_id INT NOT NULL,
                    bread_id INT NOT NULL,
                    quantity INT NOT NULL CHECK (quantity > 0),
                    FOREIGN KEY (queue_id) REFERENCES queue(id),
                    FOREIGN KEY (bread_id) REFERENCES breads(id)
                ) ENGINE=InnoDB
            """)
            breads = [
                ("튀김소보로",),
                ("부추빵",),
                ("튀소구마",),
                ("명란바게트",),
                ("소금빵",)
            ]
            cursor.executemany(
                "INSERT IGNORE INTO breads (name) VALUES (%s)",
                breads
            )
        conn.commit()
    finally:
        conn.close()

if __name__ == "__main__":
    init_db()
    print("MySQL database initialized successfully")
