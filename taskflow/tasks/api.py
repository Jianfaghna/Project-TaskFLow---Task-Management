# FILE | API CRUD tugas dan daftar pemilik

import json

from flask import Blueprint, abort, g, request, url_for
from sqlalchemy import select

from taskflow.extensions import db
from taskflow.tasks.attachments import read_attachment, remove_attachment_files, store_attachment
from taskflow.models import Task, TaskAttachment, TaskChecklistItem, TaskLabelAssignment, User
from taskflow.responses import error_response, json_object, success_response
from taskflow.auth.permissions import admin_required, login_required
from taskflow.tasks.queries import assignable_users, check_task_access, filtered_tasks_query, get_visible_task
from taskflow.tasks.validation import validate_checklist_changes, validate_task_filters, validate_task_payload

task_api = Blueprint("task_api", __name__, url_prefix="/api")


# BAGIAN | Daftar dan detail tugas sesuai izin
@task_api.get("/tasks")
@login_required
def list_tasks():
    filters, errors = validate_task_filters(request.args)
    if errors:
        return error_response("VALIDATION_ERROR", "Periksa filter tugas.", 422, errors)
    tasks = db.session.scalars(filtered_tasks_query(filters)).all()
    return success_response("Daftar tugas.", {"tasks": [task.to_public_dict() for task in tasks]})


@task_api.get("/tasks/<int:task_id>")
@login_required
def task_detail(task_id):
    return success_response("Detail tugas.", {"task": get_visible_task(task_id).to_public_dict()})


# BAGIAN | Validasi payload dan izin menetapkan pemilik
def validated_values(payload, *, partial=False):
    if g.user.role != "admin" and "owner_id" in payload:
        return None, error_response("FORBIDDEN", "Hanya Admin yang dapat menetapkan pemilik tugas.", 403)
    values, errors = validate_task_payload(payload, partial=partial)
    if "owner_id" in values and db.session.get(User, values["owner_id"]) is None:
        errors["owner_id"] = "Pengguna yang dipilih tidak ditemukan."
    if errors:
        return None, error_response("VALIDATION_ERROR", "Periksa kembali data tugas.", 422, errors)
    return values, None


# BAGIAN | Membuat tugas
@task_api.post("/tasks")
@login_required
def create_task():
    attachment = None
    if request.mimetype == "multipart/form-data":
        try:
            payload = json.loads(request.form.get("task", ""))
        except (ValueError, RecursionError):
            abort(400)
        if not isinstance(payload, dict):
            abort(400)
        attachment, error = read_attachment()
        if error is not None:
            return error
    else:
        payload = json_object()
    try:
        changes = validate_checklist_changes(payload.pop("checklist_changes", []))
    except ValueError as error:
        return error_response("VALIDATION_ERROR", str(error), 422)
    values, error = validated_values(payload)
    if error is not None:
        return error
    owner_id = values.pop("owner_id", g.user.id)
    labels = values.pop("labels", {})
    task = Task(**values, owner_id=owner_id, created_by_id=g.user.id)
    task.label_assignments = [TaskLabelAssignment(label_key=key, **details) for key, details in labels.items()]
    db.session.add(task)
    if changes or attachment:
        db.session.flush()
    if changes:
        apply_checklist_changes(task.id, changes, {})
    if attachment:
        _, error = store_attachment(task.id, attachment)
        if error is not None:
            return error
    db.session.commit()
    return success_response("Tugas berhasil ditambahkan.", {
        "task": task.to_public_dict(),
        "redirect_url": url_for("pages.task_detail", task_id=task.id, saved="created"),
    }, 201)


# BAGIAN | Memperbarui tugas
@task_api.patch("/tasks/<int:task_id>")
@login_required
def update_task(task_id):
    task = get_visible_task(task_id)
    payload = json_object()
    try:
        changes = validate_checklist_changes(payload.pop("checklist_changes", []), editing=True)
    except ValueError as error:
        return error_response("VALIDATION_ERROR", str(error), 422)
    values = {}
    if payload or not changes:
        values, error = validated_values(payload, partial=True)
        if error is not None:
            return error
    labels = values.pop("labels", None)
    if changes or labels is not None or "status" in values:
        check_task_access(task_id, lock=True)
    if changes:
        ids = {change["id"] for change in changes if "id" in change}
        items = {}
        if ids:
            items = {item.id: item for item in db.session.scalars(
                select(TaskChecklistItem).where(
                    TaskChecklistItem.task_id == task_id, TaskChecklistItem.id.in_(ids)
                ).with_for_update()
            )}
        if ids != items.keys():
            return error_response("CHECKLIST_CONFLICT", "Langkah checklist sudah berubah. Buka ulang halaman edit.", 409)
        apply_checklist_changes(task_id, changes, items)
    if labels is not None:
        update_task_labels(task_id, labels)
    # Validate the complete patch before mutating any ORM attributes.
    for field, value in values.items():
        setattr(task, field, value)
    if "owner_id" in values:
        # A loaded relationship must not retain the old owner in this response.
        task.owner = db.session.get(User, values["owner_id"])
    db.session.commit()
    return success_response("Tugas berhasil diperbarui.", {
        "task": task.to_public_dict(),
        "redirect_url": url_for("pages.task_detail", task_id=task.id, saved="updated"),
    })


# BAGIAN | Menghapus tugas
@task_api.delete("/tasks/<int:task_id>")
@login_required
def delete_task(task_id):
    task = get_visible_task(task_id)
    check_task_access(task_id, lock=True)
    files = list(db.session.execute(
        select(TaskAttachment.storage_key).where(TaskAttachment.task_id == task_id).with_for_update()
    ).scalars())
    db.session.delete(task)
    db.session.commit()
    remove_attachment_files(files)
    return "", 204


# BAGIAN | Sinkronisasi label saat menyimpan perubahan tugas
def update_task_labels(task_id, labels):
    existing = {entry.label_key: entry for entry in db.session.scalars(
        select(TaskLabelAssignment).where(TaskLabelAssignment.task_id == task_id).with_for_update()
    )}
    wanted = set(labels)
    for key in existing.keys() - wanted:
        db.session.delete(existing[key])
    for key, details in labels.items():
        if key in existing:
            existing[key].name = details["name"]
            existing[key].color = details["color"]
        else:
            db.session.add(TaskLabelAssignment(task_id=task_id, label_key=key, **details))


# BAGIAN | Checklist dengan akses yang sama seperti tugas induk
def apply_checklist_changes(task_id, changes, items):
    for change in changes:
        if "id" not in change:
            db.session.add(TaskChecklistItem(task_id=task_id, text=change["text"]))
        elif "delete" in change:
            db.session.delete(items[change["id"]])
        else:
            items[change["id"]].text = change["text"]


@task_api.get("/tasks/<int:task_id>/checklist")
@login_required
def list_checklist(task_id):
    check_task_access(task_id)
    items = db.session.scalars(
        select(TaskChecklistItem).where(TaskChecklistItem.task_id == task_id).order_by(TaskChecklistItem.id)
    )
    return success_response("Checklist tugas.", {"items": [item.to_public_dict() for item in items]})


@task_api.post("/tasks/<int:task_id>/checklist")
@login_required
def create_checklist_item(task_id):
    check_task_access(task_id, lock=True)
    payload = json_object()
    text = payload.get("text")
    if set(payload) != {"text"} or not isinstance(text, str) or not 1 <= len(text.strip()) <= 200:
        return error_response("VALIDATION_ERROR", "Isi langkah dengan 1–200 karakter.", 422)
    item = TaskChecklistItem(task_id=task_id, text=text.strip(), completed=False)
    db.session.add(item)
    db.session.commit()
    return success_response("Langkah ditambahkan.", {"item": item.to_public_dict()}, 201)


@task_api.route("/tasks/<int:task_id>/checklist/<int:item_id>", methods=["PATCH", "DELETE"])
@login_required
def change_checklist_item(task_id, item_id):
    check_task_access(task_id, lock=True)
    item = db.session.scalar(select(TaskChecklistItem).where(
        TaskChecklistItem.task_id == task_id, TaskChecklistItem.id == item_id
    ))
    if item is None:
        abort(404)
    if request.method == "DELETE":
        db.session.delete(item)
        db.session.commit()
        return "", 204
    payload = json_object()
    if set(payload) != {"completed"} or type(payload["completed"]) is not bool:
        return error_response("VALIDATION_ERROR", "Status centang harus berupa true atau false.", 422)
    item.completed = payload["completed"]
    db.session.commit()
    return success_response("Checklist diperbarui.", {"item": item.to_public_dict()})


# BAGIAN | Daftar pemilik untuk Admin
@task_api.get("/users")
@admin_required
def users():
    return success_response("Daftar pengguna untuk penetapan tugas.", {
        "users": [{"id": user.id, "full_name": user.full_name, "email": user.email} for user in assignable_users()],
    })
