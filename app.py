from flask import Flask, render_template, request, redirect, jsonify
from db import get_db, init_db

app = Flask(__name__)
init_db()

@app.route("/")
def index():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM breads ORDER BY id")
    breads = cur.fetchall()
    cur.execute("SELECT COUNT(*) AS total FROM queue WHERE status='대기'")
    waiting = cur.fetchone()["total"]
    conn.close()
    return render_template("index.html", breads=breads, waiting=waiting)

@app.route("/admin")
def admin():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM breads ORDER BY id")
    breads = cur.fetchall()
    cur.execute("""
        SELECT q.*, GROUP_CONCAT(
            CONCAT(b.name, ' ', r.quantity, '개')
            SEPARATOR ', '
        ) AS items
        FROM queue q
        JOIN reservations r ON q.id=r.queue_id
        JOIN breads b ON r.bread_id=b.id
        GROUP BY q.id
        ORDER BY q.id
    """)
    queues = cur.fetchall()
    conn.close()
    return render_template("admin.html", breads=breads, queues=queues)

@app.route("/production", methods=["POST"])
def production():
    bread_id = request.form.get("bread_id", type=int)
    quantity = request.form.get("quantity", type=int)
    if quantity is None or quantity <= 0:
        return "잘못된 생산 수량입니다.", 400
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        UPDATE breads
        SET production=%s, stock=stock+%s
        WHERE id=%s
    """, (quantity, quantity, bread_id))
    conn.commit()
    conn.close()
    return redirect("/admin")

@app.route("/reserve", methods=["POST"])
def reserve():
    source = request.form.get("source", "모바일")
    if source not in ["모바일", "현장"]:
        return "잘못된 등록 경로입니다.", 400
    conn = get_db()
    try:
        conn.begin()
        cur = conn.cursor()
        cur.execute("SELECT * FROM breads ORDER BY id FOR UPDATE")
        breads = cur.fetchall()
        items = []
        for bread in breads:
            quantity = int(request.form.get(
                f"bread_{bread['id']}", 0
            ) or 0)
            if quantity < 0:
                raise ValueError("잘못된 예약 수량입니다.")
            if quantity > bread["stock"]:
                raise ValueError(f"{bread['name']} 재고가 부족합니다.")
            if quantity > 0:
                items.append((bread["id"], quantity))
        if not items:
            raise ValueError("예약할 빵을 선택해주세요.")
        cur.execute("INSERT INTO queue (source) VALUES (%s)", (source,))
        queue_id = cur.lastrowid
        for bread_id, quantity in items:
            cur.execute(
                "UPDATE breads SET stock=stock-%s WHERE id=%s",
                (quantity, bread_id)
            )
            cur.execute("""
                INSERT INTO reservations
                (queue_id, bread_id, quantity)
                VALUES (%s, %s, %s)
            """, (queue_id, bread_id, quantity))
        conn.commit()
        return redirect(f"/status?number={queue_id}")
    except ValueError as e:
        conn.rollback()
        return str(e), 400
    except Exception:
        conn.rollback()
        app.logger.exception("Reservation failed")
        return "예약 처리 중 오류가 발생했습니다.", 500
    finally:
        conn.close()

@app.route("/status")
def status():
    number = request.args.get("number", type=int)
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM queue WHERE id=%s", (number,))
    customer = cur.fetchone()
    ahead = 0
    if customer and customer["status"] == "대기":
        cur.execute("""
            SELECT COUNT(*) AS total FROM queue
            WHERE id < %s AND status='대기'
        """, (number,))
        ahead = cur.fetchone()["total"]
    conn.close()
    return render_template("status.html", customer=customer, ahead=ahead)

@app.route("/update_status/<int:number>", methods=["POST"])
def update_status(number):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        UPDATE queue SET status=CASE
            WHEN status='대기' THEN '호출'
            WHEN status='호출' THEN '수령완료'
            ELSE status END
        WHERE id=%s
    """, (number,))
    conn.commit()
    conn.close()
    return redirect("/admin")

@app.route("/report")
def report():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        SELECT b.name, COALESCE(SUM(
            CASE WHEN DATE(q.created_at)=CURDATE()
            THEN r.quantity ELSE 0 END
        ), 0) AS total
        FROM breads b
        LEFT JOIN reservations r ON b.id=r.bread_id
        LEFT JOIN queue q ON r.queue_id=q.id
        GROUP BY b.id, b.name
        ORDER BY b.id
    """)
    sales = cur.fetchall()
    cur.execute("""
        SELECT * FROM queue
        WHERE DATE(created_at)=CURDATE()
        ORDER BY id
    """)
    queues = cur.fetchall()
    conn.close()
    return render_template("report.html", sales=sales, queues=queues)

@app.route("/health")
def health():
    conn = get_db()
    conn.close()
    return jsonify({"status": "ok", "database": "MySQL"})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
