# FILE | API statistik dan tugas terbaru

"""Dashboard counts are calculated from tasks, never stored separately."""

from datetime import datetime, timezone

from flask import Blueprint, g
from sqlalchemy import case, func, select

from taskflow.extensions import db
from taskflow.models import JAKARTA, Task, TaskLabelAssignment
from taskflow.responses import success_response
from taskflow.auth.permissions import login_required
from taskflow.tasks.queries import overdue_condition, scope_tasks
from taskflow.tasks.validation import display_task_label

dashboard_api = Blueprint("dashboard_api", __name__, url_prefix="/api/dashboard")


# BAGIAN | Menghitung statistik sesuai akses pengguna
def statistics_query(today):
    def count_when(condition, label):
        return func.count(case((condition, 1))).label(label)

    # One statement gives a consistent snapshot, including an empty database.
    return scope_tasks(select(
        func.count(Task.id).label("total"),
        count_when(Task.status == "to_do", "to_do"),
        count_when(Task.status == "in_progress", "in_progress"),
        count_when(Task.status == "done", "done"),
        count_when(overdue_condition(today), "overdue"),
    ))


# BAGIAN | Menyajikan statistik dan tiga tugas terbaru
@dashboard_api.get("/stats")
@login_required
def statistics():
    now = datetime.now(timezone.utc)
    today = now.astimezone(JAKARTA).date()
    counts = db.session.execute(statistics_query(today)).mappings().one()
    recent = [dict(task, labels=[]) for task in db.session.execute(scope_tasks(
        select(Task.id, Task.title, Task.status)
        .order_by(Task.created_at.desc(), Task.id.desc())
        .limit(3)
    )).mappings()]
    recent_by_id = {task["id"]: task for task in recent}
    if recent_by_id:
        labels = db.session.execute(select(
            TaskLabelAssignment.task_id, TaskLabelAssignment.label_key,
            TaskLabelAssignment.name, TaskLabelAssignment.color,
        ).where(TaskLabelAssignment.task_id.in_(list(recent_by_id)))
          .order_by(TaskLabelAssignment.label_key))
        for task_id, key, name, color in labels:
            recent_by_id[task_id]["labels"].append(display_task_label(key, name, color))
    return success_response("Statistik tugas.", {
        **{key: int(counts[key]) for key in ("total", "to_do", "in_progress", "done", "overdue")},
        "scope": "all" if g.user.role == "admin" else "own",
        "as_of": today.isoformat(),
        "updated_at": now.isoformat().replace("+00:00", "Z"),
        "recent_tasks": recent,
    })
