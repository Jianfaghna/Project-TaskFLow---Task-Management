# FILE | Integrasi checklist, akses pengguna, dan penghapusan berantai
import unittest

from sqlalchemy import text

from app import create_app
from taskflow.extensions import db
from taskflow.models import Task, User


class ChecklistTests(unittest.TestCase):
    def test_checklist_workflow_and_permissions(self):
        app = create_app({
            "TESTING": True,
            "SECRET_KEY": "checklist-test-key",
            "SQLALCHEMY_DATABASE_URI": "sqlite://",
            "SQLALCHEMY_ENGINE_OPTIONS": {},
        })
        with app.app_context():
            self.addCleanup(db.engine.dispose)
            db.session.execute(text("PRAGMA foreign_keys = ON"))
            db.create_all()
            db.session.add_all([
                User(id=key, full_name=f"Pengguna {key}", email=f"{key}@example.com",
                     password_hash="fixture", role=role)
                for key, role in [(1, "member"), (2, "member"), (3, "admin")]
            ])
            db.session.flush()
            db.session.add_all([
                Task(id=10, title="Tugas satu", owner_id=1, created_by_id=1),
                Task(id=11, title="Tugas dua", owner_id=1, created_by_id=1),
            ])
            db.session.commit()
        client = app.test_client()

        def act_as(user_id):
            with client.session_transaction() as session:
                session.clear()
                session["user_id"] = user_id
            token = client.get("/api/auth/me").json["data"]["csrf_token"]
            return {"X-CSRFToken": token}

        endpoint = "/api/tasks/10/checklist"
        self.assertEqual(client.get(endpoint).status_code, 401)
        headers = act_as(1)
        invalid = client.post("/api/tasks", json={
            "title": "Tugas baru", "checklist_changes": [{"text": "   "}],
        }, headers=headers)
        self.assertEqual(invalid.status_code, 422)
        created = client.post("/api/tasks", json={
            "title": "Tugas baru", "labels": ["qa", "documentation"],
            "checklist_changes": [{"text": "Langkah awal"}],
        }, headers=headers)
        self.assertEqual(created.status_code, 201)
        new_task_id = created.json["data"]["task"]["id"]
        self.assertEqual(set(created.json["data"]["task"]["labels"]), {"qa", "documentation"})
        matches = client.get("/api/tasks?label=qa&status=to_do").json["data"]["tasks"]
        self.assertEqual([task["id"] for task in matches], [new_task_id])
        self.assertEqual(client.get("/api/tasks?label=unknown").status_code, 422)
        new_checklist = f"/api/tasks/{new_task_id}/checklist"
        new_item = client.get(new_checklist).json["data"]["items"][0]
        self.assertEqual(new_item["text"], "Langkah awal")
        self.assertEqual(client.patch(
            f"{new_checklist}/{new_item['id']}", json={"completed": True}, headers=headers
        ).status_code, 200)
        edited = client.patch(f"/api/tasks/{new_task_id}", json={
            "title": "Tugas diperbarui",
            "checklist_changes": [{"id": new_item["id"], "text": "Langkah direvisi"}, {"text": "Langkah kedua"}],
        }, headers=headers)
        self.assertEqual(edited.status_code, 200)
        self.assertEqual(set(edited.json["data"]["task"]["labels"]), {"qa", "documentation"})
        self.assertEqual(client.patch(f"/api/tasks/{new_task_id}", json={"labels": ["qa", "qa"]}, headers=headers).status_code, 422)
        self.assertEqual(client.patch(f"/api/tasks/{new_task_id}", json={"labels": ["learning"]}, headers=headers).json["data"]["task"]["labels"], ["learning"])
        custom = client.patch(f"/api/tasks/{new_task_id}", json={
            "labels": [{"name": "Jadwal Kampus", "color": "purple"}],
        }, headers=headers)
        self.assertEqual(custom.status_code, 200)
        key = custom.json["data"]["task"]["labels"][0]
        self.assertIn("Jadwal Kampus", client.get(f"/tasks?label={key}").get_data(as_text=True))
        detail = client.get(f"/tasks/{new_task_id}").get_data(as_text=True)
        self.assertIn("label-color-purple", detail)
        self.assertIn("Jadwal Kampus", detail)
        self.assertEqual(client.patch(f"/api/tasks/{new_task_id}", json={
            "labels": [{"name": "Jadwal Kampus", "color": "invalid"}],
        }, headers=headers).status_code, 422)
        self.assertEqual(client.patch(f"/api/tasks/{new_task_id}", json={"labels": []}, headers=headers).json["data"]["task"]["labels"], [])
        items = client.get(new_checklist).json["data"]["items"]
        self.assertEqual([(item["text"], item["completed"]) for item in items],
                         [("Langkah direvisi", True), ("Langkah kedua", False)])
        conflict = client.patch("/api/tasks/10", json={
            "title": "Perubahan batal", "checklist_changes": [{"id": new_item["id"], "delete": True}],
        }, headers=headers)
        self.assertEqual(conflict.status_code, 409)
        self.assertEqual(client.get("/api/tasks/10").json["data"]["task"]["title"], "Tugas satu")
        self.assertEqual(client.delete(f"/api/tasks/{new_task_id}", headers=headers).status_code, 204)
        self.assertEqual(client.get(endpoint).json["data"]["items"], [])
        self.assertEqual(client.post(endpoint, json={"text": "Tanpa token"}).status_code, 403)
        self.assertEqual(client.post(endpoint, json={"text": "   "}, headers=headers).status_code, 422)
        response = client.post(endpoint, json={"text": "  Siapkan materi  "}, headers=headers)
        self.assertEqual(response.status_code, 201)
        item = response.json["data"]["item"]
        self.assertEqual((item["text"], item["completed"]), ("Siapkan materi", False))
        item_url = f"{endpoint}/{item['id']}"
        self.assertEqual(client.patch(item_url, json={"completed": "true"}, headers=headers).status_code, 422)
        self.assertEqual(client.delete(f"/api/tasks/11/checklist/{item['id']}", headers=headers).status_code, 404)
        self.assertTrue(client.patch(item_url, json={"completed": True}, headers=headers).json["data"]["item"]["completed"])
        self.assertEqual(client.get("/api/tasks/10").json["data"]["task"]["status"], "to_do")
        self.assertFalse(client.patch(item_url, json={"completed": False}, headers=headers).json["data"]["item"]["completed"])

        headers = act_as(2)
        self.assertEqual(client.get(endpoint).status_code, 404)
        self.assertEqual(client.patch(item_url, json={"completed": True}, headers=headers).status_code, 404)
        self.assertEqual(client.delete(item_url, headers=headers).status_code, 404)
        headers = act_as(3)
        self.assertEqual(len(client.get(endpoint).json["data"]["items"]), 1)
        self.assertEqual(client.delete(item_url, headers=headers).status_code, 204)
        self.assertEqual(client.post(endpoint, json={"text": "Ikut terhapus"}, headers=headers).status_code, 201)
        self.assertEqual(client.delete("/api/tasks/10", headers=headers).status_code, 204)
        with app.app_context():
            count = db.session.scalar(text("SELECT COUNT(*) FROM task_checklist_items"))
            self.assertEqual(count, 0)
