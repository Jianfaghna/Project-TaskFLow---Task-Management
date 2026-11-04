# FILE | Tes CRUD, filter, validasi, dan hak akses tugas

"""Task HTTP/RBAC contracts with mocked persistence; MySQL integration is pending."""

import unittest
from datetime import date
from unittest.mock import MagicMock, patch

from flask import g
from sqlalchemy.dialects import mysql

from app import create_app
from taskflow.extensions import db
from taskflow.models import Task, User, utc_now
from taskflow.tasks.queries import filtered_tasks_query


# BAGIAN | Skenario manajemen tugas
class TaskManagementTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app({"TESTING": True, "SECRET_KEY": "task-tests-only-secret"})
        self.users = {
            1: User(id=1, full_name="Member A", email="a@example.com", role="member"),
            2: User(id=2, full_name="Member B", email="b@example.com", role="member"),
            3: User(id=3, full_name="Admin", email="admin@example.com", role="admin"),
        }
        self.task = Task(id=10, title="Laporan mingguan", status="to_do", priority="medium",
                         owner_id=1, created_by_id=3, owner=self.users[1], created_by=self.users[3],
                         due_date=date(2000, 1, 1), created_at=utc_now(), updated_at=utc_now())
        self.other_task = Task(id=11, title="Tugas pengguna lain", status="in_progress", priority="high",
                               owner_id=2, created_by_id=2, owner=self.users[2], created_by=self.users[2],
                               created_at=utc_now(), updated_at=utc_now())
        self.tasks = {10: self.task, 11: self.other_task}
        self.database = MagicMock()
        self.database.get.side_effect = lambda model, key: self.users.get(key) if model is User else None
        self.database.scalar.side_effect = self.lookup_visible_task
        self.database.scalars.return_value.all.return_value = [self.task]
        self.database.commit.side_effect = self.persist
        db_patch = patch.object(db, "session", self.database)
        db_patch.start()
        self.addCleanup(db_patch.stop)
        self.client = self.app.test_client()
        self.act_as(1)

    def act_as(self, user_id):
        with self.client.session_transaction() as session:
            session.clear()
            if user_id is not None:
                session["user_id"] = user_id

    def lookup_visible_task(self, statement):
        params = statement.compile().params
        task_id = next(value for key, value in params.items() if key.startswith("id_"))
        task = self.tasks.get(task_id)
        owner_id = next((value for key, value in params.items() if key.startswith("owner_id_")), None)
        return task if task and (owner_id is None or task.owner_id == owner_id) else None

    def persist(self):
        if self.database.add.call_args:
            task = self.database.add.call_args.args[0]
            if task.id is None:
                task.id = 20
                self.tasks[20] = task
        for task in self.tasks.values():
            task.owner = self.users[task.owner_id]
            task.created_by = self.users[task.created_by_id]
            task.created_at = task.created_at or utc_now()
            task.updated_at = utc_now()

    def token(self):
        response = self.client.get("/api/auth/me")
        return response.get_json()["data"]["csrf_token"]

    def mutate(self, path, payload=None, method="POST"):
        return self.client.open(path, method=method, json=payload, headers={"X-CSRFToken": self.token()})

    def test_member_create_defaults_owner_creator_and_trimmed_title(self):
        response = self.mutate("/api/tasks", {"title": "  Tugas pertama  "})
        self.assertEqual(response.status_code, 201)
        task = response.get_json()["data"]["task"]
        self.assertEqual(task["title"], "Tugas pertama")
        self.assertEqual((task["status"], task["priority"]), ("to_do", "medium"))
        self.assertEqual((task["owner_id"], task["created_by_id"]), (1, 1))
        self.assertIsNone(task["description"])
        self.assertIsNone(task["due_date"])
        self.assertNotIn("password_hash", response.get_data(as_text=True))

    def test_admin_can_assign_to_member_or_default_to_self(self):
        self.act_as(3)
        response = self.mutate("/api/tasks", {"title": "Tugas dari Admin", "owner_id": 2})
        self.assertEqual(response.status_code, 201)
        task = response.get_json()["data"]["task"]
        self.assertEqual((task["owner_id"], task["created_by_id"]), (2, 3))
        response = self.mutate("/api/tasks", {"title": "Tugas pribadi Admin"})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.get_json()["data"]["task"]["owner_id"], 3)

    def test_member_cannot_supply_owner_even_if_owner_is_self(self):
        for owner_id in (1, 2, None):
            with self.subTest(owner_id=owner_id):
                self.assertEqual(self.mutate("/api/tasks", {"title": "Tugas baru", "owner_id": owner_id}).status_code, 403)
                self.assertEqual(self.mutate("/api/tasks/10", {"owner_id": owner_id}, "PATCH").status_code, 403)
        self.database.add.assert_not_called()
        self.database.commit.assert_not_called()

    def test_invalid_create_values_are_rejected_without_persistence(self):
        cases = (
            {}, {"title": None}, {"title": "  "}, {"title": "ab"}, {"title": "a" * 121},
            {"title": "Tugas valid", "description": "x" * 1001},
            {"title": "Tugas valid", "description": []},
            {"title": "Tugas valid", "status": "cancelled"},
            {"title": "Tugas valid", "status": None},
            {"title": "Tugas valid", "priority": "urgent"},
            {"title": "Tugas valid", "priority": {}},
        )
        for payload in cases:
            with self.subTest(payload=payload):
                self.assertEqual(self.mutate("/api/tasks", payload).status_code, 422)
        self.database.commit.assert_not_called()

    def test_title_and_description_boundary_values_are_accepted(self):
        for length in (3, 120):
            with self.subTest(length=length):
                response = self.mutate("/api/tasks", {"title": "a" * length, "description": "x" * 1000})
                self.assertEqual(response.status_code, 201)

    def test_server_managed_fields_are_rejected(self):
        for field, value in (("id", 5), ("created_by_id", 2), ("created_at", "2000-01-01"),
                             ("updated_at", "2000-01-01"), ("is_overdue", False)):
            with self.subTest(field=field):
                self.assertEqual(self.mutate("/api/tasks", {"title": "Tugas valid", field: value}).status_code, 422)
                self.assertEqual(self.mutate("/api/tasks/10", {field: value}, "PATCH").status_code, 422)
        self.database.commit.assert_not_called()

    def test_admin_owner_requires_existing_positive_integer_id(self):
        self.act_as(3)
        for owner_id in (None, True, "2", -1, 0, 4294967296, 999):
            with self.subTest(owner_id=owner_id):
                response = self.mutate("/api/tasks", {"title": "Tugas valid", "owner_id": owner_id})
                self.assertEqual(response.status_code, 422)
                self.assertIn("owner_id", response.get_json()["error"]["fields"])
        self.database.add.assert_not_called()

    def test_member_can_read_edit_and_delete_admin_created_task_assigned_to_them(self):
        self.assertEqual(self.client.get("/api/tasks/10").status_code, 200)
        response = self.mutate("/api/tasks/10", {"title": "Laporan diperbarui"}, "PATCH")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.task.created_by_id, 3)
        response = self.mutate("/api/tasks/10", method="DELETE")
        self.assertEqual(response.status_code, 204)
        self.assertEqual(response.data, b"")
        self.database.delete.assert_called_once_with(self.task)

    def test_missing_and_other_member_tasks_return_same_404_for_all_actions(self):
        for task_id in (11, 999):
            for method in ("GET", "PATCH", "DELETE"):
                with self.subTest(task_id=task_id, method=method):
                    if method == "GET":
                        response = self.client.get(f"/api/tasks/{task_id}")
                    else:
                        response = self.mutate(f"/api/tasks/{task_id}", {"title": "Manipulasi"}, method)
                    self.assertEqual(response.status_code, 404)
                    self.assertNotIn("Tugas pengguna lain", response.get_data(as_text=True))
        self.database.commit.assert_not_called()
        self.database.delete.assert_not_called()

    def test_admin_can_access_and_delete_other_users_tasks(self):
        self.act_as(3)
        self.assertEqual(self.client.get("/api/tasks/11").status_code, 200)
        self.assertEqual(self.mutate("/api/tasks/11", {"priority": "low"}, "PATCH").status_code, 200)
        self.assertEqual(self.mutate("/api/tasks/11", method="DELETE").status_code, 204)

    def test_reassignment_preserves_creator_and_removes_old_owner_access(self):
        self.act_as(3)
        created_at = self.task.created_at
        response = self.mutate("/api/tasks/10", {"owner_id": 2}, "PATCH")
        self.assertEqual(response.status_code, 200)
        result = response.get_json()["data"]["task"]
        self.assertEqual(result["owner"]["id"], 2)
        self.assertEqual(result["created_by_id"], 3)
        self.assertEqual(self.task.created_at, created_at)
        self.act_as(1)
        self.assertEqual(self.client.get("/api/tasks/10").status_code, 404)
        self.act_as(2)
        self.assertEqual(self.client.get("/api/tasks/10").status_code, 200)

    def test_invalid_patch_is_atomic_before_assignment(self):
        original = self.task.title
        self.act_as(3)
        for payload in ({"title": "Judul baru", "priority": "urgent"},
                        {"title": "Judul baru", "owner_id": 999}, {}):
            with self.subTest(payload=payload):
                self.assertEqual(self.mutate("/api/tasks/10", payload, "PATCH").status_code, 422)
                self.assertEqual(self.task.title, original)
                self.assertEqual(self.task.owner_id, 1)
        self.database.commit.assert_not_called()

    def test_patch_preserves_omitted_fields_and_can_clear_optional_fields(self):
        self.task.description = "Deskripsi awal"
        response = self.mutate("/api/tasks/10", {"priority": "high"}, "PATCH")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.task.description, "Deskripsi awal")
        self.assertEqual(self.task.status, "to_do")
        response = self.mutate("/api/tasks/10", {"description": None, "due_date": None}, "PATCH")
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(self.task.description)
        self.assertIsNone(self.task.due_date)

    def test_strict_deadline_format_and_calendar_validation(self):
        for deadline in ("2026-02-30", "2026-2-03", "20261102", "", False, [], "0000-01-01", "0001-01-01", "0999-12-31"):
            with self.subTest(deadline=deadline):
                response = self.mutate("/api/tasks", {"title": "Tanggal invalid", "due_date": deadline})
                self.assertEqual(response.status_code, 422)
        for deadline in ("1000-01-01", "2000-01-01", "2028-02-29", "9999-12-31", None):
            with self.subTest(deadline=deadline):
                response = self.mutate("/api/tasks", {"title": "Tanggal valid", "due_date": deadline})
                self.assertEqual(response.status_code, 201)

    def test_done_removes_overdue_and_reopening_restores_it(self):
        for status, expected in (("done", False), ("in_progress", True), ("to_do", True)):
            response = self.mutate("/api/tasks/10", {"status": status}, "PATCH")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.get_json()["data"]["task"]["is_overdue"], expected)

    def test_rich_description_round_trips_and_renders_only_supported_markup(self):
        delta = [
            {"insert": "Langkah reproduksi"},
            {"insert": "\n", "attributes": {"header": 3}},
            {"insert": "Buka <img src=x onerror=alert(1)>", "attributes": {"bold": True, "italic": True}},
            {"insert": "\n", "attributes": {"list": "ordered"}},
            {"insert": "Referensi", "attributes": {"link": "https://example.com/?a=1&b=2"}},
            {"insert": "\n", "attributes": {"list": "bullet"}},
        ]
        response = self.mutate("/api/tasks", {"title": "Catatan QA", "description_delta": delta})
        self.assertEqual(response.status_code, 201)
        saved = response.json["data"]["task"]
        self.assertEqual(saved["description_delta"], delta)
        self.assertEqual(saved["description"], "Langkah reproduksi\nBuka <img src=x onerror=alert(1)>\nReferensi")
        detail = self.client.get("/tasks/20").get_data(as_text=True)
        self.assertIn("<h3>Langkah reproduksi</h3>", detail)
        self.assertIn("<ol><li><em><strong>Buka &lt;img", detail)
        self.assertIn('<ul><li><a href="https://example.com/?a=1&amp;b=2"', detail)
        self.assertNotIn("<img src=x", detail)
        edit = self.client.get("/tasks/20/edit").get_data(as_text=True)
        self.assertIn('name="description_delta"', edit)
        self.assertNotIn("taskflow-rich-v1:", edit)

        changed = self.mutate("/api/tasks/20", {"status": "done"}, "PATCH")
        self.assertEqual(changed.json["data"]["task"]["description_delta"], delta)
        replaced = self.mutate("/api/tasks/20", {"description": "Catatan biasa"}, "PATCH")
        self.assertEqual(replaced.json["data"]["task"]["description"], "Catatan biasa")
        self.assertNotIn("description_delta", replaced.json["data"]["task"])

    def test_rich_description_rejects_invalid_formats_and_respects_text_limit(self):
        for delta in (
            [{"insert": {"image": "https://example.com/attachment.png"}}, {"insert": "\n"}],
            [{"insert": "klik", "attributes": {"link": "javascript:alert(1)"}}, {"insert": "\n"}],
            [{"insert": "klik", "attributes": {"link": "https://trusted.example@evil.example"}}, {"insert": "\n"}],
            [{"insert": "Judul"}, {"insert": "\n", "attributes": {"header": 1}}],
            [{"insert": "x" * 1001, "attributes": {"bold": True}}, {"insert": "\n"}],
        ):
            with self.subTest(delta=str(delta)[:90]):
                result = self.mutate("/api/tasks/10", {"status": "done", "description_delta": delta}, "PATCH")
                self.assertEqual(result.status_code, 422)
                self.assertIn("description", result.json["error"]["fields"])
                self.assertEqual(self.task.status, "to_do")

        text = "🙂" * 1000
        result = self.mutate("/api/tasks/10", {"description_delta": [
            {"insert": text, "attributes": {"bold": True}}, {"insert": "\n"},
        ]}, "PATCH")
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json["data"]["task"]["description"], text)

    def test_legacy_description_with_format_marker_stays_plain(self):
        original = 'taskflow-rich-v1:[{"insert":"Contoh","attributes":{"bold":true}},{"insert":"\\n"}]'
        result = self.mutate("/api/tasks/10", {"description": original}, "PATCH")
        self.assertEqual(result.json["data"]["task"]["description"], original)
        self.assertNotIn("description_delta", result.json["data"]["task"])
        self.assertNotIn("<strong>Contoh</strong>", self.client.get("/tasks/10").get_data(as_text=True))

    def test_deeply_nested_json_is_rejected_and_leaves_task_intact(self):
        payload = '{"description_delta":' + "[" * 1500 + "0" + "]" * 1500 + ',"status":"done"}'
        response = self.client.patch("/api/tasks/10", data=payload, content_type="application/json",
                                     headers={"X-CSRFToken": self.token()})
        self.assertIn(response.status_code, (400, 422))
        self.assertEqual(self.task.status, "to_do")

    def test_scoped_queries_filter_owner_and_combine_search_status_priority(self):
        with self.app.test_request_context("/"):
            g.user = self.users[1]
            statement = filtered_tasks_query({"search": "100%_/", "status": "in_progress", "priority": "high"})
            compiled = statement.compile(dialect=mysql.dialect())
            where = str(compiled).split("WHERE ")[1]
            self.assertIn("tasks.owner_id =", where)
            self.assertIn("lower(tasks.title)", where)
            self.assertIn("tasks.status =", where)
            self.assertIn("tasks.priority =", where)
            self.assertGreaterEqual(where.count(" AND "), 3)
            self.assertIn("100/%/_//", compiled.params.values())
            self.assertIn("ORDER BY tasks.created_at DESC, tasks.id DESC", where)
            g.user = self.users[3]
            statement = filtered_tasks_query({})
            self.assertNotIn("WHERE", str(statement.compile(dialect=mysql.dialect())))

    def test_search_sql_injection_text_is_bound_as_data(self):
        attack = "' OR 1=1 --"
        with self.app.test_request_context("/"):
            g.user = self.users[1]
            compiled = filtered_tasks_query({"search": attack}).compile(dialect=mysql.dialect())
            self.assertNotIn(attack, str(compiled))
            self.assertIn(attack.lower(), compiled.params.values())

    def test_list_and_filter_errors_empty_state_and_owner_scope(self):
        response = self.client.get("/api/tasks")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([task["id"] for task in response.get_json()["data"]["tasks"]], [10])
        statement = self.database.scalars.call_args.args[0]
        self.assertIn("tasks.owner_id =", str(statement))
        self.database.scalars.reset_mock()
        self.assertEqual(self.client.get("/api/tasks?status=cancelled").status_code, 422)
        self.assertEqual(self.client.get("/tasks?priority=urgent").status_code, 422)
        self.database.scalars.assert_not_called()
        self.database.scalars.return_value.all.return_value = []
        self.assertIn("Belum ada tugas", self.client.get("/tasks").get_data(as_text=True))
        self.assertIn("Tidak ada tugas yang cocok", self.client.get("/tasks?search=xyz").get_data(as_text=True))

    def test_admin_user_picker_is_protected_and_minimal(self):
        self.assertEqual(self.client.get("/api/users").status_code, 403)
        self.assertEqual(self.client.get("/admin/tasks").status_code, 403)
        self.act_as(3)
        self.database.scalars.return_value.all.return_value = list(self.users.values())
        response = self.client.get("/api/users")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(set(response.get_json()["data"]["users"][0]), {"id", "full_name", "email"})

    def test_task_pages_enforce_access_and_escape_html(self):
        self.task.title = "<script>alert(1)</script>"
        self.task.description = "<img src=x onerror=alert(1)>"
        for path in ("/tasks", "/tasks/10", "/tasks/10/edit", "/tasks/new"):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)
                self.assertNotIn("<script>alert(1)</script>", response.get_data(as_text=True))
                self.assertNotIn("<img src=x onerror=alert(1)>", response.get_data(as_text=True))
        self.assertEqual(self.client.get("/tasks/11").status_code, 404)
        self.assertEqual(self.client.get("/tasks/11/edit").status_code, 404)
        form = self.client.get("/tasks/10/edit").get_data(as_text=True)
        self.assertNotIn('id="owner_id"', form)
        self.assertIn('data-method="PATCH"', form)

    def test_admin_pages_render_all_tasks_and_owner_selection(self):
        self.act_as(3)
        self.database.scalars.return_value.all.return_value = list(self.tasks.values())
        self.assertEqual(self.client.get("/admin/tasks").status_code, 200)
        self.database.scalars.return_value.all.return_value = list(self.users.values())
        form = self.client.get("/tasks/10/edit")
        self.assertEqual(form.status_code, 200)
        self.assertIn('id="owner_id"', form.get_data(as_text=True))
        self.assertIn('value="1" selected', form.get_data(as_text=True))

    def test_unauthenticated_task_api_requires_login_for_all_methods(self):
        self.act_as(None)
        page = self.client.get("/login").get_data(as_text=True)
        import re
        token = re.search(r'name="csrf-token" content="([^"]+)"', page).group(1)
        for method, path in (("GET", "/api/tasks"), ("GET", "/api/tasks/10"),
                             ("POST", "/api/tasks"), ("PATCH", "/api/tasks/10"),
                             ("DELETE", "/api/tasks/10"), ("GET", "/api/users")):
            with self.subTest(method=method):
                self.assertEqual(self.client.open(path, method=method, headers={"X-CSRFToken": token}).status_code, 401)
        for path in ("/tasks", "/tasks/new", "/tasks/10", "/tasks/10/edit", "/admin/tasks"):
            self.assertEqual(self.client.get(path).location, "/login")

    def test_task_mutations_require_csrf(self):
        for method, path in (("POST", "/api/tasks"), ("PATCH", "/api/tasks/10"), ("DELETE", "/api/tasks/10")):
            response = self.client.open(path, method=method, json={"title": "Manipulasi"})
            self.assertEqual(response.status_code, 403)
        self.database.commit.assert_not_called()

    def test_non_object_or_malformed_payloads_return_400(self):
        token = self.token()
        for method, path in (("POST", "/api/tasks"), ("PATCH", "/api/tasks/10")):
            for body in ("[]", "null", "{broken"):
                self.assertEqual(self.client.open(path, method=method, data=body, content_type="application/json",
                                                 headers={"X-CSRFToken": token}).status_code, 400)


if __name__ == "__main__":
    unittest.main()
