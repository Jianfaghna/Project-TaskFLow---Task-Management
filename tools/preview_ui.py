# FILE | Server preview UI dengan data contoh

"""Read-only visual preview using sample objects, never a real database session.

Run from the project root: python -m tools.preview_ui
This separate server does not register the application's mutation APIs.
"""

import argparse
from datetime import datetime, timedelta, timezone
from pathlib import Path

from flask import Flask, abort, g, jsonify, redirect, render_template, request

from app import create_app
from taskflow.models import JAKARTA, Task, TaskLabelAssignment, User, utc_now
from taskflow.tasks.validation import TASK_LABELS, display_task_label, validate_task_filters


# BAGIAN | Menyiapkan data contoh dan route preview
def create_preview_app():
    project_root = Path(__file__).resolve().parents[1]
    renderer = create_app({"TESTING": True, "SECRET_KEY": "visual-preview-only-not-a-production-key",
                           "TEMPLATES_AUTO_RELOAD": True})
    preview = Flask("taskflow_visual_preview", static_folder=str(project_root / "static"))
    preview.config["MAX_CONTENT_LENGTH"] = 64 * 1024
    member = User(id=1, full_name="Alex Pratama", email="alex@example.com", role="member")
    other = User(id=2, full_name="Nadia Putri", email="nadia@example.com", role="member")
    admin = User(id=3, full_name="Admin TaskFlow", email="admin@example.com", role="admin")
    today = datetime.now(JAKARTA).date()
    samples = []
    for index, (title, status, priority, offset, owner) in enumerate((
        ("Menyusun test case autentikasi", "in_progress", "high", 2, member),
        ("Review acceptance criteria TaskFlow", "to_do", "medium", -1, member),
        ("Menyiapkan laporan hasil pengujian", "done", "high", -2, member),
        ("Merapikan dokumentasi API", "to_do", "low", 5, member),
        ("Memeriksa alur penetapan pemilik", "in_progress", "medium", 3, other),
    ), start=10):
        samples.append(Task(
            id=index, title=title, status=status, priority=priority,
            description="Catat skenario positif dan negatif, lalu cocokkan hasilnya dengan acceptance criteria.\n\nPastikan langkah pengujian mudah diikuti dan hasil yang diharapkan jelas.",
            owner=owner, owner_id=owner.id, created_by=admin, created_by_id=admin.id,
            due_date=today + timedelta(days=offset),
            created_at=utc_now() - timedelta(days=3), updated_at=utc_now(),
        ))

    samples[0].label_assignments = [TaskLabelAssignment(label_key="qa"), TaskLabelAssignment(label_key="documentation")]
    samples[1].label_assignments = [TaskLabelAssignment(label_key="qa")]

    @preview.get("/")
    def index():
        return redirect("/login")

    # BAGIAN | API statistik dari data contoh
    @preview.get("/api/dashboard/stats")
    def sample_statistics():
        # Isolated sample endpoint: no session impersonation or database access.
        mode = request.args.get("preview", "member")
        visible = [] if mode == "empty" else [task for task in samples if mode == "admin" or task.owner_id == member.id]
        return jsonify(success=True, message="Statistik contoh, tidak tersimpan.", data={
            "total": len(visible),
            **{status: sum(task.status == status for task in visible) for status in ("to_do", "in_progress", "done")},
            "overdue": sum(task.is_overdue for task in visible),
            "scope": "all" if mode == "admin" else "own",
            "as_of": datetime.now(JAKARTA).date().isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "recent_tasks": [
                {"id": task.id, "title": task.title, "status": task.status, "labels": [
                    display_task_label(label.label_key, label.name, label.color)
                    for label in task.label_assignments
                ]}
                for task in sorted(visible, key=lambda task: (task.created_at, task.id), reverse=True)[:3]
            ],
        })

    # BAGIAN | Merender halaman contoh
    @preview.get("/api/tasks/10/checklist")
    def sample_checklist():
        return jsonify(success=True, data={"items": [
            {"id": 1, "text": "Siapkan skenario positif dan negatif", "completed": True},
            {"id": 2, "text": "Cocokkan hasil dengan acceptance criteria", "completed": False},
        ]})

    @preview.get("/api/tasks/10/attachments")
    def sample_attachments():
        return jsonify(success=True, data={"items": []})

    @preview.get("/<path:page>")
    def visual_page(page):
        paths = {
            "login": ("auth/login.html", None, {}),
            "register": ("auth/register.html", None, {}),
            "dashboard": ("dashboard.html", member, {}),
            "preview/admin-dashboard": ("dashboard.html", admin, {"dashboard_endpoint": "/api/dashboard/stats?preview=admin"}),
            "preview/empty-dashboard": ("dashboard.html", member, {"dashboard_endpoint": "/api/dashboard/stats?preview=empty"}),
            "tasks": ("tasks/list.html", member, {}),
            "admin/tasks": ("tasks/list.html", admin, {"admin_view": True}),
            "tasks/new": ("tasks/form.html", member, {"task": None, "users": []}),
            "tasks/10": ("tasks/detail.html", member, {"task": samples[0]}),
            "tasks/10/edit": ("tasks/form.html", member, {"task": samples[0], "users": []}),
            "preview/admin-form": ("tasks/form.html", admin, {"task": samples[0], "users": [member, other, admin]}),
        }
        if page not in paths:
            abort(404)
        template, account, values = paths[page]
        context_path = "/tasks/10/edit" if page == "preview/admin-form" else "/dashboard" if page.endswith("-dashboard") else "/" + page
        if request.query_string:
            context_path += "?" + request.query_string.decode("utf-8", errors="replace")
        with renderer.test_request_context(context_path):
            g.user = account
            values = dict(values)
            if template == "tasks/list.html":
                filters, errors = validate_task_filters(request.args)
                visible = [task for task in samples if account.role == "admin" or task.owner_id == account.id]
                label_choices = {key: TASK_LABELS[key] for task in visible for key in task.label_keys}
                visible = [task for task in visible if filters["search"].lower() in task.title.lower()
                           and (not filters["status"] or task.status == filters["status"])
                           and (not filters["priority"] or task.priority == filters["priority"])
                           and (filters["overdue"] != "1" or task.is_overdue)
                           and (not filters["label"] or filters["label"] in task.label_keys)]
                values.update(tasks=visible if not errors else [], filters=filters, errors=errors,
                              label_choices=label_choices, board_view=request.args.get("view") == "board",
                              checklist_counts={10: (1, 2)}, attachment_counts={11: 1})
            if template == "tasks/detail.html" and request.args.get("view") == "board":
                filters, errors = validate_task_filters(request.args)
                if not errors:
                    values["board_filters"] = {key: value for key, value in filters.items() if value}
            return render_template(template, ui_preview=True, **values)

    @preview.errorhandler(405)
    def read_only_preview(error):
        return jsonify(success=False, error={
            "code": "PREVIEW_READ_ONLY",
            "message": "Ini preview desain dengan data contoh. Perubahan tidak disimpan.",
        }), 405

    @preview.after_request
    def preview_headers(response):
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-TaskFlow-Preview"] = "sample-data-read-only"
        return response

    return preview


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Preview UI TaskFlow dengan data contoh, tanpa MySQL.")
    parser.add_argument("--port", type=int, default=5051)
    args = parser.parse_args()
    create_preview_app().run(host="127.0.0.1", port=args.port, debug=False, use_reloader=False)
