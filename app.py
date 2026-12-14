from flask import Flask, render_template, request, redirect, jsonify
from db import get_db, init_db

app = Flask(__name__)
init_db()


# 고객 화면
@app.route("/")
def index():
    conn = get_db()
    breads = conn.execute(
        "SELECT * FROM breads ORDER BY id"
    ).fetchall()

    waiting = conn.execute(
        "SELECT COUNT(*) FROM queue WHERE status = '대기'"
    ).fetchone()[0]

    conn.close()

    return render_template(
        "index.html", breads=breads, waiting=waiting
    )


# 직원 화면
@app.route("/admin")
def admin():
    conn = get_db()

    breads = conn.execute(
        "SELECT * FROM breads ORDER BY id"
    ).fetchall()

    queues = conn.execute("""
        SELECT q.*, GROUP_CONCAT(
            b.name || ' ' || r.quantity || '개', ', '
        ) AS items
        FROM queue q
        JOIN reservations r ON q.id = r.queue_id
        JOIN breads b ON r.bread_id = b.id
        GROUP BY q.id
        ORDER BY q.id
    """).fetchall()

    conn.close()

    return render_template(
        "admin.html", breads=breads, queues=queues
    )


# 생산 수량 등록
@app.route("/production", methods=["POST"])
def production():
    bread_id = request.form.get("bread_id", type=int)
    quantity = request.form.get("quantity", type=int)

    if quantity is None or quantity < 0:
        return "잘못된 생산 수량입니다.", 400

    conn = get_db()

    conn.execute("""
        UPDATE breads
        SET production = ?, stock = stock + ?
        WHERE id = ?
    """, (quantity, quantity, bread_id))

    conn.commit()
    conn.close()

    return redirect("/admin")


# 모바일 및 현장 고객 예약
@app.route("/reserve", methods=["POST"])
def reserve():
    source = request.form.get("source", "모바일")

    if source not in ["모바일", "현장"]:
        return "잘못된 등록 경로입니다.", 400

    conn = get_db()

    try:
        conn.execute("BEGIN IMMEDIATE")

        breads = conn.execute(
            "SELECT * FROM breads"
        ).fetchall()

        items = []

        for bread in breads:
            quantity = int(
                request.form.get(
                    f"bread_{bread['id']}", 0
                ) or 0
            )

            if quantity < 0:
                raise ValueError("잘못된 예약 수량입니다.")

            if quantity > bread["stock"]:
                raise ValueError(
                    f"{bread['name']} 재고가 부족합니다."
                )

            if quantity > 0:
                items.append((bread["id"], quantity))

        if not items:
            raise ValueError("예약할 빵을 선택해주세요.")

        cursor = conn.execute(
            "INSERT INTO queue (source) VALUES (?)",
            (source,)
        )

        queue_id = cursor.lastrowid

        for bread_id, quantity in items:
            conn.execute("""
                UPDATE breads
                SET stock = stock - ?
                WHERE id = ?
            """, (quantity, bread_id))

            conn.execute("""
                INSERT INTO reservations
                (queue_id, bread_id, quantity)
                VALUES (?, ?, ?)
            """, (queue_id, bread_id, quantity))

        conn.commit()

        return redirect(f"/status?number={queue_id}")

    except ValueError as e:
        conn.rollback()
        return str(e), 400

    except Exception:
        conn.rollback()
        return "예약 처리 중 오류가 발생했습니다.", 500

    finally:
        conn.close()


# 대기 상태 조회
@app.route("/status")
def status():
    number = request.args.get("number", type=int)

    conn = get_db()

    customer = conn.execute(
        "SELECT * FROM queue WHERE id = ?",
        (number,)
    ).fetchone()

    if customer is None:
        conn.close()
        return render_template(
            "status.html", customer=None, ahead=0
        )

    ahead = 0

    if customer["status"] == "대기":
        ahead = conn.execute("""
            SELECT COUNT(*) FROM queue
            WHERE id < ? AND status = '대기'
        """, (number,)).fetchone()[0]

    conn.close()

    return render_template(
        "status.html", customer=customer, ahead=ahead
    )


# 대기 상태 변경
@app.route("/update_status/<int:number>", methods=["POST"])
def update_status(number):
    conn = get_db()

    conn.execute("""
        UPDATE queue
        SET status = CASE
            WHEN status = '대기' THEN '호출'
            WHEN status = '호출' THEN '수령완료'
            ELSE status
        END
        WHERE id = ?
    """, (number,))

    conn.commit()
    conn.close()

    return redirect("/admin")


# 당일 영업 내역 조회
@app.route("/report")
def report():
    conn = get_db()

    sales = conn.execute("""
        SELECT b.name, COALESCE(SUM(
            CASE WHEN DATE(q.created_at) =
            DATE('now', '+9 hours')
            THEN r.quantity ELSE 0 END
        ), 0) AS total
        FROM breads b
        LEFT JOIN reservations r ON b.id = r.bread_id
        LEFT JOIN queue q ON r.queue_id = q.id
        GROUP BY b.id
        ORDER BY b.id
    """).fetchall()

    queues = conn.execute("""
        SELECT * FROM queue
        WHERE DATE(created_at) = DATE('now', '+9 hours')
        ORDER BY id
    """).fetchall()

    conn.close()

    return render_template(
        "report.html", sales=sales, queues=queues
    )


# 서버 상태 확인
@app.route("/health")
def health():
    return jsonify({"status": "ok"})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)