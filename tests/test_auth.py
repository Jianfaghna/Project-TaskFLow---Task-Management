# FILE | Tes otomatis registrasi, login, logout, dan sesi

"""HTTP/security tests with a mocked DB session; not MySQL integration tests."""

import re
import unittest
from unittest.mock import MagicMock, patch

from flask import jsonify
from pymysql.err import IntegrityError as MySQLIntegrityError
from sqlalchemy.exc import IntegrityError, OperationalError

from app import create_app
from taskflow.extensions import db
from taskflow.models import User, utc_now
from taskflow.auth.permissions import admin_required


# BAGIAN | Skenario autentikasi dengan database tiruan
class AuthenticationTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app({"TESTING": True, "SECRET_KEY": "auth-tests-only-secret"})
        self.app.add_url_rule("/api/test-admin", "test_admin", admin_required(lambda: jsonify(ok=True)))
        self.database = MagicMock()
        self.database.scalar.return_value = None
        self.users = {}
        self.database.get.side_effect = lambda model, user_id: self.users.get(user_id)
        self.database.commit.side_effect = self.save_added_user
        self.db_patch = patch.object(db, "session", self.database)
        self.db_patch.start()
        self.addCleanup(self.db_patch.stop)
        self.client = self.app.test_client()
        self.payload = {
            "full_name": "Member Satu", "email": "member@example.com",
            "password": "password-123", "confirm_password": "password-123",
        }

    def save_added_user(self):
        user = self.database.add.call_args.args[0]
        user.id = len(self.users) + 1
        user.created_at = utc_now()
        self.users[user.id] = user

    def csrf_token(self, client=None):
        client = client or self.client
        response = client.get("/login", follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        return re.search(r'name="csrf-token" content="([^"]+)"', response.get_data(as_text=True)).group(1)

    def post(self, endpoint, payload, token=None):
        return self.client.post(endpoint, json=payload, headers={"X-CSRFToken": token or self.csrf_token()})

    def existing_user(self, role="member", name="Member Satu"):
        user = User(id=7, full_name=name, email="member@example.com", role=role, created_at=utc_now())
        user.set_password("password-123")
        self.users[user.id] = user
        self.database.scalar.return_value = user
        return user

    def login(self, role="member"):
        user = self.existing_user(role)
        response = self.post("/api/auth/login", {"email": user.email, "password": "password-123"})
        self.assertEqual(response.status_code, 200)
        return response

    def test_register_creates_member_without_logging_in_or_exposing_hash(self):
        response = self.post("/api/auth/register", self.payload)
        self.assertEqual(response.status_code, 201)
        body = response.get_json()
        self.assertTrue(body["success"])
        self.assertEqual(body["data"]["user"]["role"], "member")
        self.assertNotIn("password", response.get_data(as_text=True))
        self.assertNotIn("password_hash", body["data"]["user"])
        user = self.database.add.call_args.args[0]
        self.assertTrue(user.check_password(self.payload["password"]))
        with self.client.session_transaction() as session:
            self.assertNotIn("user_id", session)

    def test_register_validation_covers_required_fields_email_and_confirmation(self):
        cases = (
            ({}, {"full_name", "email", "password", "confirm_password"}),
            ({**self.payload, "full_name": "  "}, {"full_name"}),
            ({**self.payload, "email": "bukan-email"}, {"email"}),
            ({**self.payload, "password": "1234567", "confirm_password": "1234567"}, {"password"}),
            ({**self.payload, "confirm_password": "berbeda"}, {"confirm_password"}),
            ({**self.payload, "password": None}, {"password"}),
            ({**self.payload, "email": ["member@example.com"]}, {"email"}),
            ({**self.payload, "full_name": "a" * 101}, {"full_name"}),
        )
        for payload, expected in cases:
            with self.subTest(expected=expected):
                response = self.post("/api/auth/register", payload)
                self.assertEqual(response.status_code, 422)
                self.assertTrue(expected <= set(response.get_json()["error"]["fields"]))
        self.database.add.assert_not_called()
        self.database.commit.assert_not_called()

    def test_password_minimum_eight_characters_and_spaces_are_preserved(self):
        payload = {**self.payload, "password": " 123456 ", "confirm_password": " 123456 "}
        response = self.post("/api/auth/register", payload)
        self.assertEqual(response.status_code, 201)
        user = self.database.add.call_args.args[0]
        self.assertTrue(user.check_password(" 123456 "))
        self.assertFalse(user.check_password("123456"))

    def test_public_registration_rejects_role_and_server_managed_fields(self):
        for field, value in (("role", "admin"), ("id", 1), ("password_hash", "tampered")):
            with self.subTest(field=field):
                response = self.post("/api/auth/register", {**self.payload, field: value})
                self.assertEqual(response.status_code, 422)
                self.assertIn(field, response.get_json()["error"]["fields"])
        self.database.add.assert_not_called()

    def test_duplicate_email_is_case_insensitive(self):
        self.existing_user()
        response = self.post("/api/auth/register", {**self.payload, "email": "  MEMBER@EXAMPLE.COM  "})
        self.assertEqual(response.status_code, 409)
        statement = self.database.scalar.call_args.args[0]
        self.assertIn("member@example.com", statement.compile().params.values())
        self.database.add.assert_not_called()

    def test_duplicate_email_race_rolls_back_and_returns_conflict(self):
        self.database.commit.side_effect = IntegrityError(
            "INSERT", {}, MySQLIntegrityError(1062, "Duplicate entry"),
        )
        response = self.post("/api/auth/register", self.payload)
        self.assertEqual(response.status_code, 409)
        self.database.rollback.assert_called_once()

    def test_other_integrity_errors_are_not_mislabeled_as_duplicate_email(self):
        self.database.commit.side_effect = IntegrityError("INSERT", {}, MySQLIntegrityError(1048, "private-data"))
        response = self.post("/api/auth/register", self.payload)
        self.assertEqual(response.status_code, 500)
        self.assertNotIn("private-data", response.get_data(as_text=True))

    def test_login_sets_minimal_session_and_rotates_csrf_token(self):
        self.existing_user()
        old_token = self.csrf_token()
        with self.client.session_transaction() as session:
            old_raw_token = session["csrf_token"]
            session["anonymous_value"] = "discard-me"
        response = self.post("/api/auth/login", {"email": " MEMBER@EXAMPLE.COM ", "password": "password-123"}, old_token)
        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        self.assertEqual(body["data"]["redirect_url"], "/dashboard")
        self.assertNotEqual(body["data"]["csrf_token"], old_token)
        with self.client.session_transaction() as session:
            self.assertEqual(session["user_id"], 7)
            self.assertNotEqual(session["csrf_token"], old_raw_token)
            self.assertEqual(set(session), {"user_id", "csrf_token"})
        me = self.client.get("/api/auth/me")
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.get_json()["data"]["user"]["email"], "member@example.com")

    def test_login_reports_each_missing_field_before_looking_up_account(self):
        for payload, missing in (
            ({"email": "", "password": ""}, {"email", "password"}),
            ({"email": "", "password": "password-123"}, {"email"}),
            ({"email": "member@example.com", "password": ""}, {"password"}),
        ):
            with self.subTest(missing=missing):
                response = self.post("/api/auth/login", payload)
                self.assertEqual(response.status_code, 422)
                self.assertEqual(set(response.json["error"]["fields"]), missing)
        self.database.scalar.assert_not_called()

    def test_login_wrong_password_and_unknown_email_have_identical_errors(self):
        self.existing_user()
        wrong_password = self.post("/api/auth/login", {"email": "member@example.com", "password": "salah"})
        self.database.scalar.return_value = None
        unknown_email = self.post("/api/auth/login", {"email": "unknown@example.com", "password": "salah"})
        self.assertEqual(wrong_password.status_code, 401)
        self.assertEqual(unknown_email.status_code, 401)
        self.assertEqual(wrong_password.get_json(), unknown_email.get_json())
        with self.client.session_transaction() as session:
            self.assertNotIn("user_id", session)

    def test_logout_revokes_browser_session_and_protected_access(self):
        login = self.login()
        response = self.post("/api/auth/logout", {}, login.get_json()["data"]["csrf_token"])
        self.assertEqual(response.status_code, 200)
        with self.client.session_transaction() as session:
            self.assertNotIn("user_id", session)
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)
        page = self.client.get("/dashboard")
        self.assertEqual(page.status_code, 302)
        self.assertEqual(page.location, "/login")

    def test_csrf_missing_invalid_cross_session_and_old_login_token_are_rejected(self):
        token = self.csrf_token()
        self.assertEqual(self.client.post("/api/auth/register", json=self.payload).status_code, 403)
        self.assertEqual(self.post("/api/auth/register", self.payload, "invalid-token").status_code, 403)
        other_token = self.csrf_token(self.app.test_client())
        self.assertEqual(self.post("/api/auth/register", self.payload, other_token).status_code, 403)
        self.existing_user()
        self.assertEqual(self.post("/api/auth/login", {"email": "member@example.com", "password": "password-123"}, token).status_code, 200)
        self.assertEqual(self.post("/api/auth/logout", {}, token).status_code, 403)
        self.assertEqual(self.client.get("/api/auth/me").status_code, 200)

    def test_expired_csrf_is_rejected(self):
        token = self.csrf_token()
        self.app.config["WTF_CSRF_TIME_LIMIT"] = -1
        response = self.post("/api/auth/register", self.payload, token)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.get_json()["error"]["code"], "CSRF_FAILED")

    def test_unauthenticated_and_missing_account_sessions_are_rejected(self):
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)
        with self.client.session_transaction() as session:
            session["user_id"] = 999
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)
        with self.client.session_transaction() as session:
            self.assertNotIn("user_id", session)

    def test_invalid_user_id_in_session_is_cleared(self):
        for user_id in (True, "7", -1):
            with self.subTest(user_id=user_id):
                with self.client.session_transaction() as session:
                    session["user_id"] = user_id
                self.assertEqual(self.client.get("/api/auth/me").status_code, 401)
        self.database.get.assert_not_called()

    def test_admin_permission_is_checked_against_current_account(self):
        self.assertEqual(self.client.get("/api/test-admin").status_code, 401)
        self.login()
        self.assertEqual(self.client.get("/api/test-admin").status_code, 403)
        self.users[7].role = "admin"
        self.assertEqual(self.client.get("/api/test-admin").status_code, 200)
        self.users[7].role = "member"
        self.assertEqual(self.client.get("/api/test-admin").status_code, 403)

    def test_malformed_and_non_object_json_return_bad_request(self):
        token = self.csrf_token()
        headers = {"X-CSRFToken": token}
        for endpoint in ("register", "login"):
            for body in ("{broken", "[]", "null", "123"):
                with self.subTest(endpoint=endpoint, body=body):
                    response = self.client.post(f"/api/auth/{endpoint}", data=body, content_type="application/json", headers=headers)
                    self.assertEqual(response.status_code, 400)
                    self.assertFalse(response.get_json()["success"])
        response = self.client.post("/api/auth/login", data="email=a", headers=headers)
        self.assertEqual(response.status_code, 400)

    def test_api_errors_are_json_and_preserve_allow_header(self):
        missing = self.client.get("/api/does-not-exist")
        self.assertEqual(missing.status_code, 404)
        self.assertFalse(missing.get_json()["success"])
        wrong_method = self.client.get("/api/auth/logout")
        self.assertEqual(wrong_method.status_code, 405)
        self.assertIn("POST", wrong_method.headers["Allow"])
        self.assertFalse(wrong_method.get_json()["success"])

    def test_database_failure_does_not_expose_details(self):
        self.database.scalar.side_effect = OperationalError("private-sql", {}, Exception("database-password"))
        response = self.post("/api/auth/login", {"email": "member@example.com", "password": "password-123"})
        self.assertEqual(response.status_code, 500)
        self.assertNotIn("database-password", response.get_data(as_text=True))
        self.database.rollback.assert_called()

    def test_login_response_cookie_flags_and_no_store(self):
        response = self.login()
        cookie = response.headers["Set-Cookie"]
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=Lax", cookie)
        self.assertEqual(response.headers["Cache-Control"], "no-store")

    def test_secure_cookie_flag_can_be_enabled_for_https(self):
        self.app.config["SESSION_COOKIE_SECURE"] = True
        self.assertIn("Secure", self.client.get("/login").headers["Set-Cookie"])

    def test_authenticated_page_escapes_user_supplied_name(self):
        self.login()
        self.users[7].full_name = "<script>alert(1)</script>"
        page = self.client.get("/dashboard")
        self.assertEqual(page.status_code, 200)
        self.assertNotIn("<script>alert(1)</script>", page.get_data(as_text=True))
        self.assertIn("&lt;script&gt;", page.get_data(as_text=True))
        self.assertEqual(self.client.get("/login").location, "/dashboard")
        self.assertEqual(self.client.get("/register").location, "/dashboard")

    def test_public_pages_forms_assets_and_links_are_available(self):
        for path in ("/login", "/register"):
            page = self.client.get(path)
            self.assertEqual(page.status_code, 200)
            self.assertIn('name="csrf_token"', page.get_data(as_text=True))
            self.assertIn('data-auth-form', page.get_data(as_text=True))
        for path in ("/static/css/app.css", "/static/js/shared/auth.js", "/static/vendor/bootstrap/bootstrap.min.css"):
            with self.client.get(path) as response:
                self.assertEqual(response.status_code, 200)

    def test_create_admin_visible_input_fallback(self):
        with patch("taskflow.commands._database_version", return_value="10.4.32-MariaDB"):
            result = self.app.test_cli_runner().invoke(
                args=["create-admin", "--show-password", "--email", "admin@example.com", "--name", "Admin"],
                input="password-123\npassword-123\n",
            )
        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn("Mode input terlihat", result.output)
        self.assertIn("Ulangi password", result.output)
        self.assertIn("password-123", result.output)
        user = self.database.add.call_args.args[0]
        self.assertEqual(user.role, "admin")
        self.assertTrue(user.check_password("password-123"))

    def test_create_admin_uses_hidden_password_and_does_not_promote_existing_users(self):
        with patch("taskflow.commands._database_version", return_value="8.4.0"):
            result = self.app.test_cli_runner().invoke(
                args=["create-admin", "--email", "admin@example.com", "--name", "Admin"],
                input="password-123\npassword-123\n",
            )
        self.assertEqual(result.exit_code, 0, result.output)
        self.assertNotIn("password-123", result.output)
        self.assertEqual(self.database.add.call_args.args[0].role, "admin")
        user = self.existing_user("member")
        self.database.add.reset_mock()
        with patch("taskflow.commands._database_version", return_value="8.4.0"):
            result = self.app.test_cli_runner().invoke(
                args=["create-admin", "--email", user.email, "--name", "Member"],
                input="password-123\npassword-123\n",
            )
        self.assertNotEqual(result.exit_code, 0)
        self.assertEqual(user.role, "member")
        self.database.add.assert_not_called()


if __name__ == "__main__":
    unittest.main()
