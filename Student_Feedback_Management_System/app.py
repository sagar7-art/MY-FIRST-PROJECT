import os
import sqlite3
import uuid
from functools import wraps
from pathlib import Path

from flask import Flask, flash, jsonify, redirect, render_template, request, session, url_for

BASE_DIR = Path(__file__).resolve().parent
DATABASE = BASE_DIR / "student_feedback.db"

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "change-this-secret-before-deployment")
ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "admin123")


def get_db():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    return connection


def init_db():
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS students (
                id TEXT PRIMARY KEY,
                student_name TEXT NOT NULL,
                course TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS feedbacks (
                id TEXT PRIMARY KEY,
                student_name TEXT NOT NULL,
                course TEXT NOT NULL,
                feedback TEXT NOT NULL
            )
        """)


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("admin_logged_in"):
            flash("Please sign in as an administrator first.", "warning")
            return redirect(url_for("admin_login"))
        return view(*args, **kwargs)
    return wrapped


@app.route("/")
def index():
    with get_db() as conn:
        student_count = conn.execute("SELECT COUNT(*) FROM students").fetchone()[0]
        feedback_count = conn.execute("SELECT COUNT(*) FROM feedbacks").fetchone()[0]
        recent = conn.execute(
            "SELECT id, student_name, course, feedback FROM feedbacks ORDER BY rowid DESC LIMIT 5"
        ).fetchall()
        course_rows = conn.execute(
            "SELECT course, COUNT(*) AS total FROM feedbacks GROUP BY course ORDER BY total DESC LIMIT 6"
        ).fetchall()
    max_total = max((row["total"] for row in course_rows), default=1)
    return render_template(
        "index.html",
        student_count=student_count,
        feedback_count=feedback_count,
        recent=recent,
        course_rows=course_rows,
        max_total=max_total,
    )


@app.route("/students/register", methods=["GET", "POST"])
def register_student():
    if request.method == "POST":
        name = request.form.get("student_name", "").strip()
        course = request.form.get("course", "").strip()
        if not name or not course:
            flash("Please enter both student name and course.", "danger")
        else:
            with get_db() as conn:
                conn.execute(
                    "INSERT INTO students (id, student_name, course) VALUES (?, ?, ?)",
                    (str(uuid.uuid4()), name, course),
                )
            flash("Student registered successfully.", "success")
            return redirect(url_for("register_student"))
    return render_template("register_student.html")


@app.route("/feedback/submit", methods=["GET", "POST"])
def submit_feedback():
    if request.method == "POST":
        name = request.form.get("student_name", "").strip()
        course = request.form.get("course", "").strip()
        feedback = request.form.get("feedback", "").strip()
        if not name or not course or not feedback:
            flash("All fields are required.", "danger")
        else:
            with get_db() as conn:
                conn.execute(
                    "INSERT INTO feedbacks (id, student_name, course, feedback) VALUES (?, ?, ?, ?)",
                    (str(uuid.uuid4()), name, course, feedback),
                )
            flash("Thank you! Your feedback has been submitted.", "success")
            return redirect(url_for("submit_feedback"))
    return render_template("submit_feedback.html")


@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")
        if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
            session["admin_logged_in"] = True
            flash("Welcome to the admin dashboard.", "success")
            return redirect(url_for("admin_dashboard"))
        flash("Incorrect username or password.", "danger")
    return render_template("login.html")


@app.route("/admin/logout")
def admin_logout():
    session.clear()
    flash("You have been signed out.", "info")
    return redirect(url_for("index"))


@app.route("/admin")
@admin_required
def admin_dashboard():
    q = request.args.get("q", "").strip()
    with get_db() as conn:
        students = conn.execute(
            "SELECT id, student_name, course FROM students "
            "WHERE student_name LIKE ? OR course LIKE ? ORDER BY rowid DESC",
            (f"%{q}%", f"%{q}%"),
        ).fetchall()
        feedbacks = conn.execute(
            "SELECT id, student_name, course, feedback FROM feedbacks "
            "WHERE student_name LIKE ? OR course LIKE ? OR feedback LIKE ? ORDER BY rowid DESC",
            (f"%{q}%", f"%{q}%", f"%{q}%"),
        ).fetchall()
        student_count = conn.execute("SELECT COUNT(*) FROM students").fetchone()[0]
        feedback_count = conn.execute("SELECT COUNT(*) FROM feedbacks").fetchone()[0]
    return render_template(
        "admin.html", students=students, feedbacks=feedbacks, q=q,
        student_count=student_count, feedback_count=feedback_count
    )


@app.route("/admin/feedback/<feedback_id>/delete", methods=["POST"])
@admin_required
def delete_feedback(feedback_id):
    with get_db() as conn:
        conn.execute("DELETE FROM feedbacks WHERE id = ?", (feedback_id,))
    flash("Feedback deleted.", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/student/<student_id>/delete", methods=["POST"])
@admin_required
def delete_student(student_id):
    with get_db() as conn:
        conn.execute("DELETE FROM students WHERE id = ?", (student_id,))
    flash("Student record deleted.", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/feedback/<feedback_id>/edit", methods=["GET", "POST"])
@admin_required
def edit_feedback(feedback_id):
    with get_db() as conn:
        row = conn.execute(
            "SELECT id, student_name, course, feedback FROM feedbacks WHERE id = ?",
            (feedback_id,),
        ).fetchone()
        if row is None:
            flash("Feedback record not found.", "danger")
            return redirect(url_for("admin_dashboard"))
        if request.method == "POST":
            name = request.form.get("student_name", "").strip()
            course = request.form.get("course", "").strip()
            feedback = request.form.get("feedback", "").strip()
            if not name or not course or not feedback:
                flash("All fields are required.", "danger")
            else:
                conn.execute(
                    "UPDATE feedbacks SET student_name = ?, course = ?, feedback = ? WHERE id = ?",
                    (name, course, feedback, feedback_id),
                )
                flash("Feedback updated.", "success")
                return redirect(url_for("admin_dashboard"))
    return render_template("edit_feedback.html", item=row)


# ---------------------------------------------------------------------------
# JSON REST API (prefix: /api)
# Public: GET /api/stats, POST /api/students, POST /api/feedback
# Admin only (log in at /admin/login first): list/read/update/delete records
# ---------------------------------------------------------------------------
def api_admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("admin_logged_in"):
            return jsonify(error="Admin login required."), 401
        return view(*args, **kwargs)
    return wrapped


def api_fields(*names):
    """Return (cleaned values, None) or (None, error response) from a JSON body."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return None, (jsonify(error="Request body must be a JSON object."), 400)
    values = {}
    for name in names:
        value = data.get(name, "")
        values[name] = value.strip() if isinstance(value, str) else ""
    missing = [n for n in names if not values[n]]
    if missing:
        return None, (jsonify(error="Missing or empty fields.", fields=missing), 400)
    return values, None


@app.route("/api/stats", methods=["GET"])
def api_stats():
    with get_db() as conn:
        students = conn.execute("SELECT COUNT(*) FROM students").fetchone()[0]
        feedbacks = conn.execute("SELECT COUNT(*) FROM feedbacks").fetchone()[0]
        by_course = conn.execute(
            "SELECT course, COUNT(*) AS total FROM feedbacks GROUP BY course ORDER BY total DESC"
        ).fetchall()
    return jsonify(
        students=students,
        feedbacks=feedbacks,
        feedback_by_course=[dict(r) for r in by_course],
    )


@app.route("/api/students", methods=["GET"])
@api_admin_required
def api_list_students():
    q = request.args.get("q", "").strip()
    with get_db() as conn:
        rows = conn.execute(
            "SELECT id, student_name, course FROM students "
            "WHERE student_name LIKE ? OR course LIKE ? ORDER BY rowid DESC",
            (f"%{q}%", f"%{q}%"),
        ).fetchall()
    return jsonify([dict(r) for r in rows])


@app.route("/api/students", methods=["POST"])
def api_create_student():
    values, error = api_fields("student_name", "course")
    if error:
        return error
    new_id = str(uuid.uuid4())
    with get_db() as conn:
        conn.execute(
            "INSERT INTO students (id, student_name, course) VALUES (?, ?, ?)",
            (new_id, values["student_name"], values["course"]),
        )
    return jsonify(id=new_id, **values), 201


@app.route("/api/students/<student_id>", methods=["DELETE"])
@api_admin_required
def api_delete_student(student_id):
    with get_db() as conn:
        cur = conn.execute("DELETE FROM students WHERE id = ?", (student_id,))
    if cur.rowcount == 0:
        return jsonify(error="Student not found."), 404
    return jsonify(message="Student deleted.")


@app.route("/api/feedback", methods=["GET"])
@api_admin_required
def api_list_feedback():
    q = request.args.get("q", "").strip()
    course = request.args.get("course", "").strip()
    with get_db() as conn:
        rows = conn.execute(
            "SELECT id, student_name, course, feedback FROM feedbacks "
            "WHERE (student_name LIKE ? OR course LIKE ? OR feedback LIKE ?) "
            "AND (? = '' OR course = ?) ORDER BY rowid DESC",
            (f"%{q}%", f"%{q}%", f"%{q}%", course, course),
        ).fetchall()
    return jsonify([dict(r) for r in rows])


@app.route("/api/feedback", methods=["POST"])
def api_create_feedback():
    values, error = api_fields("student_name", "course", "feedback")
    if error:
        return error
    new_id = str(uuid.uuid4())
    with get_db() as conn:
        conn.execute(
            "INSERT INTO feedbacks (id, student_name, course, feedback) VALUES (?, ?, ?, ?)",
            (new_id, values["student_name"], values["course"], values["feedback"]),
        )
    return jsonify(id=new_id, **values), 201


@app.route("/api/feedback/<feedback_id>", methods=["GET"])
@api_admin_required
def api_get_feedback(feedback_id):
    with get_db() as conn:
        row = conn.execute(
            "SELECT id, student_name, course, feedback FROM feedbacks WHERE id = ?",
            (feedback_id,),
        ).fetchone()
    if row is None:
        return jsonify(error="Feedback not found."), 404
    return jsonify(dict(row))


@app.route("/api/feedback/<feedback_id>", methods=["PUT"])
@api_admin_required
def api_update_feedback(feedback_id):
    values, error = api_fields("student_name", "course", "feedback")
    if error:
        return error
    with get_db() as conn:
        cur = conn.execute(
            "UPDATE feedbacks SET student_name = ?, course = ?, feedback = ? WHERE id = ?",
            (values["student_name"], values["course"], values["feedback"], feedback_id),
        )
    if cur.rowcount == 0:
        return jsonify(error="Feedback not found."), 404
    return jsonify(id=feedback_id, **values)


@app.route("/api/feedback/<feedback_id>", methods=["DELETE"])
@api_admin_required
def api_delete_feedback(feedback_id):
    with get_db() as conn:
        cur = conn.execute("DELETE FROM feedbacks WHERE id = ?", (feedback_id,))
    if cur.rowcount == 0:
        return jsonify(error="Feedback not found."), 404
    return jsonify(message="Feedback deleted.")


@app.errorhandler(404)
def not_found(_error):
    if request.path.startswith("/api/"):
        return jsonify(error="Endpoint not found."), 404
    return render_template("404.html"), 404


init_db()

if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG", "0") == "1")
