# FILE | API lampiran privat dan validasi file
import re
from io import BytesIO
from pathlib import Path
from uuid import uuid4
from zipfile import BadZipFile, ZipFile

from flask import Blueprint, abort, current_app, g, request, send_file, url_for
from sqlalchemy import select

from taskflow.extensions import db
from taskflow.models import TaskAttachment
from taskflow.responses import error_response, success_response
from taskflow.auth.permissions import login_required
from taskflow.tasks.queries import check_task_access

attachment_api = Blueprint("attachment_api", __name__, url_prefix="/api/tasks")
MAX_ATTACHMENT_BYTES = 5 * 1024 * 1024
FILE_TYPES = {
    ".png": ("image/png", b"\x89PNG\r\n\x1a\n"),
    ".jpg": ("image/jpeg", b"\xff\xd8\xff"),
    ".jpeg": ("image/jpeg", b"\xff\xd8\xff"),
    ".pdf": ("application/pdf", b"%PDF-"),
    ".xlsx": ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", b"PK\x03\x04"),
}


# BAGIAN | Penyimpanan di luar folder aset publik
def attachment_path(key):
    if not re.fullmatch(r"[0-9a-f]{32}", key):
        raise ValueError("Invalid attachment storage key")
    root = current_app.config.get("ATTACHMENT_DIRECTORY")
    return Path(root or Path(current_app.instance_path) / "attachments") / key


def remove_attachment_files(keys):
    for key in keys:
        try:
            attachment_path(key).unlink(missing_ok=True)
        except (OSError, ValueError):
            current_app.logger.warning("Failed to clean up a private attachment file.")


def attachment_data(item):
    return {
        "id": item.id, "filename": item.filename, "content_type": item.content_type,
        "size_bytes": item.size_bytes, "uploaded_by_id": item.uploaded_by_id,
        "uploaded_at": item.uploaded_at.isoformat() + "Z",
        "download_url": url_for("attachment_api.download_attachment", task_id=item.task_id, item_id=item.id),
        "delete_url": url_for("attachment_api.delete_attachment", task_id=item.task_id, item_id=item.id),
    }


def find_attachment(task_id, item_id):
    item = db.session.scalar(select(TaskAttachment).where(
        TaskAttachment.task_id == task_id, TaskAttachment.id == item_id,
    ))
    if item is None:
        abort(404)
    return item


def matches_type(extension, data):
    if not data.startswith(FILE_TYPES[extension][1]):
        return False
    if extension != ".xlsx":
        return True
    try:
        with ZipFile(BytesIO(data)) as archive:
            archive.getinfo("[Content_Types].xml")
            archive.getinfo("xl/workbook.xml")
    except (BadZipFile, KeyError):
        return False
    return True


# BAGIAN | Daftar dan unggah lampiran sesuai izin tugas
@attachment_api.get("/<int:task_id>/attachments")
@login_required
def list_attachments(task_id):
    check_task_access(task_id)
    items = db.session.scalars(select(TaskAttachment).where(
        TaskAttachment.task_id == task_id
    ).order_by(TaskAttachment.id.desc()))
    return success_response("Lampiran tugas.", {"items": [attachment_data(item) for item in items]})


def read_attachment():
    files = request.files.getlist("file")
    if len(files) != 1 or not files[0].filename:
        return None, error_response("FILE_REQUIRED", "Pilih satu file untuk diunggah.", 422)
    file = files[0]
    filename = file.filename.replace("\\", "/").rsplit("/", 1)[-1]
    filename = re.sub(r"[\x00-\x1f\x7f]", "", filename).strip()
    extension = Path(filename).suffix.lower()
    if len(filename) > 200 or extension not in FILE_TYPES:
        return None, error_response("INVALID_FILE", "Gunakan PNG, JPG, PDF, atau XLSX dengan nama maksimal 200 karakter.", 422)
    data = file.stream.read(MAX_ATTACHMENT_BYTES + 1)
    if len(data) > MAX_ATTACHMENT_BYTES:
        return None, error_response("FILE_TOO_LARGE", "Ukuran lampiran maksimal 5 MB.", 413)
    if not matches_type(extension, data):
        return None, error_response("INVALID_FILE", "Isi file kosong atau tidak sesuai dengan formatnya.", 422)
    return (filename, FILE_TYPES[extension][0], data), None


def store_attachment(task_id, attachment):
    filename, content_type, data = attachment
    item = TaskAttachment(task_id=task_id, uploaded_by_id=g.user.id, filename=filename,
                          storage_key=uuid4().hex, content_type=content_type, size_bytes=len(data))
    db.session.add(item)
    db.session.flush()
    path = attachment_path(item.storage_key)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(data)
    except FileExistsError:
        db.session.rollback()
        return None, error_response("UPLOAD_FAILED", "Lampiran belum tersimpan. Coba unggah lagi.", 500)
    except OSError:
        remove_attachment_files([item.storage_key])
        db.session.rollback()
        return None, error_response("UPLOAD_FAILED", "Penyimpanan lampiran bermasalah. Coba lagi nanti.", 500)
    return item, None


@attachment_api.post("/<int:task_id>/attachments")
@login_required
def upload_attachment(task_id):
    check_task_access(task_id)
    attachment, error = read_attachment()
    if error is not None:
        return error
    check_task_access(task_id, lock=True)
    item, error = store_attachment(task_id, attachment)
    if error is not None:
        return error
    db.session.commit()
    return success_response("Lampiran berhasil diunggah.", {"item": attachment_data(item)}, 201)


# BAGIAN | Unduh dan hapus file dengan otorisasi server
@attachment_api.get("/<int:task_id>/attachments/<int:item_id>/download")
@login_required
def download_attachment(task_id, item_id):
    check_task_access(task_id)
    item = find_attachment(task_id, item_id)
    path = attachment_path(item.storage_key)
    try:
        return send_file(path, mimetype=item.content_type, as_attachment=True, download_name=item.filename)
    except FileNotFoundError:
        return error_response("FILE_MISSING", "File lampiran tidak tersedia.", 404)


@attachment_api.delete("/<int:task_id>/attachments/<int:item_id>")
@login_required
def delete_attachment(task_id, item_id):
    check_task_access(task_id, lock=True)
    item = find_attachment(task_id, item_id)
    key = item.storage_key
    db.session.delete(item)
    db.session.commit()
    remove_attachment_files([key])
    return "", 204
