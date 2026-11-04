# FILE | Tes keamanan dan isolasi server preview

"""Guard the visual preview: sample data only, with no production API writes."""

import unittest
from unittest.mock import MagicMock, patch

from app import create_app
from taskflow.extensions import db
from tools.preview_ui import create_preview_app


# BAGIAN | Skenario halaman contoh dan pembatasan API
class VisualPreviewTests(unittest.TestCase):
    def test_all_preview_screens_render_without_database_queries(self):
        database = MagicMock()
        for method in ("get", "scalar", "scalars", "execute", "commit", "add", "delete"):
            getattr(database, method).side_effect = AssertionError("Preview must not access the database")
        with patch.object(db, "session", database):
            client = create_preview_app().test_client()
            for path in ("/login", "/register", "/dashboard", "/tasks", "/admin/tasks", "/tasks/new",
                         "/tasks/10", "/tasks/10/edit", "/preview/admin-form", "/tasks?status=done",
                         "/preview/admin-dashboard", "/preview/empty-dashboard", "/api/dashboard/stats"):
                with self.subTest(path=path):
                    response = client.get(path)
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(response.headers["X-TaskFlow-Preview"], "sample-data-read-only")

    def test_preview_does_not_expose_mutating_or_account_apis(self):
        client = create_preview_app().test_client()
        for method, path in (("POST", "/api/auth/login"), ("POST", "/api/auth/register"),
                             ("POST", "/api/tasks"), ("PATCH", "/api/tasks/10"),
                             ("DELETE", "/api/tasks/10")):
            with self.subTest(method=method, path=path):
                response = client.open(path, method=method)
                self.assertEqual(response.status_code, 405)
                self.assertEqual(response.get_json()["error"]["code"], "PREVIEW_READ_ONLY")
        self.assertEqual(client.get("/api/tasks").status_code, 404)

    def test_preview_routes_are_not_added_to_the_real_application(self):
        app = create_app({"TESTING": True, "SECRET_KEY": "preview-isolation-test-key"})
        response = app.test_client().get("/preview/admin-form")
        self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()
