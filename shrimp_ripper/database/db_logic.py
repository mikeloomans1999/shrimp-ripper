"""
Module for interacting with the SQLite database.

"""

import json
import os
import sqlite3
import sys
from pathlib import Path
from typing import Optional, Union


def get_default_database_path() -> Path:
    """Return a writable, per-user location for Shrimp Ripper runtime data."""
    if sys.platform == "win32":
        data_root = Path(
            os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")
        )
        app_dir = data_root / "ShrimpRipper"
    elif sys.platform == "darwin":
        app_dir = Path.home() / "Library" / "Application Support" / "ShrimpRipper"
    else:
        data_root = Path(
            os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")
        )
        app_dir = data_root / "shrimp_ripper"

    app_dir.mkdir(parents=True, exist_ok=True)
    return app_dir / "shrimp_ripper.db"


class Database:
    def __init__(self, db_path: Optional[Union[str, Path]] = None):
        resolved_path = Path(db_path) if db_path is not None else get_default_database_path()
        self.db_path = resolved_path
        self.conn = sqlite3.connect(resolved_path, check_same_thread=False)
        self.create_tables()

    def create_tables(self):
        with self.conn:
            self.conn.execute(
                """
                CREATE TABLE IF NOT EXISTS user_positions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    eye_distance REAL NOT NULL,
                    shoulder_distance REAL NOT NULL,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """
            )
            self.conn.execute(
                """
                CREATE TABLE IF NOT EXISTS posture_scores (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    score REAL NOT NULL,
                    duration INTEGER DEFAULT 1,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """
            )
            self.conn.execute(
                """
                CREATE TABLE IF NOT EXISTS posture_warnings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """
            )
            self.conn.execute(
                """
                CREATE TABLE IF NOT EXISTS user_gamification (
                    xp INTEGER DEFAULT 0,
                    level INTEGER DEFAULT 1
                )
            """
            )
            self.conn.execute(
                """
                CREATE TABLE IF NOT EXISTS app_settings (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    data TEXT NOT NULL
                )
            """
            )
            # Ensure at least one row exists in user_gamification
            cursor = self.conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM user_gamification")
            if cursor.fetchone()[0] == 0:
                self.conn.execute("INSERT INTO user_gamification (xp, level) VALUES (0, 1)")

            # Migration: Add duration column if it doesn't exist
            cursor = self.conn.cursor()
            cursor.execute("PRAGMA table_info(posture_scores)")
            columns = [column[1] for column in cursor.fetchall()]
            if "duration" not in columns:
                self.conn.execute(
                    "ALTER TABLE posture_scores ADD COLUMN duration INTEGER DEFAULT 1"
                )

    def save_position(self, eye_dist, shoulder_dist):
        with self.conn:
            self.conn.execute(
                "INSERT INTO user_positions (eye_distance, shoulder_distance) VALUES (?, ?)",
                (eye_dist, shoulder_dist),
            )

    def save_score(self, score, duration=1):
        with self.conn:
            self.conn.execute(
                "INSERT INTO posture_scores (score, duration) VALUES (?, ?)",
                (score, duration),
            )

    def save_warning(self):
        with self.conn:
            self.conn.execute("INSERT INTO posture_warnings DEFAULT VALUES")

    def get_scores(self, limit=1000, interval="minute"):
        """
        Retrieves scores from the database with optional aggregation.
        interval: 'minute', 'hour', 'day', or 'smart'
        """
        cursor = self.conn.cursor()

        if interval == "minute":
            # Just get the raw scores (which should be minute averages now)
            cursor.execute(
                "SELECT id, score, timestamp, duration FROM posture_scores ORDER BY timestamp DESC LIMIT ?",
                (limit,),
            )
        elif interval == "hour":
            cursor.execute(
                """
                SELECT MIN(id), AVG(score), strftime('%Y-%m-%d %H:00:00', timestamp) as ts, SUM(duration)
                FROM posture_scores 
                GROUP BY ts 
                ORDER BY ts DESC 
                LIMIT ?
            """,
                (limit,),
            )
        elif interval == "day":
            cursor.execute(
                """
                SELECT MIN(id), AVG(score), strftime('%Y-%m-%d 00:00:00', timestamp) as ts, SUM(duration)
                FROM posture_scores 
                GROUP BY ts 
                ORDER BY ts DESC 
                LIMIT ?
            """,
                (limit,),
            )
        else:  # Default or 'smart'
            # Smart: Minute for last 24h, Hour for anything older
            cursor.execute(
                """
                SELECT id, score, timestamp, duration FROM posture_scores 
                WHERE timestamp >= datetime('now', '-1 day')
                UNION ALL
                SELECT MIN(id), AVG(score), strftime('%Y-%m-%d %H:00:00', timestamp) as ts, SUM(duration)
                FROM posture_scores 
                WHERE timestamp < datetime('now', '-1 day')
                GROUP BY ts
                ORDER BY timestamp DESC
                LIMIT ?
            """,
                (limit,),
            )

        return cursor.fetchall()

    def get_warnings(self, days=7):
        """Retrieves recent warnings for timeline visualization."""
        cursor = self.conn.cursor()
        cursor.execute(
            "SELECT timestamp FROM posture_warnings WHERE timestamp >= datetime('now', ? || ' days') ORDER BY timestamp DESC",
            (f"-{days}",),
        )
        return [row[0] for row in cursor.fetchall()]

    def get_stats(self, threshold=60.0):
        """Returns aggregate statistics based on duration."""
        cursor = self.conn.cursor()

        # Gamification data
        cursor.execute("SELECT xp, level FROM user_gamification LIMIT 1")
        row = cursor.fetchone()
        xp = row[0] if row else 0
        level = row[1] if row else 1

        # Total duration
        cursor.execute("SELECT SUM(duration), AVG(score) FROM posture_scores")
        row = cursor.fetchone()
        total_min = row[0] if row and row[0] is not None else 0
        avg_score = row[1] if row and row[1] is not None else 100.0

        # Good posture duration
        cursor.execute(
            "SELECT SUM(duration) FROM posture_scores WHERE score >= ?", (threshold,)
        )
        good_min = cursor.fetchone()[0] or 0

        # Bad posture duration
        cursor.execute(
            "SELECT SUM(duration) FROM posture_scores WHERE score < ?", (threshold,)
        )
        bad_min = cursor.fetchone()[0] or 0

        # Frequency data for graph (Score vs Hours)
        # Group scores by 5% buckets
        cursor.execute(
            """
            SELECT CAST(score / 5 as INTEGER) * 5 as bucket, SUM(duration) / 60.0 as hours
            FROM posture_scores
            GROUP BY bucket
            ORDER BY bucket
        """
        )
        frequency_data = cursor.fetchall()

        # Sectional breakdown (>90, >80, >70, etc.)
        sections = [90, 80, 70, 60]
        sectional_data = {}
        for s in sections:
            cursor.execute(
                "SELECT SUM(duration) FROM posture_scores WHERE score >= ?", (s,)
            )
            dur = cursor.fetchone()[0] or 0
            sectional_data[s] = (dur / total_min * 100) if total_min > 0 else 0

        # Daily usage (all days)
        cursor.execute(
            """
            SELECT strftime('%Y-%m-%d', timestamp) as day, SUM(duration) / 60.0 as hours
            FROM posture_scores
            GROUP BY day
            ORDER BY day ASC
        """
        )
        daily_usage = cursor.fetchall()

        # Improvements calculation: warnings followed by a score >= threshold within 5 minutes
        cursor.execute(
            """
            SELECT COUNT(*)
            FROM posture_warnings w
            WHERE EXISTS (
                SELECT 1 FROM posture_scores s
                WHERE s.timestamp > w.timestamp
                  AND s.timestamp <= datetime(w.timestamp, '+5 minutes')
                  AND s.score >= ?
            )
        """,
            (threshold,),
        )
        improvements = cursor.fetchone()[0] or 0

        return {
            "total_hours": (total_min or 0) / 60.0,
            "avg_score": avg_score or 100.0,
            "good_hours": (good_min or 0) / 60.0,
            "bad_hours": (bad_min or 0) / 60.0,
            "frequency_data": frequency_data,
            "sectional_data": sectional_data,
            "weekly_usage": daily_usage,
            "improvements": improvements,
            "xp": xp,
            "level": level,
        }

    def update_gamification(self, xp_gain, new_level=None):
        """Updates user XP and optionally level."""
        with self.conn:
            if new_level is not None:
                self.conn.execute(
                    "UPDATE user_gamification SET xp = xp + ?, level = ?",
                    (xp_gain, new_level),
                )
            else:
                self.conn.execute(
                    "UPDATE user_gamification SET xp = xp + ?", (xp_gain,)
                )

    def compact_old_data(self):
        """
        For data older than 24 hours, average it by hour and remove the minute entries.
        """
        with self.conn:
            # 1. Get hourly averages and sum durations for data older than 1 day
            self.conn.execute(
                """
                CREATE TEMP TABLE hourly_averages AS
                SELECT AVG(score) as avg_score, SUM(duration) as total_duration, strftime('%Y-%m-%d %H:00:00', timestamp) as hourly_ts
                FROM posture_scores
                WHERE timestamp < datetime('now', '-1 day')
                GROUP BY hourly_ts
            """
            )

            # 2. Delete the old minute-by-minute data
            self.conn.execute(
                """
                DELETE FROM posture_scores
                WHERE timestamp < datetime('now', '-1 day')
            """
            )

            # 3. Insert the hourly averages back
            self.conn.execute(
                """
                INSERT INTO posture_scores (score, duration, timestamp)
                SELECT avg_score, total_duration, hourly_ts FROM hourly_averages
            """
            )

            # 4. Cleanup temp table
            self.conn.execute("DROP TABLE hourly_averages")

    def get_trend(self, threshold=60.0):
        """
        Compares recent posture (last 10 min) vs the preceding 30 min
        to determine direction of change for trend indicators.
        Returns: 'up', 'down', or 'stable' and the percentage change.
        """
        cursor = self.conn.cursor()
        cursor.execute(
            """
            SELECT AVG(score) FROM (
                SELECT score FROM posture_scores
                ORDER BY timestamp DESC
                LIMIT 10
            )
        """
        )
        recent_avg = cursor.fetchone()[0]

        cursor.execute(
            """
            SELECT AVG(score) FROM (
                SELECT score FROM posture_scores
                ORDER BY timestamp DESC
                LIMIT 40 OFFSET 10
            )
        """
        )
        prior_avg = cursor.fetchone()[0]

        if recent_avg is None or prior_avg is None:
            return {"direction": "stable", "change_pct": 0.0}

        change = recent_avg - prior_avg
        direction = "up" if change > 1 else ("down" if change < -1 else "stable")
        return {"direction": direction, "change_pct": round(change, 1)}

    def save_settings(self, settings: dict):
        """Persists the full settings dict as JSON, replacing any prior save."""
        with self.conn:
            self.conn.execute(
                """
                INSERT INTO app_settings (id, data) VALUES (1, ?)
                ON CONFLICT(id) DO UPDATE SET data = excluded.data
                """,
                (json.dumps(settings),),
            )

    def load_settings(self) -> dict:
        """Returns the last persisted settings dict, or {} if none was saved."""
        cursor = self.conn.cursor()
        cursor.execute("SELECT data FROM app_settings WHERE id = 1")
        row = cursor.fetchone()
        if row is None:
            return {}
        try:
            return json.loads(row[0])
        except (TypeError, ValueError):
            return {}

    def close(self):
        self.conn.close()
