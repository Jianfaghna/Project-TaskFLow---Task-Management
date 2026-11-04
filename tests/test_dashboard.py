# FILE | Tes statistik, tugas terbaru, dan batas akses

"""Execute aggregate SQL against transient fixtures; MySQL integration is separate."""

import unittest
from datetime import date, datetime, timezone
from types import SimpleNamespace
from unittest.mock import patch

from flask import g
from sqlalchemy import create_engine
from sqlalchemy.dialects import mysql
from sqlalchemy.exc import OperationalError

from app import create_app
from taskflow.dashboard import statistics_query
from taskflow.extensions import db
from taskflow.models import JAKARTA, Task, User
from taskflow.tasks.queries import filtered_tasks_query


# BAGIAN | Skenario Dashboard dengan database sementara
class DashboardTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app({"TESTING": True, "SECRET_KEY": "dashboard-tests-only"})
        self.member = User(id=1, full_name="Member A", email="a@example.com", role="member")
        self.admin = User(id=3, full_name="Admin", email="admin@example.com", role="admin")
        # SQLite runs the real aggregate expression over a minimal fixture table.
        # It does not replace the application's configured MySQL database/schema.
        self.engine = create_engine("sqlite://")
        self.connection = self.engine.connect()
        self.addCleanup(self.engine.dispose)
        self.addCleanup(self.connection.close)
        self.connection.exec_driver_sql("CREATE TABLE tasks (id INTEGER PRIMARY KEY, owner_id INTEGER, status TEXT, due_date DATE)")
        self.connection.exec_driver_sql("INSERT INTO tasks VALUES (?, ?, ?, ?)", [
            (1, 1, "to_do", "2026-11-01"),
            (2, 1, "in_progress", "2026-11-02"),
            (3, 1, "done", "2026-10-31"),
            (4, 1, "to_do", None),
            (5, 2, "in_progress", "2026-11-01"),
            (6, 3, "done", "2026-11-03"),
        ])
        self.connection.exec_driver_sql("ALTER TABLE tasks ADD COLUMN title TEXT DEFAULT 'Tugas contoh'")
        self.connection.exec_driver_sql("ALTER TABLE tasks ADD COLUMN created_at DATETIME DEFAULT '2026-11-01 00:00:00'")
        self.connection.exec_driver_sql("UPDATE tasks SET created_at = '2026-11-02 00:00:00' WHERE id = 2")
        self.connection.exec_driver_sql("CREATE TABLE task_label_assignments (task_id INTEGER, label_key TEXT, name TEXT, color TEXT)")
        self.connection.exec_driver_sql("INSERT INTO task_label_assignments VALUES (?, ?, ?, ?)", [
            (2, "custom", "Kampus", "purple"), (5, "qa", None, None),
        ])
        self.database = SimpleNamespace(
            get=lambda model, key: {1: self.member, 3: self.admin}.get(key),
            execute=self.connection.execute,
            rollback=lambda: None,
            remove=lambda: None,
        )
        database_patch = patch.object(db, "session", self.database)
        database_patch.start()
        self.addCleanup(database_patch.stop)
        clock_patch = patch("taskflow.dashboard.datetime")
        self.clock = clock_patch.start()
        self.clock.now.return_value = datetime(2026, 11, 1, 17, 5, tzinfo=timezone.utc)
        self.addCleanup(clock_patch.stop)
        self.client = self.app.test_client()
        self.act_as(1)

    def act_as(self, user_id):
        with self.client.session_transaction() as session:
            session.clear()
            if user_id:
                session["user_id"] = user_id

    def counts(self, **kwargs):
        response = self.client.get("/api/dashboard/stats", **kwargs)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["Cache-Control"], "no-store")
        return response.get_json()["data"]

    def test_member_counts_only_owned_tasks_and_jakarta_date(self):
        data = self.counts()
        self.assertEqual({key: data[key] for key in ("total", "to_do", "in_progress", "done", "overdue")},
                         {"total": 4, "to_do": 2, "in_progress": 1, "done": 1, "overdue": 1})
        self.assertEqual(data["scope"], "own")
        self.assertEqual([task["id"] for task in data["recent_tasks"]], [2, 4, 3])
        self.assertEqual(data["recent_tasks"][0]["labels"], [{"name": "Kampus", "color": "purple"}])
        self.assertEqual(data["recent_tasks"][1]["labels"], [])
        self.assertEqual(data["as_of"], "2026-11-02")
        self.assertTrue(data["updated_at"].endswith("Z"))

    def test_overdue_list_matches_dashboard_scope_and_deadline_boundaries(self):
        with self.app.test_request_context(), patch("taskflow.tasks.queries.datetime") as list_clock:
            list_clock.now.return_value = self.clock.now.return_value.astimezone(JAKARTA)
            for user, expected in ((self.member, {1}), (self.admin, {1, 5})):
                g.user = user
                query = filtered_tasks_query({"overdue": "1"}).with_only_columns(Task.id)
                self.assertEqual(set(self.connection.scalars(query)), expected)

    def test_admin_counts_every_owner_including_self(self):
        self.act_as(3)
        data = self.counts()
        self.assertEqual((data["total"], data["to_do"], data["in_progress"], data["done"], data["overdue"]), (6, 2, 2, 2, 2))
        self.assertEqual(data["scope"], "all")
        self.assertEqual([task["id"] for task in data["recent_tasks"]], [2, 6, 5])
        self.assertEqual(data["recent_tasks"][2]["labels"], [{"name": "QA", "color": "green"}])

    def test_empty_scope_returns_real_zero_counts(self):
        self.connection.exec_driver_sql("DELETE FROM tasks WHERE owner_id = 1")
        data = self.counts()
        self.assertTrue(all(data[key] == 0 for key in ("total", "to_do", "in_progress", "done", "overdue")))

    def test_query_parameters_cannot_expand_member_scope(self):
        data = self.client.get("/api/dashboard/stats?owner_id=2&role=admin&scope=all&preview=admin").get_json()["data"]
        self.assertEqual(data["total"], 4)
        self.assertEqual(data["scope"], "own")

    def test_authentication_and_expired_sessions(self):
        for user_id in (None, 999):
            self.act_as(user_id)
            self.assertEqual(self.client.get("/api/dashboard/stats").status_code, 401)
            self.assertEqual(self.client.get("/dashboard").status_code, 302)

    def test_status_changes_reopen_deletion_and_reassignment_recalculate(self):
        self.connection.exec_driver_sql("INSERT INTO tasks (id, owner_id, status, due_date) VALUES (7, 1, 'to_do', '2026-11-01')")
        self.assertEqual((self.counts()["total"], self.counts()["overdue"]), (5, 2))
        self.connection.exec_driver_sql("DELETE FROM tasks WHERE id=7")
        self.connection.exec_driver_sql("UPDATE tasks SET status='done' WHERE id=1")
        self.assertEqual((self.counts()["done"], self.counts()["overdue"]), (2, 0))
        self.connection.exec_driver_sql("UPDATE tasks SET status='in_progress' WHERE id=1")
        self.assertEqual(self.counts()["overdue"], 1)
        self.connection.exec_driver_sql("UPDATE tasks SET owner_id=2 WHERE id=1")
        self.assertEqual((self.counts()["total"], self.counts()["overdue"]), (3, 0))
        self.connection.exec_driver_sql("DELETE FROM tasks WHERE id=3")
        self.assertEqual((self.counts()["total"], self.counts()["done"]), (2, 0))

    def test_jakarta_midnight_changes_today_to_overdue(self):
        self.clock.now.return_value = datetime(2026, 11, 2, 16, 59, tzinfo=timezone.utc)
        self.assertEqual(self.counts()["overdue"], 1)
        self.clock.now.return_value = datetime(2026, 11, 2, 17, 0, tzinfo=timezone.utc)
        self.assertEqual(self.counts()["overdue"], 2)

    def test_mysql_query_uses_single_aggregate_with_bound_owner_and_date(self):
        with self.app.test_request_context():
            g.user = self.member
            statement = statistics_query(date(2026, 11, 2))
            compiled = statement.compile(dialect=mysql.dialect())
            sql = str(compiled)
            self.assertEqual(sql.count("SELECT"), 1)
            self.assertIn("WHERE tasks.owner_id =", sql)
            self.assertNotIn("JOIN", sql)
            self.assertIn(date(2026, 11, 2), compiled.params.values())
            g.user = self.admin
            self.assertNotIn("WHERE", str(statistics_query(date(2026, 11, 2)).compile(dialect=mysql.dialect())))

    def test_database_failure_is_sanitized_and_does_not_return_zero_statistics(self):
        with patch.object(self.database, "execute", side_effect=OperationalError("secret SQL", {}, Exception("password"))):
            response = self.client.get("/api/dashboard/stats")
        self.assertEqual(response.status_code, 500)
        self.assertNotIn("password", response.get_data(as_text=True))
        self.assertNotIn("data", response.get_json())

    def test_dashboard_shell_does_not_query_tasks_before_fetch(self):
        with patch.object(self.database, "execute", side_effect=AssertionError("Page must fetch via API")):
            response = self.client.get("/dashboard")
        self.assertEqual(response.status_code, 200)
        self.assertIn('data-endpoint="/api/dashboard/stats"', response.get_data(as_text=True))
        self.assertIn('data-count="total">—', response.get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
