"""ระบบยืม-คืนอุปกรณ์ IT (IT Equipment Loan) - Flask + SQLite"""
import os
import secrets
import sqlite3
from datetime import date, datetime, timedelta, timezone

from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "database.db")

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY") or secrets.token_hex(32)


def today():
    """วันที่ปัจจุบันตามเวลาไทย (เซิร์ฟเวอร์ที่ deploy มักใช้เวลา UTC)"""
    return datetime.now(timezone(timedelta(hours=7))).date().isoformat()


# ---------- การเชื่อมต่อฐานข้อมูล ----------
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")  # SQLite ต้องเปิดการตรวจ FK เอง
    return g.db


@app.teardown_appcontext
def close_db(_error):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def query(sql, args=()):
    return get_db().execute(sql, args).fetchall()


def get_or_404(sql, row_id):
    row = get_db().execute(sql, (row_id,)).fetchone()
    if row is None:
        abort(404)
    return row


def execute(sql, args, success):
    """รันคำสั่ง INSERT/UPDATE/DELETE คืนค่า True ถ้าสำเร็จ"""
    try:
        with get_db() as db:
            db.execute(sql, args)
    except sqlite3.IntegrityError as error:
        text = str(error)
        if "FOREIGN KEY" in text:
            flash("ลบไม่ได้ เพราะมีประวัติการยืมอ้างอิงข้อมูลนี้อยู่", "error")
        elif "loans.equipment_id" in text:
            flash("อุปกรณ์ชิ้นนี้ยังไม่ถูกคืน", "error")
        elif "UNIQUE" in text:
            flash("รหัสนี้มีอยู่ในระบบแล้ว", "error")
        else:
            flash("ข้อมูลไม่ถูกต้อง กรุณาตรวจสอบวันที่และช่องที่จำเป็น", "error")
        return False
    flash(success, "success")
    return True


# ---------- ป้องกันการส่งฟอร์มจากเว็บอื่น (CSRF) ----------
@app.before_request
def check_csrf():
    if request.method == "POST":
        token = session.get("csrf")
        if not token or request.form.get("csrf") != token:
            abort(400)


@app.context_processor
def inject_globals():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return {"csrf": session["csrf"], "today": today()}


def form_values(*names):
    """อ่านค่าจากฟอร์ม ช่องว่างแปลงเป็น None (NULL)"""
    return [request.form.get(n, "").strip() or None for n in names]


# SQL JOIN หลัก: รวม 5 ตารางเพื่อแสดงรายการยืม
LOAN_SELECT = """
SELECT l.loan_id, l.loan_date, l.due_date, l.return_date, l.note,
       e.asset_code, e.equipment_name, c.category_name,
       b.student_code, b.full_name, s.staff_name
FROM loans AS l
JOIN equipment  AS e ON e.equipment_id = l.equipment_id
JOIN categories AS c ON c.category_id  = e.category_id
JOIN borrowers  AS b ON b.borrower_id  = l.borrower_id
JOIN staff      AS s ON s.staff_id     = l.staff_id
"""


# ---------- Dashboard ----------
@app.route("/")
def index():
    stats = get_db().execute("""
        SELECT (SELECT COUNT(*) FROM equipment) AS total,
               (SELECT COUNT(*) FROM loans WHERE return_date IS NULL) AS borrowed,
               (SELECT COUNT(*) FROM loans WHERE return_date IS NULL AND due_date < ?) AS overdue,
               (SELECT COUNT(*) FROM equipment e WHERE e.condition = 'ปกติ' AND NOT EXISTS
                    (SELECT 1 FROM loans l WHERE l.equipment_id = e.equipment_id
                     AND l.return_date IS NULL)) AS available
    """, (today(),)).fetchone()
    open_loans = query(LOAN_SELECT + " WHERE l.return_date IS NULL ORDER BY l.due_date")
    by_category = query("""
        SELECT c.category_name, COUNT(l.loan_id) AS times
        FROM categories AS c
        LEFT JOIN equipment AS e ON e.category_id = c.category_id
        LEFT JOIN loans AS l ON l.equipment_id = e.equipment_id
        GROUP BY c.category_id
        ORDER BY times DESC, c.category_name
    """)
    return render_template("index.html", stats=stats, loans=open_loans, by_category=by_category)


# ---------- รายการยืม-คืน (ตารางหลัก) ----------
@app.route("/loans")
def loans():
    q = request.args.get("q", "").strip()
    like = f"%{q}%"
    rows = query(LOAN_SELECT + """
        WHERE b.full_name LIKE ? OR e.equipment_name LIKE ? OR e.asset_code LIKE ?
        ORDER BY l.loan_id DESC""", (like, like, like))
    return render_template("loans.html", loans=rows, q=q)


@app.route("/loans/new", methods=["GET", "POST"])
@app.route("/loans/<int:loan_id>/edit", methods=["GET", "POST"])
def loan_form(loan_id=None):
    loan = get_or_404("SELECT * FROM loans WHERE loan_id = ?", loan_id) if loan_id else None
    if request.method == "POST":
        values = form_values("equipment_id", "borrower_id", "staff_id",
                             "loan_date", "due_date", "return_date", "note")
        item = get_db().execute("""SELECT e.condition, c.max_loan_days FROM equipment AS e
                                   JOIN categories AS c ON c.category_id = e.category_id
                                   WHERE e.equipment_id = ?""", (values[0],)).fetchone()
        if loan is None and item and item["condition"] == "ชำรุด":
            flash("อุปกรณ์ชำรุด ไม่สามารถให้ยืมได้", "error")
        elif not all(d is None or valid_date(d) for d in values[3:6]):
            flash("รูปแบบวันที่ไม่ถูกต้อง", "error")
        elif item and values[3] and values[4] and (
                date.fromisoformat(values[4]) - date.fromisoformat(values[3])).days > item["max_loan_days"]:
            flash(f"อุปกรณ์หมวดนี้ยืมได้ไม่เกิน {item['max_loan_days']} วัน", "error")
        elif loan is None:
            if execute("""INSERT INTO loans(equipment_id,borrower_id,staff_id,loan_date,
                          due_date,return_date,note) VALUES(?,?,?,?,?,?,?)""",
                       values, "บันทึกการยืมแล้ว"):
                return redirect(url_for("loans"))
        elif execute("""UPDATE loans SET equipment_id=?, borrower_id=?, staff_id=?, loan_date=?,
                        due_date=?, return_date=?, note=? WHERE loan_id=?""",
                     values + [loan_id], "แก้ไขรายการยืมแล้ว"):
            return redirect(url_for("loans"))
    return render_template(
        "loan_form.html", loan=loan,
        form=request.form if request.method == "POST" else (loan or {}),
        equipment=query("""SELECT e.*, c.max_loan_days FROM equipment AS e
                           JOIN categories AS c ON c.category_id = e.category_id
                           ORDER BY e.asset_code"""),
        borrowers=query("SELECT * FROM borrowers ORDER BY student_code"),
        staff=query("SELECT * FROM staff ORDER BY staff_id"),
        default_due=(date.fromisoformat(today()) + timedelta(days=3)).isoformat())


def valid_date(text):
    try:
        return date.fromisoformat(text).isoformat() == text
    except ValueError:
        return False


@app.post("/loans/<int:loan_id>/return")
def loan_return(loan_id):
    execute("UPDATE loans SET return_date=? WHERE loan_id=? AND return_date IS NULL",
            (today(), loan_id), "บันทึกการคืนแล้ว")
    return redirect(url_for("loans"))


@app.post("/loans/<int:loan_id>/delete")
def loan_delete(loan_id):
    execute("DELETE FROM loans WHERE loan_id=?", (loan_id,), "ลบรายการยืมแล้ว")
    return redirect(url_for("loans"))


# ---------- อุปกรณ์ ----------
@app.route("/equipment")
def equipment():
    rows = query("""
        SELECT e.*, c.category_name, l.loan_id AS open_loan
        FROM equipment AS e
        JOIN categories AS c ON c.category_id = e.category_id
        LEFT JOIN loans AS l ON l.equipment_id = e.equipment_id AND l.return_date IS NULL
        ORDER BY e.asset_code""")
    return render_template("equipment.html", items=rows)


@app.route("/equipment/new", methods=["GET", "POST"])
@app.route("/equipment/<int:item_id>/edit", methods=["GET", "POST"])
def equipment_form(item_id=None):
    item = get_or_404("SELECT * FROM equipment WHERE equipment_id = ?", item_id) if item_id else None
    if request.method == "POST":
        values = form_values("category_id", "asset_code", "equipment_name",
                             "condition", "purchase_date")
        if item is None:
            ok = execute("""INSERT INTO equipment(category_id,asset_code,equipment_name,
                            condition,purchase_date) VALUES(?,?,?,?,?)""", values, "เพิ่มอุปกรณ์แล้ว")
        else:
            ok = execute("""UPDATE equipment SET category_id=?, asset_code=?, equipment_name=?,
                            condition=?, purchase_date=? WHERE equipment_id=?""",
                         values + [item_id], "แก้ไขอุปกรณ์แล้ว")
        if ok:
            return redirect(url_for("equipment"))
    return render_template("equipment_form.html", item=item,
                           form=request.form if request.method == "POST" else (item or {}),
                           categories=query("SELECT * FROM categories ORDER BY category_id"))


@app.post("/equipment/<int:item_id>/delete")
def equipment_delete(item_id):
    execute("DELETE FROM equipment WHERE equipment_id=?", (item_id,), "ลบอุปกรณ์แล้ว")
    return redirect(url_for("equipment"))


# ---------- ผู้ยืม ----------
@app.route("/borrowers")
def borrowers():
    rows = query("""
        SELECT b.*, COUNT(l.loan_id) AS total_loans
        FROM borrowers AS b LEFT JOIN loans AS l ON l.borrower_id = b.borrower_id
        GROUP BY b.borrower_id ORDER BY b.student_code""")
    return render_template("borrowers.html", borrowers=rows)


@app.route("/borrowers/new", methods=["GET", "POST"])
@app.route("/borrowers/<int:borrower_id>/edit", methods=["GET", "POST"])
def borrower_form(borrower_id=None):
    person = get_or_404("SELECT * FROM borrowers WHERE borrower_id = ?", borrower_id) if borrower_id else None
    if request.method == "POST":
        values = form_values("student_code", "full_name", "department", "phone")
        if person is None:
            ok = execute("INSERT INTO borrowers(student_code,full_name,department,phone) VALUES(?,?,?,?)",
                         values, "เพิ่มผู้ยืมแล้ว")
        else:
            ok = execute("""UPDATE borrowers SET student_code=?, full_name=?, department=?, phone=?
                            WHERE borrower_id=?""", values + [borrower_id], "แก้ไขผู้ยืมแล้ว")
        if ok:
            return redirect(url_for("borrowers"))
    return render_template("borrower_form.html", person=person,
                           form=request.form if request.method == "POST" else (person or {}))


@app.post("/borrowers/<int:borrower_id>/delete")
def borrower_delete(borrower_id):
    execute("DELETE FROM borrowers WHERE borrower_id=?", (borrower_id,), "ลบผู้ยืมแล้ว")
    return redirect(url_for("borrowers"))


if __name__ == "__main__":
    app.run(debug=False)
