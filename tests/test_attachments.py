# FILE | Integrasi unggah, unduh, dan hapus lampiran privat
import json
import unittest
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from sqlalchemy import text

from app import create_app
from taskflow.tasks.attachments import MAX_ATTACHMENT_BYTES
from taskflow.extensions import db
from taskflow.models import User


class AttachmentTests(unittest.TestCase):
    def test_attachment_workflow(self):
        folder = self.enterContext(TemporaryDirectory(dir=Path(__file__).resolve().parents[1]))
        self.enterContext(patch("tempfile.tempdir", folder))
        storage = Path(folder) / "attachments"
        app = create_app({
            "TESTING": True, "SECRET_KEY": "attachment-tests-only",
            "SQLALCHEMY_DATABASE_URI": "sqlite://", "SQLALCHEMY_ENGINE_OPTIONS": {},
            "ATTACHMENT_DIRECTORY": storage,
        })
        with app.app_context():
            self.addCleanup(db.engine.dispose)
            db.session.execute(text("PRAGMA foreign_keys = ON"))
            db.create_all()
            db.session.add_all([
                User(id=key, full_name=f"Pengguna {key}", email=f"{key}@example.com",
                     role=role, password_hash="fixture")
                for key, role in [(1, "member"), (2, "member"), (3, "admin")]
            ])
            db.session.commit()
        client = app.test_client()

        def login_as(user_id):
            with client.session_transaction() as session:
                session.clear()
                session["user_id"] = user_id
            return {"X-CSRFToken": client.get("/api/auth/me").json["data"]["csrf_token"]}

        pdf = b"%PDF-1.4\nfixture\n%%EOF"
        headers = login_as(1)
        invalid = client.post("/api/tasks", data={
            "task": json.dumps({"title": "Lampiran tidak valid"}),
            "file": (BytesIO(b"wrong format"), "bukti.pdf"),
        }, headers=headers)
        self.assertEqual(invalid.status_code, 422)
        self.assertEqual(client.get("/api/tasks").json["data"]["tasks"], [])
        description_delta = [{"insert": "Bukti pengujian", "attributes": {"bold": True}}, {"insert": "\n"}]
        created = client.post("/api/tasks", data={
            "task": json.dumps({
                "title": "Tugas dengan lampiran",
                "description_delta": description_delta,
                "checklist_changes": [{"text": "Periksa bukti"}],
            }),
            "file": (BytesIO(pdf), "bukti-é.pdf"),
        }, headers=headers)
        self.assertEqual(created.status_code, 201)
        task = created.json["data"]["task"]
        self.assertEqual(task["description"], "Bukti pengujian")
        self.assertEqual(task["description_delta"], description_delta)
        task_id = task["id"]
        endpoint = f"/api/tasks/{task_id}/attachments"
        items = client.get(endpoint).json["data"]["items"]
        self.assertEqual([(item["filename"], item["size_bytes"]) for item in items], [("bukti-é.pdf", len(pdf))])
        self.assertNotIn("storage_key", items[0])
        download = client.get(items[0]["download_url"])
        self.assertEqual(download.data, pdf)
        self.assertIn("attachment;", download.headers["Content-Disposition"])
        download.close()
        too_large = client.post(endpoint, data={
            "file": (BytesIO(pdf + b"0" * MAX_ATTACHMENT_BYTES), "besar.pdf"),
        }, headers=headers)
        too_large.request.input_stream.close()
        self.assertEqual(too_large.status_code, 413)
        self.assertEqual(client.post(endpoint, data={"file": (BytesIO(pdf), "tanpa-csrf.pdf")}).status_code, 403)
        headers = login_as(2)
        self.assertEqual(client.get(endpoint).status_code, 404)
        self.assertEqual(client.get(items[0]["download_url"]).status_code, 404)
        self.assertEqual(client.delete(items[0]["delete_url"], headers=headers).status_code, 404)
        headers = login_as(3)
        added = client.post(endpoint, data={"file": (BytesIO(pdf), "tambahan.pdf")}, headers=headers)
        self.assertEqual(added.status_code, 201)
        self.assertEqual(client.delete(added.json["data"]["item"]["delete_url"], headers=headers).status_code, 204)
        self.assertEqual(len(list(storage.iterdir())), 1)
        self.assertEqual(client.delete(f"/api/tasks/{task_id}", headers=headers).status_code, 204)
        self.assertEqual(list(storage.iterdir()), [])
