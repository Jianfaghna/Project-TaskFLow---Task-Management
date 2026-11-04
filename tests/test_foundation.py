# FILE | Tes kontrak schema, business rules, dan konfigurasi

import os
import unittest
from datetime import date, datetime, timezone
from unittest.mock import patch

from sqlalchemy import inspect
from sqlalchemy.dialects import mysql
from sqlalchemy.schema import CreateTable

from app import create_app
from taskflow.config import load_config
from taskflow.extensions import db
from taskflow.models import Task, User, utc_now


# BAGIAN | Struktur model dan relasi
class SchemaContractTests(unittest.TestCase):
    def test_only_approved_tables_and_columns_are_defined(self):
        self.assertEqual(set(db.metadata.tables), {
            "users", "tasks", "task_checklist_items", "task_label_assignments", "task_attachments",
        })
        self.assertEqual(set(User.__table__.columns.keys()), {
            "id", "full_name", "email", "password_hash", "role", "created_at",
        })
        self.assertEqual(set(Task.__table__.columns.keys()), {
            "id", "title", "description", "status", "priority", "due_date",
            "owner_id", "created_by_id", "created_at", "updated_at",
        })
        self.assertTrue(User.__table__.c.email.unique)

    def test_mysql_ddl_preserves_unsigned_ids_and_restrict_foreign_keys(self):
        for table in (User.__table__, Task.__table__):
            ddl = str(CreateTable(table).compile(dialect=mysql.dialect()))
            self.assertIn("INTEGER UNSIGNED NOT NULL AUTO_INCREMENT", ddl)
            self.assertIn("ENGINE=InnoDB", ddl)
        task_ddl = str(CreateTable(Task.__table__).compile(dialect=mysql.dialect()))
        self.assertEqual(task_ddl.count("ON DELETE RESTRICT"), 2)

    def test_owner_and_creator_remain_separate_when_reassigned(self):
        creator = User(full_name="Admin", email="admin@example.test", role="admin")
        owner = User(full_name="Member", email="member@example.test", role="member")
        replacement = User(full_name="Member Dua", email="other@example.test", role="member")
        task = Task(title="Tugas pertama", owner=owner, created_by=creator)
        task.owner = replacement
        self.assertIs(task.created_by, creator)
        self.assertIs(task.owner, replacement)
        self.assertEqual(inspect(Task).relationships["owner"].local_columns, {Task.__table__.c.owner_id})


# BAGIAN | Aturan validasi dan overdue
class BusinessRuleTests(unittest.TestCase):
    def test_email_is_normalized_and_password_is_hashed(self):
        user = User(full_name="Member", email="  Member@Example.test  ")
        user.set_password("Contoh-password-123")
        self.assertEqual(user.email, "member@example.test")
        self.assertNotEqual(user.password_hash, "Contoh-password-123")
        self.assertTrue(user.check_password("Contoh-password-123"))
        self.assertFalse(user.check_password("password-salah"))

    def test_overdue_boundaries_and_done_exclusion(self):
        today = date(2026, 11, 2)
        for deadline, status, expected in (
            (None, "to_do", False),
            (date(2026, 11, 1), "to_do", True),
            (date(2026, 11, 1), "in_progress", True),
            (date(2026, 11, 1), "done", False),
            (today, "to_do", False),
            (date(2026, 11, 3), "to_do", False),
        ):
            with self.subTest(deadline=deadline, status=status):
                task = Task(title="Cek deadline", due_date=deadline, status=status)
                self.assertEqual(task.is_overdue_on(today), expected)

    def test_overdue_uses_jakarta_date_across_utc_midnight_boundary(self):
        instant = datetime(2026, 11, 1, 17, 30, tzinfo=timezone.utc)
        task = Task(title="Batas tanggal", due_date=date(2026, 11, 1), status="to_do")
        with patch("taskflow.models.datetime") as clock:
            clock.now.side_effect = lambda zone: instant.astimezone(zone)
            self.assertTrue(task.is_overdue)

    def test_invalid_enumerated_values_are_rejected(self):
        for model, field, value in (
            (User, "role", "superadmin"),
            (Task, "status", "cancelled"),
            (Task, "priority", "urgent"),
        ):
            with self.subTest(field=field), self.assertRaises(ValueError):
                model(**{field: value})

    def test_title_and_description_length_boundaries(self):
        for length in (3, 120):
            self.assertEqual(len(Task(title="a" * length).title), length)
        for value in ("  ", "ab", "a" * 121):
            with self.subTest(value=value), self.assertRaises(ValueError):
                Task(title=value)
        self.assertEqual(len(Task(description="a" * 1000).description), 1000)
        with self.assertRaises(ValueError):
            Task(description="a" * 1001)

    def test_audit_timestamp_represents_current_utc(self):
        before = datetime.now(timezone.utc).replace(tzinfo=None)
        actual = utc_now()
        after = datetime.now(timezone.utc).replace(tzinfo=None)
        self.assertLessEqual(before, actual)
        self.assertLessEqual(actual, after)


# BAGIAN | Konfigurasi dan bootstrap Flask
class ApplicationConfigTests(unittest.TestCase):
    def test_mysql_password_with_special_characters_is_preserved(self):
        with patch.dict(os.environ, {"DB_PASSWORD": "pw@ss/word#123", "DB_PORT": "3306"}):
            url = load_config()["SQLALCHEMY_DATABASE_URI"]
        self.assertEqual(url.drivername, "mysql+pymysql")
        self.assertEqual(url.password, "pw@ss/word#123")
        self.assertEqual(url.query["charset"], "utf8mb4")

    def test_invalid_database_port_is_reported(self):
        for port in ("abc", "0", "65536"):
            with self.subTest(port=port), patch.dict(os.environ, {"DB_PORT": port}):
                with self.assertRaisesRegex(ValueError, "DB_PORT"):
                    load_config()

    def test_login_can_render_before_database_is_connected(self):
        app = create_app({"TESTING": True, "SECRET_KEY": "test-foundation-secret"})
        with app.test_client() as client:
            response = client.get("/login")
        self.assertEqual(response.status_code, 200)
        self.assertIn("TaskFlow", response.get_data(as_text=True))
        with app.app_context():
            self.assertEqual(db.engine.dialect.name, "mysql")

    def test_cli_reports_unavailable_mysql_without_exposing_password(self):
        app = create_app({"TESTING": True, "SECRET_KEY": "test-foundation-secret"})
        from sqlalchemy.exc import OperationalError
        with patch("taskflow.commands._database_version", side_effect=OperationalError(None, None, Exception("private"))):
            result = app.test_cli_runner().invoke(args=["check-db"])
        self.assertNotEqual(result.exit_code, 0)
        self.assertIn("Koneksi database gagal", result.output)
        self.assertNotIn("private", result.output)

    def test_mariadb_is_supported_and_reported_with_its_actual_name(self):
        app = create_app({"TESTING": True, "SECRET_KEY": "test-foundation-secret"})
        with app.app_context(), patch.object(db.engine, "connect") as connect:
            connect.return_value.__enter__.return_value.execute.return_value.scalar_one.return_value = "10.4.32-MariaDB"
            result = app.test_cli_runner().invoke(args=["check-db"])
        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn("Koneksi MariaDB berhasil", result.output)


if __name__ == "__main__":
    unittest.main()
