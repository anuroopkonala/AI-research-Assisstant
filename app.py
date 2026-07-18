import sys
import os
import re
import time
import json
import sqlite3
import threading
from datetime import datetime, timedelta
from flask import Flask, render_template, request, Response, send_file, jsonify, redirect, url_for, session
from werkzeug.security import generate_password_hash, check_password_hash

# Add project root to sys.path for internal imports
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from agents.supervisor import SupervisorAgent
from memory.long_term_memory import LongTermMemory
from utils.otp_mailer import generate_otp, send_otp_email

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "research_assistant_secure_key_session")

BASE_DIR  = os.path.dirname(os.path.abspath(__file__))
DB_PATH   = os.path.join(BASE_DIR, "users.db")
MEM_DB    = os.path.join(BASE_DIR, "user_memory.db")

# In-memory OTP store: { email -> {otp, expires_at} }
otp_store: dict = {}


# ---------------------------------------------------------------------------
# Database Initialisation
# ---------------------------------------------------------------------------

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            username      TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            email         TEXT
        )
    """)
    # Safe migration: add email column to existing databases
    existing_cols = {row[1] for row in cursor.execute("PRAGMA table_info(users)")}
    if "email" not in existing_cols:
        cursor.execute("ALTER TABLE users ADD COLUMN email TEXT")
    conn.commit()
    conn.close()


init_db()


# ---------------------------------------------------------------------------
# Per-request research state (single global task, one active research at a time)
# ---------------------------------------------------------------------------

class ResearchState:
    def __init__(self):
        self.lock          = threading.Lock()
        self.status        = "idle"
        self.query         = ""
        self.max_iterations = 4
        self.logs          = []
        self.error_message = ""
        self.txt_path      = ""
        self.pdf_path      = ""
        self.session_id    = None  # DB session_id once persisted

    def start(self, query, max_iterations, txt_path, pdf_path):
        with self.lock:
            self.status         = "running"
            self.query          = query
            self.max_iterations = max_iterations
            self.logs           = [f'[System] Initiating deep research pipeline on topic: "{query}"...']
            self.error_message  = ""
            self.txt_path       = txt_path
            self.pdf_path       = pdf_path
            self.session_id     = None

    def add_log(self, text):
        with self.lock:
            clean = text.strip()
            if clean:
                self.logs.append(clean)

    def complete(self, session_id=None):
        with self.lock:
            self.status     = "completed"
            self.session_id = session_id

    def fail(self, error_msg):
        with self.lock:
            self.status        = "error"
            self.error_message = error_msg
            self.logs.append(f"[ERROR] Pipeline crashed: {error_msg}")

    def get_snapshot(self):
        with self.lock:
            return {
                "status":         self.status,
                "query":          self.query,
                "max_iterations": self.max_iterations,
                "logs_count":     len(self.logs),
                "error_message":  self.error_message,
                "session_id":     self.session_id,
            }


state = ResearchState()


# ---------------------------------------------------------------------------
# DualLogger — bridges stdout to the global state log buffer
# ---------------------------------------------------------------------------

class DualLogger:
    def __init__(self, original_stdout, state_obj):
        self.original_stdout = original_stdout
        self.state  = state_obj
        self.buffer = ""

    def write(self, text):
        if not text:
            return
        if isinstance(text, bytes):
            try:
                text = text.decode("utf-8", errors="replace")
            except Exception:
                text = str(text)
        try:
            self.original_stdout.write(text)
        except Exception:
            pass
        try:
            self.original_stdout.flush()
        except Exception:
            pass

        self.buffer += text
        if "\n" in self.buffer:
            lines = self.buffer.split("\n")
            self.buffer = lines[-1]
            for line in lines[:-1]:
                clean = line.strip()
                if clean:
                    self.state.add_log(clean)

    def flush(self):
        try:
            self.original_stdout.flush()
        except Exception:
            pass


sys.stdout = DualLogger(sys.stdout, state)


# ---------------------------------------------------------------------------
# Helper — generate per-user report file paths
# ---------------------------------------------------------------------------

def make_report_paths(username: str, query: str) -> tuple[str, str]:
    """Returns (txt_path, pdf_path) under reports/<username>/."""
    slug      = re.sub(r"[^a-zA-Z0-9]+", "_", query[:40]).strip("_").lower()
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    user_dir  = os.path.join(BASE_DIR, "reports", username)
    os.makedirs(user_dir, exist_ok=True)
    base     = os.path.join(user_dir, f"{timestamp}_{slug}")
    return base + ".txt", base + ".pdf"


# ---------------------------------------------------------------------------
# Auth Routes
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    if "username" not in session:
        return redirect(url_for("login"))
    return render_template("index.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()
        if not username or not password:
            return render_template("login.html", error="Username and password are required.")
        conn   = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("SELECT password_hash FROM users WHERE username = ?", (username,))
        row = cursor.fetchone()
        conn.close()
        if row and check_password_hash(row[0], password):
            session["username"] = username
            return redirect(url_for("index"))
        return render_template("login.html", error="Invalid username or password.")
    return render_template("login.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    """
    Accepts username, email, password, and otp fields from the multi-step
    registration form. Re-validates OTP server-side before creating the account.
    Returns JSON when called via AJAX (Accept: application/json or X-Requested-With).
    """
    if request.method == "POST":
        # Support both form-data and JSON bodies
        if request.is_json:
            data     = request.get_json() or {}
            username = data.get("username", "").strip()
            email    = data.get("email", "").strip().lower()
            password = data.get("password", "").strip()
            otp_val  = data.get("otp", "").strip()
        else:
            username = request.form.get("username", "").strip()
            email    = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "").strip()
            otp_val  = request.form.get("otp", "").strip()

        # Validation
        if not username or not email or not password or not otp_val:
            return jsonify({"success": False, "message": "All fields are required."}), 400

        if len(username) < 3:
            return jsonify({"success": False, "message": "Username must be at least 3 characters."}), 400

        # OTP server-side validation
        record = otp_store.get(email)
        if not record:
            return jsonify({"success": False, "message": "No OTP was requested for this email."}), 400
        if datetime.now() > record["expires_at"]:
            otp_store.pop(email, None)
            return jsonify({"success": False, "message": "OTP expired. Please request a new one."}), 400
        if record["otp"] != otp_val:
            return jsonify({"success": False, "message": "Incorrect verification code."}), 400

        # Create account
        password_hash = generate_password_hash(password)
        conn   = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        try:
            cursor.execute(
                "INSERT INTO users (username, password_hash, email) VALUES (?, ?, ?)",
                (username, password_hash, email),
            )
            conn.commit()
            conn.close()
            otp_store.pop(email, None)  # Clean up used OTP
            session["username"] = username
            return jsonify({"success": True, "redirect": "/"})
        except sqlite3.IntegrityError:
            conn.close()
            return jsonify({"success": False, "message": "Username already taken. Choose another."}), 409

    return render_template("register.html")


@app.route("/check_username")
def check_username():
    """Returns JSON indicating whether a given username is already taken."""
    username = request.args.get("username", "").strip()
    if not username or len(username) < 3:
        return jsonify({"available": False, "reason": "too_short"})
    conn   = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT 1 FROM users WHERE username = ?", (username,))
    exists = cursor.fetchone() is not None
    conn.close()
    return jsonify({"available": not exists, "reason": "taken" if exists else "ok"})


# ---------------------------------------------------------------------------
# OTP Routes
# ---------------------------------------------------------------------------

@app.route("/send_otp", methods=["POST"])
def send_otp():
    """
    Step-1 of registration: validates email uniqueness, generates OTP,
    stores it server-side with 10-min expiry, and fires the verification
    email in a background thread so the response is returned immediately
    without blocking on SMTP latency.
    """
    data  = request.get_json() or {}
    email = data.get("email", "").strip().lower()

    # Basic email format check
    if not email or not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
        return jsonify({"success": False, "message": "Enter a valid email address."}), 400

    # Check email not already registered
    conn   = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT 1 FROM users WHERE email = ?", (email,))
    taken = cursor.fetchone() is not None
    conn.close()
    if taken:
        return jsonify({"success": False, "message": "An account with this email already exists."}), 409

    otp = generate_otp()
    otp_store[email] = {
        "otp":        otp,
        "expires_at": datetime.now() + timedelta(minutes=10),
    }

    def _send_async(to_email: str, code: str):
        """Background worker: delivers OTP email and removes entry on failure."""
        ok = send_otp_email(to_email, code)
        if not ok:
            # Remove the stored OTP so the user can retry without a stale entry
            otp_store.pop(to_email, None)
            print(f"[OTP] Async email delivery failed for {to_email}. OTP entry cleared.")

    threading.Thread(target=_send_async, args=(email, otp), daemon=True).start()

    return jsonify({"success": True, "message": f"Verification code sent to {email}"})


@app.route("/verify_otp", methods=["POST"])
def verify_otp():
    """Pre-checks an OTP without consuming it (optional inline validation step)."""
    data    = request.get_json() or {}
    email   = data.get("email", "").strip().lower()
    otp_val = data.get("otp", "").strip()

    record = otp_store.get(email)
    if not record:
        return jsonify({"valid": False, "message": "No OTP was requested for this email."})
    if datetime.now() > record["expires_at"]:
        otp_store.pop(email, None)
        return jsonify({"valid": False, "message": "OTP has expired."})
    if record["otp"] != otp_val:
        return jsonify({"valid": False, "message": "Incorrect code."})
    return jsonify({"valid": True})


@app.route("/logout")
def logout():
    session.pop("username", None)
    return redirect(url_for("login"))


# ---------------------------------------------------------------------------
# Research State API
# ---------------------------------------------------------------------------

@app.route("/status")
def get_status():
    if "username" not in session:
        return jsonify({"status": "unauthorized"}), 401
    return jsonify(state.get_snapshot())


@app.route("/run_research")
def run_research():
    if "username" not in session:
        return Response(
            'data: {"message": "Unauthorized", "error": true}\n\n',
            mimetype="text/event-stream",
        )

    username       = session["username"]
    query          = request.args.get("query", "").strip()
    max_iterations = int(request.args.get("max_iterations", 4))
    snapshot       = state.get_snapshot()

    if snapshot["status"] != "running" and query:
        txt_path, pdf_path = make_report_paths(username, query)
        state.start(query, max_iterations, txt_path, pdf_path)

        def worker():
            try:
                def check_cancelled():
                    return state.status != "running"

                supervisor = SupervisorAgent(
                    max_iterations=max_iterations,
                    min_kb_chunks=80,
                    min_sources=10,
                    check_cancellation_callback=check_cancelled,
                )
                supervisor.run_deep_research(query=query, output_file=txt_path)

                # Persist session with captured logs
                memory = LongTermMemory(db_path=MEM_DB)
                sid = memory.save_session(
                    user_query=query,
                    topic=query,
                    objectives=[],
                    summary="\n".join(state.logs[-10:]),
                    username=username,
                    txt_path=txt_path,
                    pdf_path=pdf_path,
                    logs=list(state.logs),
                )
                state.complete(session_id=sid)
            except KeyboardInterrupt:
                pass  # Cancellation is already handled by state.fail
            except Exception as e:
                state.fail(str(e))

        threading.Thread(target=worker, daemon=True).start()

    def event_generator():
        client_index = 0
        while True:
            snap       = state.get_snapshot()
            total_logs = len(state.logs)
            while client_index < total_logs:
                line     = state.logs[client_index]
                is_error = line.startswith("[ERROR]")
                yield f"data: {json.dumps({'message': line, 'error': is_error})}\n\n"
                client_index += 1
            if snap["status"] in ("completed", "error") and client_index >= total_logs:
                break
            time.sleep(0.25)

    return Response(event_generator(), mimetype="text/event-stream")


@app.route("/cancel_research", methods=["POST", "GET"])
def cancel_research():
    if "username" not in session:
        return jsonify({"error": "Unauthorized"}), 401
    state.fail("Research pipeline terminated by user request.")
    return jsonify({"status": "cancelled"})


def _resolve_file_path(field: str, session_id: int | None) -> str:
    """
    Three-tier file path resolution for download routes.

    Priority order:
      1. Explicit ?session_id= param  — serve that specific archived session.
      2. In-memory state path         — current or most-recently completed run
                                        (populated while server is running).
      3. DB fallback                  — most recent session stored in the database
                                        for the logged-in user.  Covers the case
                                        where the server was restarted and the
                                        in-memory state was wiped.
    """
    username = session.get("username", "")

    # Tier 1 — explicit session requested
    if session_id:
        memory = LongTermMemory(db_path=MEM_DB)
        rec    = memory.get_session_by_id(session_id, username)
        return rec[field] if rec else ""

    # Tier 2 — live in-memory state still has the path
    in_memory = state.pdf_path if field == "pdf_path" else state.txt_path
    if in_memory and os.path.exists(in_memory):
        return in_memory

    # Tier 3 — server was restarted; fall back to the most recent DB record
    if username:
        memory   = LongTermMemory(db_path=MEM_DB)
        sessions = memory.get_recent_sessions(username=username, limit=1)
        if sessions:
            return sessions[0].get(field, "")

    return ""


# ---------------------------------------------------------------------------
# Download Routes (support optional ?session_id= for archived sessions)
# ---------------------------------------------------------------------------

@app.route("/download_pdf")
def download_pdf():
    if "username" not in session:
        return "Unauthorized", 401

    path = _resolve_file_path("pdf_path", request.args.get("session_id", type=int))
    if path and os.path.exists(path):
        return send_file(path, as_attachment=True, download_name="research_report.pdf")
    return "PDF report not found. Run a research task first.", 404


@app.route("/download_report")
def download_report():
    if "username" not in session:
        return "Unauthorized", 401

    path = _resolve_file_path("txt_path", request.args.get("session_id", type=int))
    if path and os.path.exists(path):
        return send_file(path, as_attachment=True, download_name="research_report.txt")
    return "Markdown report not found. Run a research task first.", 404


# ---------------------------------------------------------------------------
# History API
# ---------------------------------------------------------------------------

@app.route("/api/history")
def api_history():
    """Returns the logged-in user's recent research sessions (newest first)."""
    if "username" not in session:
        return jsonify({"error": "Unauthorized"}), 401
    memory   = LongTermMemory(db_path=MEM_DB)
    sessions = memory.get_recent_sessions(username=session["username"], limit=30)
    # Return lightweight list for sidebar rendering
    return jsonify([
        {
            "session_id": s["session_id"],
            "user_query": s["user_query"],
            "topic":      s["topic"],
            "timestamp":  s["timestamp"],
        }
        for s in sessions
    ])


@app.route("/api/session/<int:session_id>")
def api_session(session_id):
    """Returns full session data scoped to the authenticated user."""
    if "username" not in session:
        return jsonify({"error": "Unauthorized"}), 401
    memory = LongTermMemory(db_path=MEM_DB)
    rec    = memory.get_session_by_id(session_id, session["username"])
    if not rec:
        return jsonify({"error": "Session not found"}), 404
    return jsonify(rec)


# ---------------------------------------------------------------------------
# Entry Point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    app.run(port=5000, debug=True)
