import hmac
import os
import secrets
import sqlite3
from pathlib import Path

from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for


app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "local-development-key-change-me")
DATABASE = Path(app.instance_path) / "records.db"

SAMPLE_RECORDS = [
    ("Avery Johnson", "Grade 10", "avery@example.com", "Interested in the science club."),
    ("Jordan Lee", "Grade 11", "jordan@example.com", "Prefers email contact."),
    ("Sam Rivera", "Grade 9", "sam@example.com", "New student this semester."),
]


def get_db():
    if "db" not in g:
        Path(app.instance_path).mkdir(parents=True, exist_ok=True)
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = get_db()
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            grade TEXT NOT NULL,
            email TEXT NOT NULL DEFAULT '',
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS app_meta (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );
        """
    )
    seeded = db.execute("SELECT value FROM app_meta WHERE key = 'sample_data_added'").fetchone()
    if seeded is None:
        db.executemany(
            "INSERT INTO records (name, grade, email, notes) VALUES (?, ?, ?, ?)",
            SAMPLE_RECORDS,
        )
        db.execute("INSERT INTO app_meta (key, value) VALUES ('sample_data_added', 'yes')")
    db.commit()


@app.before_request
def protect_post_requests():
    if request.method == "POST":
        submitted = request.form.get("csrf_token", "")
        expected = session.get("csrf_token", "")
        if not expected or not hmac.compare_digest(submitted, expected):
            abort(400, description="Your form expired or could not be verified. Please go back and try again.")


@app.context_processor
def inject_csrf_token():
    def csrf_token():
        if "csrf_token" not in session:
            session["csrf_token"] = secrets.token_urlsafe(32)
        return session["csrf_token"]

    return {"csrf_token": csrf_token}


def find_record(record_id):
    record = get_db().execute("SELECT * FROM records WHERE id = ?", (record_id,)).fetchone()
    if record is None:
        abort(404)
    return record


def validate_record(form):
    record = {
        "name": form.get("name", "").strip(),
        "grade": form.get("grade", "").strip(),
        "email": form.get("email", "").strip(),
        "notes": form.get("notes", "").strip(),
    }
    errors = []
    if not record["name"]:
        errors.append("Name is required.")
    if not record["grade"]:
        errors.append("Grade or class is required.")
    if record["email"] and ("@" not in record["email"] or "." not in record["email"].rsplit("@", 1)[-1]):
        errors.append("Enter a valid email address, or leave the email field blank.")
    return record, errors


@app.route("/")
def index():
    query = request.args.get("q", "").strip()
    if query:
        pattern = f"%{query}%"
        records = get_db().execute(
            "SELECT * FROM records WHERE name LIKE ? OR grade LIKE ? OR email LIKE ? ORDER BY name COLLATE NOCASE",
            (pattern, pattern, pattern),
        ).fetchall()
    else:
        records = get_db().execute("SELECT * FROM records ORDER BY name COLLATE NOCASE").fetchall()
    return render_template("index.html", records=records, query=query)


@app.route("/records/new", methods=["GET", "POST"])
def create_record():
    record = {"name": "", "grade": "", "email": "", "notes": ""}
    errors = []
    if request.method == "POST":
        record, errors = validate_record(request.form)
        if not errors:
            db = get_db()
            db.execute(
                "INSERT INTO records (name, grade, email, notes) VALUES (?, ?, ?, ?)",
                (record["name"], record["grade"], record["email"], record["notes"]),
            )
            db.commit()
            flash(f"{record['name']} was added.", "success")
            return redirect(url_for("index"))
    return render_template("record_form.html", record=record, errors=errors, editing=False)


@app.route("/records/<int:record_id>")
def record_detail(record_id):
    return render_template("detail.html", record=find_record(record_id))


@app.route("/records/<int:record_id>/edit", methods=["GET", "POST"])
def edit_record(record_id):
    record = find_record(record_id)
    errors = []
    if request.method == "POST":
        values, errors = validate_record(request.form)
        if not errors:
            db = get_db()
            db.execute(
                "UPDATE records SET name = ?, grade = ?, email = ?, notes = ? WHERE id = ?",
                (values["name"], values["grade"], values["email"], values["notes"], record_id),
            )
            db.commit()
            flash(f"{values['name']} was updated.", "success")
            return redirect(url_for("record_detail", record_id=record_id))
        record = {**record, **values}
    return render_template("record_form.html", record=record, errors=errors, editing=True)


@app.route("/records/<int:record_id>/delete", methods=["GET", "POST"])
def delete_record(record_id):
    record = find_record(record_id)
    if request.method == "POST":
        db = get_db()
        db.execute("DELETE FROM records WHERE id = ?", (record_id,))
        db.commit()
        flash(f"{record['name']} was deleted.", "success")
        return redirect(url_for("index"))
    return render_template("delete.html", record=record)


with app.app_context():
    init_db()


if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
