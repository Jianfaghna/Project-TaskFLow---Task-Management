# FILE | Validasi isi tugas dan parameter filter

import re
from hashlib import sha256
from datetime import date

from taskflow.tasks.description import DESCRIPTION_LIMIT, store_rich_description

STATUS_LABELS = {"to_do": "To Do", "in_progress": "In Progress", "done": "Done"}
PRIORITY_LABELS = {"low": "Low", "medium": "Medium", "high": "High"}
TASK_LABELS = {
    "development": "Pengembangan",
    "qa": "QA",
    "documentation": "Dokumentasi",
    "administration": "Administrasi",
    "learning": "Belajar",
}
LABEL_COLORS = {"blue": "Biru", "green": "Hijau", "purple": "Ungu", "orange": "Jingga", "red": "Merah", "teal": "Toska"}
LEGACY_LABEL_COLORS = dict(zip(TASK_LABELS, ("blue", "green", "purple", "orange", "red")))
TASK_FIELDS = {"title", "description", "description_delta", "status", "priority", "due_date", "owner_id", "labels"}


def display_task_label(key, name, color):
    return {
        "name": name or TASK_LABELS.get(key, key),
        "color": color if color in LABEL_COLORS else LEGACY_LABEL_COLORS.get(key, "blue"),
    }


# BAGIAN | Normalisasi label baru dan kompatibilitas label lama
def validate_labels(raw):
    if not isinstance(raw, list) or len(raw) > 12:
        raise ValueError("Gunakan maksimal 12 label per tugas.")
    labels = {}
    legacy_keys = {name.casefold(): key for key, name in TASK_LABELS.items()}
    for entry in raw:
        if isinstance(entry, str) and entry in TASK_LABELS:
            key, name, color = entry, None, None
        elif isinstance(entry, dict) and set(entry) == {"name", "color"}:
            name, color = entry["name"], entry["color"]
            if not isinstance(name, str) or not 1 <= len(name.strip()) <= 40:
                raise ValueError("Nama label wajib berisi 1–40 karakter.")
            if not isinstance(color, str) or color not in LABEL_COLORS:
                raise ValueError("Pilih warna label dari palet yang tersedia.")
            name = name.strip()
            normalized = name.casefold()
            key = legacy_keys.get(normalized) or "c_" + sha256(normalized.encode()).hexdigest()[:22]
        else:
            raise ValueError("Format label tidak valid.")
        if key in labels:
            raise ValueError("Nama label pada satu tugas harus berbeda.")
        labels[key] = {"name": name, "color": color}
    return labels


# BAGIAN | Validasi payload tambah dan edit tugas
def validate_task_payload(payload, *, partial=False):
    errors = {key: "Field ini ditentukan oleh server atau tidak diperbolehkan." for key in payload.keys() - TASK_FIELDS}
    values = {}
    if not partial:
        values.update(description=None, status="to_do", priority="medium", due_date=None)
    elif not payload:
        errors["_schema"] = "Kirim minimal satu field yang ingin diubah."

    if "title" in payload or not partial:
        title = payload.get("title")
        if not isinstance(title, str) or not 3 <= len(title.strip()) <= 120:
            errors["title"] = "Judul wajib diisi dengan 3–120 karakter setelah trim."
        else:
            values["title"] = title.strip()
    if "description_delta" in payload:
        try:
            if "description" in payload:
                raise ValueError("Kirim satu format deskripsi saja.")
            values["description"] = store_rich_description(payload["description_delta"])
        except ValueError as error:
            errors["description"] = str(error)
    elif "description" in payload:
        description = payload["description"]
        if description is not None and (not isinstance(description, str) or len(description) > DESCRIPTION_LIMIT):
            errors["description"] = "Deskripsi harus berupa teks maksimal 1.000 karakter atau null."
        else:
            values["description"] = description
    for field, labels, label in (
        ("status", STATUS_LABELS, "Status"), ("priority", PRIORITY_LABELS, "Prioritas"),
    ):
        if field in payload:
            value = payload[field]
            if not isinstance(value, str) or value not in labels:
                errors[field] = f"{label} tidak valid."
            else:
                values[field] = value
    if "due_date" in payload:
        value = payload["due_date"]
        if value is None:
            values["due_date"] = None
        elif isinstance(value, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
            try:
                parsed = date.fromisoformat(value)
                # Match the supported DATE range of the approved MySQL type.
                if parsed.year < 1000:
                    errors["due_date"] = "Deadline berada di luar rentang DATE MySQL (1000–9999)."
                else:
                    values["due_date"] = parsed
            except ValueError:
                errors["due_date"] = "Tanggal deadline tidak valid."
        else:
            errors["due_date"] = "Gunakan format YYYY-MM-DD atau null untuk deadline."
    if "owner_id" in payload:
        value = payload["owner_id"]
        if type(value) is not int or not 1 <= value <= 4294967295:
            errors["owner_id"] = "Pemilik harus berupa ID pengguna yang valid."
        else:
            values["owner_id"] = value
    if "labels" in payload:
        try:
            values["labels"] = validate_labels(payload["labels"])
        except ValueError as error:
            errors["labels"] = str(error)
    return values, errors


# BAGIAN | Validasi pencarian dan filter daftar tugas
def validate_task_filters(args):
    filters = {
        "search": args.get("search", "").strip(),
        "status": args.get("status", ""),
        "priority": args.get("priority", ""),
        "overdue": args.get("overdue", ""),
        "label": args.get("label", ""),
    }
    errors = {}
    for field, labels in (("status", STATUS_LABELS), ("priority", PRIORITY_LABELS)):
        if filters[field] and filters[field] not in labels:
            errors[field] = "Nilai filter tidak valid."
    if filters["overdue"] not in {"", "1"}:
        errors["overdue"] = "Nilai filter deadline tidak valid."
    if filters["label"] and filters["label"] not in TASK_LABELS and not re.fullmatch(r"c_[0-9a-f]{22}", filters["label"]):
        errors["label"] = "Nilai filter label tidak valid."
    return filters, errors


# BAGIAN | Validasi perubahan langkah yang disimpan bersama tugas
def validate_checklist_changes(changes, *, editing=False):
    if not isinstance(changes, list) or len(changes) > 100:
        raise ValueError("Simpan maksimal 100 perubahan checklist sekaligus.")
    normalized = []
    seen = set()
    for change in changes:
        if not isinstance(change, dict):
            raise ValueError("Format perubahan checklist tidak valid.")
        keys = set(change)
        if keys != {"text"}:
            item_id = change.get("id")
            if (not editing or keys not in ({"id", "text"}, {"id", "delete"})
                    or type(item_id) is not int or not 1 <= item_id <= 4294967295 or item_id in seen):
                raise ValueError("Referensi langkah checklist tidak valid.")
            seen.add(item_id)
        if keys == {"id", "delete"}:
            if change["delete"] is not True:
                raise ValueError("Penanda penghapusan langkah tidak valid.")
            normalized.append(change)
        else:
            text = change["text"]
            if not isinstance(text, str) or not 1 <= len(text.strip()) <= 200:
                raise ValueError("Isi setiap langkah checklist dengan 1–200 karakter.")
            normalized.append({**change, "text": text.strip()})
    return normalized
