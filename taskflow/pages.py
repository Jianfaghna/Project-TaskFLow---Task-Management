# FILE | Route halaman HTML TaskFlow

from datetime import timezone

from flask import Blueprint, g, redirect, render_template, request, url_for
from sqlalchemy import func, select

from taskflow.extensions import db
from taskflow.models import JAKARTA, Task, TaskLabelAssignment
from taskflow.auth.permissions import admin_required, login_required
from taskflow.tasks.description import read_description, render_rich_description
from taskflow.tasks.queries import assignable_users, board_card_counts, filtered_tasks_query, get_visible_task, scope_tasks
from taskflow.tasks.validation import LABEL_COLORS, LEGACY_LABEL_COLORS, PRIORITY_LABELS, STATUS_LABELS, TASK_LABELS, validate_task_filters

pages = Blueprint("pages", __name__)
pages.app_template_filter("description_content")(read_description)
pages.app_template_filter("rich_description")(render_rich_description)


# BAGIAN | Halaman masuk dan registrasi
@pages.get("/")
def index():
    return redirect(url_for("pages.dashboard" if g.user else "pages.login"))


@pages.get("/login")
def login():
    if g.user:
        return redirect(url_for("pages.dashboard"))
    return render_template("auth/login.html")


@pages.get("/register")
def register():
    if g.user:
        return redirect(url_for("pages.dashboard"))
    return render_template("auth/register.html")


# BAGIAN | Halaman Dashboard
@pages.get("/dashboard")
@login_required
def dashboard():
    return render_template("dashboard.html")


# BAGIAN | Label tugas dan format waktu untuk template
@pages.app_context_processor
def task_labels():
    return {
        "status_labels": STATUS_LABELS, "priority_labels": PRIORITY_LABELS,
        "task_labels": TASK_LABELS, "label_colors": LABEL_COLORS, "legacy_label_colors": LEGACY_LABEL_COLORS,
    }


@pages.app_template_filter("jakarta_datetime")
def jakarta_datetime(value):
    if value is None:
        return "—"
    return value.replace(tzinfo=timezone.utc).astimezone(JAKARTA).strftime("%d/%m/%Y %H:%M WIB")


# BAGIAN | Daftar tugas dan filter untuk Member dan Admin
def render_task_list(*, admin_view=False):
    board_view = request.args.get("view") == "board"
    filters, errors = validate_task_filters(request.args)
    tasks = [] if errors else db.session.scalars(filtered_tasks_query(filters)).all()
    options = scope_tasks(select(
        TaskLabelAssignment.label_key, func.min(TaskLabelAssignment.name)
    ).join(Task, Task.id == TaskLabelAssignment.task_id).group_by(TaskLabelAssignment.label_key))
    label_choices = {
        key: name or TASK_LABELS.get(key, key)
        for key, name in db.session.execute(options)
    }
    checklist_counts, attachment_counts = board_card_counts(tasks) if board_view else ({}, {})
    return render_template("tasks/list.html", tasks=tasks, filters=filters, errors=errors,
                           admin_view=admin_view, label_choices=label_choices, board_view=board_view,
                           checklist_counts=checklist_counts, attachment_counts=attachment_counts), 422 if errors else 200


@pages.get("/tasks")
@login_required
def tasks():
    return render_task_list()


@pages.get("/admin/tasks")
@admin_required
def admin_tasks():
    return render_task_list(admin_view=True)


# BAGIAN | Halaman tambah, detail, dan edit tugas
@pages.get("/tasks/new")
@login_required
def task_create():
    return render_template("tasks/form.html", task=None,
                           users=assignable_users() if g.user.role == "admin" else [])


@pages.get("/tasks/<int:task_id>")
@login_required
def task_detail(task_id):
    board_filters = None
    if request.args.get("view") == "board":
        filters, errors = validate_task_filters(request.args)
        if not errors:
            board_filters = {key: value for key, value in filters.items() if value}
    return render_template("tasks/detail.html", task=get_visible_task(task_id), board_filters=board_filters)


@pages.get("/tasks/<int:task_id>/edit")
@login_required
def task_edit(task_id):
    task = get_visible_task(task_id)
    return render_template("tasks/form.html", task=task,
                           users=assignable_users() if g.user.role == "admin" else [])
