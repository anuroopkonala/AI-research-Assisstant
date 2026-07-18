import sqlite3
import json
import os
from datetime import datetime


class LongTermMemory:
    """
    Persistent user-scoped research history. Stores per-user research sessions,
    file paths for generated reports, and captured log output for session replay.
    """

    def __init__(self, db_path: str = "user_memory.db"):
        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()

            # Base table creation
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS research_sessions (
                    session_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT,
                    user_query TEXT,
                    topic TEXT,
                    objectives TEXT,
                    summary TEXT
                )
            """)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS user_preferences (
                    key TEXT PRIMARY KEY,
                    value TEXT
                )
            """)

            # Safe schema migrations — add columns if they don't exist yet
            existing = {row[1] for row in cursor.execute("PRAGMA table_info(research_sessions)")}
            migrations = [
                ("username", "TEXT"),
                ("txt_path", "TEXT"),
                ("pdf_path", "TEXT"),
                ("logs",     "TEXT"),
            ]
            for col_name, col_type in migrations:
                if col_name not in existing:
                    cursor.execute(
                        f"ALTER TABLE research_sessions ADD COLUMN {col_name} {col_type}"
                    )

            conn.commit()

    def save_session(
        self,
        user_query: str,
        topic: str,
        objectives: list,
        summary: str,
        username: str = "",
        txt_path: str = "",
        pdf_path: str = "",
        logs: list = None,
    ) -> int:
        """Inserts a new research session row and returns its session_id."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO research_sessions
                    (timestamp, user_query, topic, objectives, summary, username, txt_path, pdf_path, logs)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    datetime.now().isoformat(),
                    user_query,
                    topic,
                    json.dumps(objectives),
                    summary[:1000],
                    username,
                    txt_path,
                    pdf_path,
                    json.dumps(logs or []),
                ),
            )
            conn.commit()
            return cursor.lastrowid

    def get_recent_sessions(self, username: str, limit: int = 20) -> list:
        """Returns recent sessions for the given user, newest first."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT session_id, timestamp, user_query, topic, objectives, summary, txt_path, pdf_path
                FROM research_sessions
                WHERE username = ?
                ORDER BY session_id DESC
                LIMIT ?
                """,
                (username, limit),
            )
            rows = cursor.fetchall()

        sessions = []
        for r in rows:
            sessions.append({
                "session_id": r[0],
                "timestamp":  r[1],
                "user_query": r[2],
                "topic":      r[3],
                "objectives": json.loads(r[4]) if r[4] else [],
                "summary":    r[5],
                "txt_path":   r[6] or "",
                "pdf_path":   r[7] or "",
            })
        return sessions

    def get_session_by_id(self, session_id: int, username: str) -> dict | None:
        """
        Returns full session data for a single session, scoped to the given username
        for security (prevents cross-user data access).
        """
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT session_id, timestamp, user_query, topic, objectives, summary,
                       txt_path, pdf_path, logs
                FROM research_sessions
                WHERE session_id = ? AND username = ?
                """,
                (session_id, username),
            )
            row = cursor.fetchone()

        if not row:
            return None

        return {
            "session_id": row[0],
            "timestamp":  row[1],
            "user_query": row[2],
            "topic":      row[3],
            "objectives": json.loads(row[4]) if row[4] else [],
            "summary":    row[5],
            "txt_path":   row[6] or "",
            "pdf_path":   row[7] or "",
            "logs":       json.loads(row[8]) if row[8] else [],
        }

    def search_memory(self, query: str, username: str = "") -> list:
        """Keyword search across recent sessions for the given user."""
        query_terms = query.lower().split()
        all_sessions = self.get_recent_sessions(username=username, limit=30)
        matching = []
        for s in all_sessions:
            text = f"{s['user_query']} {s['topic']} {' '.join(s['objectives'])}".lower()
            if any(t in text for t in query_terms if len(t) > 3):
                matching.append(s)
        return matching
