import os
import tempfile
import pytest
from shrimp_ripper.database.db_logic import Database


@pytest.fixture
def db():
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = f.name
    database = Database(db_path=db_path)
    yield database
    database.close()
    os.unlink(db_path)


class TestDatabaseCreation:
    def test_default_path_uses_user_data_directory(self, tmp_path, monkeypatch):
        monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
        database = Database()
        try:
            assert database.db_path == tmp_path / "shrimp_ripper" / "shrimp_ripper.db"
            assert database.db_path.is_file()
        finally:
            database.close()

    def test_tables_created(self, db):
        cursor = db.conn.cursor()
        cursor.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        )
        tables = {row[0] for row in cursor.fetchall()}
        assert "user_positions" in tables
        assert "posture_scores" in tables
        assert "posture_warnings" in tables


class TestSaveScore:
    def test_save_single_score(self, db):
        db.save_score(85.5, duration=1)
        scores = db.get_scores(interval="minute")
        assert len(scores) == 1
        assert scores[0][1] == 85.5

    def test_save_multiple_scores(self, db):
        db.save_score(80.0, duration=1)
        db.save_score(90.0, duration=1)
        db.save_score(70.0, duration=1)
        scores = db.get_scores(interval="minute")
        assert len(scores) == 3


class TestSaveWarning:
    def test_save_warning(self, db):
        db.save_warning()
        cursor = db.conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM posture_warnings")
        assert cursor.fetchone()[0] == 1

    def test_save_multiple_warnings(self, db):
        db.save_warning()
        db.save_warning()
        db.save_warning()
        cursor = db.conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM posture_warnings")
        assert cursor.fetchone()[0] == 3


class TestSavePosition:
    def test_save_position(self, db):
        db.save_position(0.05, 0.3)
        cursor = db.conn.cursor()
        cursor.execute("SELECT * FROM user_positions")
        rows = cursor.fetchall()
        assert len(rows) == 1
        assert rows[0][1] == 0.05
        assert rows[0][2] == 0.3


class TestGetScores:
    def test_get_scores_minute_interval(self, db):
        db.save_score(75.0, duration=1)
        db.save_score(85.0, duration=1)
        scores = db.get_scores(interval="minute")
        assert len(scores) == 2

    def test_get_scores_hour_interval(self, db):
        db.save_score(75.0, duration=1)
        db.save_score(85.0, duration=1)
        scores = db.get_scores(interval="hour")
        assert len(scores) == 1
        avg = scores[0][1]
        assert 79.0 <= avg <= 81.0

    def test_get_scores_day_interval(self, db):
        db.save_score(75.0, duration=1)
        db.save_score(85.0, duration=1)
        scores = db.get_scores(interval="day")
        assert len(scores) == 1

    def test_get_scores_empty(self, db):
        scores = db.get_scores(interval="minute")
        assert scores == []

    def test_get_scores_limit(self, db):
        for i in range(20):
            db.save_score(float(i), duration=1)
        scores = db.get_scores(limit=5, interval="minute")
        assert len(scores) == 5


class TestGetStats:
    def test_empty_stats(self, db):
        stats = db.get_stats()
        assert stats["total_hours"] == 0.0
        assert stats["avg_score"] == 100.0
        assert stats["good_hours"] == 0.0
        assert stats["bad_hours"] == 0.0
        assert stats["improvements"] == 0

    def test_stats_with_data(self, db):
        db.save_score(80.0, duration=60)
        db.save_score(50.0, duration=60)
        stats = db.get_stats(threshold=60.0)
        assert stats["total_hours"] == 2.0
        assert stats["good_hours"] == 1.0
        assert stats["bad_hours"] == 1.0

    def test_stats_frequency_data(self, db):
        db.save_score(25.0, duration=60)
        db.save_score(75.0, duration=60)
        db.save_score(95.0, duration=60)
        stats = db.get_stats()
        assert len(stats["frequency_data"]) > 0

    def test_stats_with_warning_improvement(self, db):
        import time

        db.save_score(50.0, duration=1)
        db.save_warning()
        time.sleep(1)
        db.save_score(80.0, duration=1)
        stats = db.get_stats(threshold=60.0)
        assert stats["improvements"] >= 1


class TestCompactOldData:
    def test_compact_does_not_affect_recent_data(self, db):
        db.save_score(85.0, duration=1)
        db.compact_old_data()
        scores = db.get_scores(interval="minute")
        assert len(scores) == 1
        assert scores[0][1] == 85.0


class TestSettingsPersistence:
    def test_load_settings_empty_by_default(self, db):
        assert db.load_settings() == {}

    def test_save_and_load_settings(self, db):
        db.save_settings({"threshold": 70.0, "auditory_mode": True})
        assert db.load_settings() == {"threshold": 70.0, "auditory_mode": True}

    def test_save_settings_overwrites_previous_save(self, db):
        db.save_settings({"threshold": 70.0})
        db.save_settings({"threshold": 55.0, "auditory_mode": True})
        assert db.load_settings() == {"threshold": 55.0, "auditory_mode": True}

    def test_settings_persist_across_reopen(self, db):
        db_path = db.conn.execute("PRAGMA database_list").fetchone()[2]
        db.save_settings({"camera_index": 2})
        db.close()
        db2 = Database(db_path=db_path)
        assert db2.load_settings() == {"camera_index": 2}
        db2.close()


class TestDatabaseClose:
    def test_close_and_reopen(self, db):
        db_path = db.conn.execute("PRAGMA database_list").fetchone()[2]
        db.save_score(42.0, duration=1)
        db.close()
        db2 = Database(db_path=db_path)
        scores = db2.get_scores(interval="minute")
        assert len(scores) == 1
        assert scores[0][1] == 42.0
        db2.close()
