from flask import Flask, request, redirect, session, render_template_string
import sqlite3
from functools import wraps
from datetime import datetime
import os

app = Flask(__name__)
app.secret_key = "securekey"

DB_PATH = "system.db"

SYSTEM_NAME = "Information System Platform"
BUILD = "Build 2026.40"
TERMINAL_NAME = "OPS Terminal LN-042"


# -----------------------------
# DATABASE
# -----------------------------

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def db_execute(query, params=()):
    conn = get_db()
    conn.execute(query, params)
    conn.commit()
    conn.close()


def db_query(query, params=(), one=False):
    conn = get_db()
    cur = conn.execute(query, params)
    rows = cur.fetchall()
    conn.close()

    if one:
        return rows[0] if rows else None
    return rows


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


# -----------------------------
# INIT DATABASE
# -----------------------------

def init_db():

    conn = get_db()

    conn.executescript("""
    CREATE TABLE IF NOT EXISTS users(
        username TEXT PRIMARY KEY,
        password TEXT,
        role TEXT,
        force_password_change INTEGER
    );

    CREATE TABLE IF NOT EXISTS records(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT,
        details TEXT,
        status TEXT,
        created_by TEXT,
        created_at TEXT
    );

    CREATE TABLE IF NOT EXISTS notes(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        body TEXT,
        created_by TEXT,
        created_at TEXT
    );

    CREATE TABLE IF NOT EXISTS activity(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ts TEXT,
        username TEXT,
        action TEXT
    );
    """)

    conn.commit()
    conn.close()

    # Seed users if empty
    if not db_query("SELECT username FROM users LIMIT 1"):

        db_execute(
            "INSERT INTO users VALUES (?,?,?,?)",
            ("PC1024", "pass", "Police Constable", 0)
        )

        db_execute(
            "INSERT INTO users VALUES (?,?,?,?)",
            ("SGT205", "pass", "Sergeant", 0)
        )

        db_execute(
            "INSERT INTO users VALUES (?,?,?,?)",
            ("ADMIN01", "pass", "System Administrator", 0)
        )


init_db()


# -----------------------------
# HELPERS
# -----------------------------

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if "user" not in session:
            return redirect("/")
        return fn(*args, **kwargs)
    return wrapper


def current_user():
    return session.get("user", "")


def log_action(username, action):

    db_execute(
        "INSERT INTO activity(ts,username,action) VALUES (?,?,?)",
        (now(), username, action)
    )


# -----------------------------
# LOGIN PAGE
# -----------------------------

LOGIN_PAGE = """
<h2>{{system}}</h2>

<form method="post">

User ID<br>
<input name="user"><br><br>

Password<br>
<input name="pw" type="password"><br><br>

<button>Login</button>

</form>

<p>{{terminal}}</p>
<p>{{build}}</p>
"""


@app.route("/", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        user = request.form.get("user", "").upper()
        pw = request.form.get("pw", "")

        row = db_query(
            "SELECT * FROM users WHERE username=?",
            (user,),
            one=True
        )

        if row and row["password"] == pw:

            session["user"] = user
            session["role"] = row["role"]

            log_action(user, "login")

            if row["force_password_change"] == 1:
                return redirect("/force-password")

            return redirect("/dashboard")

    return render_template_string(
        LOGIN_PAGE,
        system=SYSTEM_NAME,
        terminal=TERMINAL_NAME,
        build=BUILD
    )


# -----------------------------
# DASHBOARD
# -----------------------------

@app.route("/dashboard")
@login_required
def dashboard():

    r = db_query("SELECT COUNT(*) AS c FROM records", one=True)
    n = db_query("SELECT COUNT(*) AS c FROM notes", one=True)
    a = db_query("SELECT COUNT(*) AS c FROM activity", one=True)
    s = db_query("SELECT COUNT(*) AS c FROM users", one=True)

    record_count = r["c"] if r else 0
    note_count = n["c"] if n else 0
    activity_count = a["c"] if a else 0
    staff_count = s["c"] if s else 0

    html = f"""
    <h2>Dashboard</h2>

    <p>User: {current_user()}</p>

    <h3>System Overview</h3>

    Records: {record_count}<br>
    Notes: {note_count}<br>
    Activity: {activity_count}<br>
    Staff: {staff_count}<br>

    <br>

    <a href="/records">Records</a><br>
    <a href="/addnote">Add Note</a><br>
    <a href="/activity">Activity Log</a><br>

    <br>

    <a href="/logout">Logout</a>
    """

    return html


# -----------------------------
# RECORDS
# -----------------------------

@app.route("/records")
@login_required
def records():

    rows = db_query("SELECT * FROM records ORDER BY id DESC")

    html = "<h2>Records</h2>"

    for r in rows:

        html += f"""
        <p>
        #{r["id"]} - {r["title"]} ({r["status"]})
        </p>
        """

    html += '<br><a href="/dashboard">Back</a>'

    return html


# -----------------------------
# ADD NOTE
# -----------------------------

@app.route("/addnote", methods=["GET", "POST"])
@login_required
def addnote():

    if request.method == "POST":

        body = request.form.get("note", "")

        db_execute(
            "INSERT INTO notes(body,created_by,created_at) VALUES (?,?,?)",
            (body, current_user(), now())
        )

        log_action(current_user(), "note added")

    return """
    <h2>Add Note</h2>

    <form method="post">
    <textarea name="note"></textarea><br><br>
    <button>Save</button>
    </form>

    <br>

    <a href="/dashboard">Back</a>
    """


# -----------------------------
# ACTIVITY LOG
# -----------------------------

@app.route("/activity")
@login_required
def activity():

    rows = db_query("SELECT * FROM activity ORDER BY id DESC")

    html = "<h2>Activity Log</h2>"

    for r in rows:

        html += f"""
        <p>{r["ts"]} - {r["username"]} - {r["action"]}</p>
        """

    html += '<br><a href="/dashboard">Back</a>'

    return html


# -----------------------------
# FORCE PASSWORD CHANGE
# -----------------------------

@app.route("/force-password", methods=["GET", "POST"])
@login_required
def force_password():

    if request.method == "POST":

        new = request.form.get("new", "")

        db_execute(
            "UPDATE users SET password=?,force_password_change=0 WHERE username=?",
            (new, current_user())
        )

        log_action(current_user(), "password changed")

        return redirect("/dashboard")

    return """
    <h2>Password Change Required</h2>

    <form method="post">
    New Password<br>
    <input name="new"><br><br>
    <button>Update</button>
    </form>
    """


# -----------------------------
# LOGOUT
# -----------------------------

@app.route("/logout")
def logout():

    session.clear()

    return redirect("/")


# -----------------------------
# RUN
# -----------------------------

if __name__ == "__main__":
    app.run(debug=True)