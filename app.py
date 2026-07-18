import sys
import os
import time
import json
import sqlite3
import threading
from flask import Flask, render_template, request, Response, send_file, jsonify, redirect, url_for, session
from werkzeug.security import generate_password_hash, check_password_hash

# Add project root directory to sys.path to resolve internal imports correctly
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from agents.supervisor import SupervisorAgent

app = Flask(__name__)
app.secret_key = "research_assistant_secure_key_session"
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "users.db")


# Database Initialization function
def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()


init_db()


# Persistent thread-safe Research State Manager
class ResearchState:
    def __init__(self):
        self.lock = threading.Lock()
        self.status = "idle"  # "idle", "running", "completed", "error"
        self.query = ""
        self.max_iterations = 4
        self.logs = []
        self.error_message = ""

    def start(self, query, max_iterations):
        with self.lock:
            self.status = "running"
            self.query = query
            self.max_iterations = max_iterations
            self.logs = [f"[System] Initiating deep research pipeline on topic: \"{query}\"..."]
            self.error_message = ""

    def add_log(self, text):
        with self.lock:
            clean = text.strip()
            if clean:
                self.logs.append(clean)

    def complete(self):
        with self.lock:
            self.status = "completed"

    def fail(self, error_msg):
        with self.lock:
            self.status = "error"
            self.error_message = error_msg
            self.logs.append(f"[ERROR] Pipeline crashed: {error_msg}")

    def get_snapshot(self):
        with self.lock:
            return {
                "status": self.status,
                "query": self.query,
                "max_iterations": self.max_iterations,
                "logs_count": len(self.logs),
                "error_message": self.error_message
            }


state = ResearchState()


# DualLogger intercepts stdout and populates the global State object
class DualLogger:
    def __init__(self, original_stdout, state_obj):
        self.original_stdout = original_stdout
        self.state = state_obj
        self.buffer = ""

    def write(self, text):
        if not text:
            return

        # Handle bytes inputs dynamically
        if isinstance(text, bytes):
            try:
                text = text.decode('utf-8', errors='replace')
            except Exception:
                text = str(text)

        # Safely forward output to original console stream
        try:
            self.original_stdout.write(text)
        except TypeError:
            try:
                self.original_stdout.write(text.encode('utf-8', errors='replace'))
            except Exception:
                pass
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


# Globally capture stdout to pipeline logs into State
sys.stdout = DualLogger(sys.stdout, state)


@app.route('/')
def index():
    """Serves the main interactive dashboard, checking authentication."""
    if "username" not in session:
        return redirect(url_for("login"))
    return render_template("index.html")


@app.route('/login', methods=["GET", "POST"])
def login():
    """Renders login view and processes credentials."""
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()

        if not username or not password:
            return render_template("login.html", error="Username and password are required.")

        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("SELECT password_hash FROM users WHERE username = ?", (username,))
        row = cursor.fetchone()
        conn.close()

        if row and check_password_hash(row[0], password):
            session["username"] = username
            return redirect(url_for("index"))
        else:
            return render_template("login.html", error="Invalid username or password.")

    return render_template("login.html")


@app.route('/register', methods=["GET", "POST"])
def register():
    """Renders register view and stores hashed credentials."""
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()

        if not username or not password:
            return render_template("register.html", error="Username and password are required.")

        password_hash = generate_password_hash(password)

        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        try:
            cursor.execute("INSERT INTO users (username, password_hash) VALUES (?, ?)", (username, password_hash))
            conn.commit()
            conn.close()
            session["username"] = username
            return redirect(url_for("index"))
        except sqlite3.IntegrityError:
            conn.close()
            return render_template("register.html", error="Username already exists. Please pick another one.")

    return render_template("register.html")


@app.route('/check_username')
def check_username():
    """Returns JSON indicating whether a given username is already taken."""
    username = request.args.get('username', '').strip()
    if not username or len(username) < 3:
        return jsonify({"available": False, "reason": "too_short"})

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT 1 FROM users WHERE username = ?", (username,))
    exists = cursor.fetchone() is not None
    conn.close()

    return jsonify({"available": not exists, "reason": "taken" if exists else "ok"})


@app.route('/logout')
def logout():
    """Clears user session and redirects to login page."""
    session.pop("username", None)
    return redirect(url_for("login"))


@app.route('/status')
def get_status():
    """Returns the current active research state (for session recovery on page refresh)."""
    if "username" not in session:
        return jsonify({"status": "unauthorized"}), 401
    return jsonify(state.get_snapshot())


@app.route('/run_research')
def run_research():
    """Handles starting the thread (if idle) and streams logs from index 0 to client."""
    if "username" not in session:
        return Response("data: {\"message\": \"Unauthorized\", \"error\": true}\n\n", mimetype='text/event-stream')

    query = request.args.get('query', '').strip()
    max_iterations = int(request.args.get('max_iterations', 4))

    snapshot = state.get_snapshot()

    if snapshot["status"] != "running" and query:
        state.start(query, max_iterations)

        def worker():
            try:
                def check_cancelled():
                    # If status transitions out of running, it is cancelled
                    return state.status != "running"

                supervisor = SupervisorAgent(
                    max_iterations=max_iterations,
                    min_kb_chunks=80,
                    min_sources=10,
                    check_cancellation_callback=check_cancelled
                )
                supervisor.run_deep_research(query=query, output_file="output.txt")
                state.complete()
            except Exception as e:
                state.fail(str(e))

        threading.Thread(target=worker, daemon=True).start()

    def event_generator():
        client_index = 0
        while True:
            current_snapshot = state.get_snapshot()
            total_logs = len(state.logs)

            while client_index < total_logs:
                log_line = state.logs[client_index]
                is_error = log_line.startswith("[ERROR]")
                yield f"data: {json.dumps({'message': log_line, 'error': is_error})}\n\n"
                client_index += 1

            if current_snapshot["status"] == "completed" and client_index >= total_logs:
                break
            if current_snapshot["status"] == "error" and client_index >= total_logs:
                break

            time.sleep(0.25)

    return Response(event_generator(), mimetype='text/event-stream')


@app.route('/download_pdf')
def download_pdf():
    """Serves the generated ReportLab interactive PDF file."""
    if "username" not in session:
        return "Unauthorized", 401
    pdf_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output.pdf")
    if os.path.exists(pdf_path):
        return send_file(pdf_path, as_attachment=True, download_name="research_report.pdf")
    return "Error: PDF report has not been generated yet.", 404


@app.route('/download_report')
def download_report():
    """Serves the raw markdown output report."""
    if "username" not in session:
        return "Unauthorized", 401
    txt_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output.txt")
    if os.path.exists(txt_path):
        return send_file(txt_path, as_attachment=True, download_name="research_report.txt")
    return "Error: Markdown report has not been generated yet.", 404


@app.route('/cancel_research', methods=["POST", "GET"])
def cancel_research():
    """Cancels any running research task by transitioning state to idle/cancelled."""
    if "username" not in session:
        return jsonify({"error": "Unauthorized"}), 401
    
    # Mark status as error (crashed) to notify the worker callback
    state.fail("Research pipeline terminated by user request.")
    return jsonify({"status": "cancelled"})


if __name__ == '__main__':
    # Run the web server on port 5000
    app.run(port=5000, debug=True)
