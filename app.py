import sqlite3
import os
from datetime import date
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, flash, g, session
from werkzeug.security import generate_password_hash, check_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "handover.db")

app = Flask(__name__)
# IMPORTANT: change this to a random, secret value before deploying anywhere
# real (e.g. set it via an environment variable). Anyone who knows this key
# can forge login sessions.
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-key")


# ---------- Database helpers ----------

def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(exception=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = sqlite3.connect(DB_PATH)
    db.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    db.execute(
        """
        CREATE TABLE IF NOT EXISTS records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sl_no TEXT,
            item TEXT NOT NULL,
            brand TEXT,
            processor TEXT,
            ram TEXT,
            ssd TEXT,
            serial_no TEXT,
            charger_sn TEXT,
            qty INTEGER DEFAULT 1,
            receiver_name TEXT,
            receiver_dept TEXT,
            previous_users TEXT,
            remarks TEXT,
            prepared_by TEXT,
            received_by TEXT,
            checked_by TEXT,
            handover_date TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    db.commit()
    db.close()


# ---------- Auth helpers ----------

def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if session.get("user_id") is None:
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


@app.context_processor
def inject_user():
    return {"current_username": session.get("username")}


# ---------- Auth routes ----------

@app.route("/register", methods=["GET", "POST"])
def register():
    # If you don't want open self-registration, comment out this route
    # (or add an invite-code check) once your team accounts are created.
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm", "")

        if not username or not password:
            flash("Username and password are required.", "error")
            return render_template("register.html")
        if password != confirm:
            flash("Passwords do not match.", "error")
            return render_template("register.html")
        if len(password) < 6:
            flash("Password must be at least 6 characters.", "error")
            return render_template("register.html")

        db = get_db()
        existing = db.execute(
            "SELECT id FROM users WHERE username = ?", (username,)
        ).fetchone()
        if existing:
            flash("That username is already taken.", "error")
            return render_template("register.html")

        db.execute(
            "INSERT INTO users (username, password_hash) VALUES (?, ?)",
            (username, generate_password_hash(password)),
        )
        db.commit()
        flash("Account created. Please log in.", "success")
        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        db = get_db()
        user = db.execute(
            "SELECT * FROM users WHERE username = ?", (username,)
        ).fetchone()

        if user is None or not check_password_hash(user["password_hash"], password):
            flash("Invalid username or password.", "error")
            return render_template("login.html")

        session.clear()
        session["user_id"] = user["id"]
        session["username"] = user["username"]
        flash(f"Welcome back, {user['username']}!", "success")
        next_url = request.args.get("next") or url_for("index")
        return redirect(next_url)

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("login"))


# ---------- Routes ----------

@app.route("/")
@login_required
def index():
    db = get_db()
    query = request.args.get("q", "").strip()
    if query:
        like = f"%{query}%"
        rows = db.execute(
            """SELECT * FROM records
               WHERE item LIKE ? OR brand LIKE ? OR serial_no LIKE ?
                  OR receiver_name LIKE ? OR previous_users LIKE ?
               ORDER BY id DESC""",
            (like, like, like, like, like),
        ).fetchall()
    else:
        rows = db.execute("SELECT * FROM records ORDER BY id DESC").fetchall()
    return render_template("index.html", records=rows, query=query)


@app.route("/record/<int:record_id>")
@login_required
def view_record(record_id):
    db = get_db()
    record = db.execute("SELECT * FROM records WHERE id = ?", (record_id,)).fetchone()
    if record is None:
        flash("Record not found.", "error")
        return redirect(url_for("index"))
    return render_template("view.html", r=record)


@app.route("/new", methods=["GET", "POST"])
@login_required
def new_record():
    if request.method == "POST":
        save_record(None)
        flash("Record created.", "success")
        return redirect(url_for("index"))
    return render_template("form.html", r=None, today=date.today().isoformat())


@app.route("/record/<int:record_id>/edit", methods=["GET", "POST"])
@login_required
def edit_record(record_id):
    db = get_db()
    record = db.execute("SELECT * FROM records WHERE id = ?", (record_id,)).fetchone()
    if record is None:
        flash("Record not found.", "error")
        return redirect(url_for("index"))
    if request.method == "POST":
        save_record(record_id)
        flash("Record updated.", "success")
        return redirect(url_for("view_record", record_id=record_id))
    return render_template("form.html", r=record, today=date.today().isoformat())


@app.route("/record/<int:record_id>/delete", methods=["POST"])
@login_required
def delete_record(record_id):
    db = get_db()
    db.execute("DELETE FROM records WHERE id = ?", (record_id,))
    db.commit()
    flash("Record deleted.", "success")
    return redirect(url_for("index"))


def save_record(record_id):
    db = get_db()
    fields = {
        "sl_no": request.form.get("sl_no", "").strip(),
        "item": request.form.get("item", "").strip(),
        "brand": request.form.get("brand", "").strip(),
        "processor": request.form.get("processor", "").strip(),
        "ram": request.form.get("ram", "").strip(),
        "ssd": request.form.get("ssd", "").strip(),
        "serial_no": request.form.get("serial_no", "").strip(),
        "charger_sn": request.form.get("charger_sn", "").strip(),
        "qty": request.form.get("qty") or 1,
        "receiver_name": request.form.get("receiver_name", "").strip(),
        "receiver_dept": request.form.get("receiver_dept", "").strip(),
        "previous_users": request.form.get("previous_users", "").strip(),
        "remarks": request.form.get("remarks", "").strip(),
        "prepared_by": request.form.get("prepared_by", "").strip(),
        "received_by": request.form.get("received_by", "").strip(),
        "checked_by": request.form.get("checked_by", "").strip(),
        "handover_date": request.form.get("handover_date", "").strip(),
    }
    if record_id is None:
        columns = ", ".join(fields.keys())
        placeholders = ", ".join(["?"] * len(fields))
        db.execute(
            f"INSERT INTO records ({columns}) VALUES ({placeholders})",
            list(fields.values()),
        )
    else:
        set_clause = ", ".join(f"{k} = ?" for k in fields.keys())
        db.execute(
            f"UPDATE records SET {set_clause} WHERE id = ?",
            list(fields.values()) + [record_id],
        )
    db.commit()


if __name__ == "__main__":
    init_db()
    app.run(debug=True, host="0.0.0.0", port=5000)
