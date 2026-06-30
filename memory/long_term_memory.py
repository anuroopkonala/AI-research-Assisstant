import sqlite3
import json
import os
from datetime import datetime


class LongTermMemory:
    """
    Persistent Long-Term Session Memory storing user research history,
    key takeaways, and personalized search preferences across sessions.
    """

    def __init__(self, db_path: str = "user_memory.db"):
        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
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
            conn.commit()

    def save_session(
        self,
        user_query: str,
        topic: str,
        objectives: list[str],
        summary: str,
    ):
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO research_sessions (timestamp, user_query, topic, objectives, summary)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    datetime.now().isoformat(),
                    user_query,
                    topic,
                    json.dumps(objectives),
                    summary[:1000],  # Store key executive summary
                ),
            )
            conn.commit()

    def get_recent_sessions(self, limit: int = 5) -> list[dict]:
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT timestamp, user_query, topic, objectives, summary FROM research_sessions ORDER BY session_id DESC LIMIT ?",
                (limit,),
            )
            rows = cursor.fetchall()

        sessions = []
        for r in rows:
            sessions.append({
                "timestamp": r[0],
                "user_query": r[1],
                "topic": r[2],
                "objectives": json.loads(r[3]) if r[3] else [],
                "summary": r[4],
            })
        return sessions

    def search_memory(self, query: str) -> list[dict]:
        query_terms = query.lower().split()
        all_sessions = self.get_recent_sessions(limit=20)
        matching = []
        for s in all_sessions:
            text = f"{s['user_query']} {s['topic']} {' '.join(s['objectives'])}".lower()
            if any(t in text for t in query_terms if len(t) > 3):
                matching.append(s)
        return matching
