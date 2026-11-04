# FILE | Query tugas dan pembatasan berdasarkan kepemilikan

from datetime import datetime

from flask import abort, g
from sqlalchemy import and_, case, func, select
from sqlalchemy.orm import joinedload, selectinload

from taskflow.extensions import db
from taskflow.models import JAKARTA, Task, TaskAttachment, TaskChecklistItem, TaskLabelAssignment, User


# BAGIAN | Aturan akses data Member dan Admin
def scope_tasks(statement):
    """Apply the same ownership rule to lists, details, and aggregate counts."""
    if g.user.role != "admin":
        statement = statement.where(Task.owner_id == g.user.id)
    return statement


def visible_tasks_query():
    return scope_tasks(select(Task).options(
        joinedload(Task.owner), joinedload(Task.created_by), selectinload(Task.label_assignments)
    ))


# BAGIAN | Pencarian judul dan filter daftar tugas
def overdue_condition(today):
    return and_(Task.due_date < today, Task.status != "done")


def filtered_tasks_query(filters):
    statement = visible_tasks_query()
    if filters.get("search"):
        # Treat %, _, and / as literal search text, not LIKE wildcards.
        statement = statement.where(func.lower(Task.title).contains(filters["search"].lower(), autoescape=True))
    if filters.get("status"):
        statement = statement.where(Task.status == filters["status"])
    if filters.get("priority"):
        statement = statement.where(Task.priority == filters["priority"])
    if filters.get("overdue") == "1":
        statement = statement.where(overdue_condition(datetime.now(JAKARTA).date()))
    if filters.get("label"):
        statement = statement.where(Task.label_assignments.any(TaskLabelAssignment.label_key == filters["label"]))
    return statement.order_by(Task.created_at.desc(), Task.id.desc())


# BAGIAN | Ringkasan checklist dan lampiran untuk kartu Board
def board_card_counts(tasks):
    task_ids = [task.id for task in tasks]
    if not task_ids:
        return {}, {}

    checklist_counts = {
        task_id: (completed, total)
        for task_id, completed, total in db.session.execute(
            select(
                TaskChecklistItem.task_id,
                func.sum(case((TaskChecklistItem.completed, 1), else_=0)),
                func.count(),
            ).where(TaskChecklistItem.task_id.in_(task_ids)).group_by(TaskChecklistItem.task_id)
        )
    }
    attachment_counts = dict(db.session.execute(
        select(TaskAttachment.task_id, func.count())
        .where(TaskAttachment.task_id.in_(task_ids))
        .group_by(TaskAttachment.task_id)
    ).all())
    return checklist_counts, attachment_counts


# BAGIAN | Pemeriksaan izin untuk satu tugas
def get_visible_task(task_id):
    task = db.session.scalar(visible_tasks_query().where(Task.id == task_id))
    if task is None:
        # Same response for a missing task and one belonging to another Member.
        abort(404)
    return task


def check_task_access(task_id, *, lock=False):
    statement = scope_tasks(select(Task.id).where(Task.id == task_id))
    if lock:
        statement = statement.with_for_update()
    if db.session.scalar(statement) is None:
        abort(404)


# BAGIAN | Daftar pengguna untuk penetapan pemilik
def assignable_users():
    return db.session.scalars(select(User).order_by(User.full_name, User.id)).all()
