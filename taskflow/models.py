# FILE | Model database User dan Task

from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, ForeignKey, String, Text, false
from sqlalchemy.dialects.mysql import INTEGER
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates
from werkzeug.security import check_password_hash, generate_password_hash

from taskflow.extensions import db
from taskflow.tasks.description import DESCRIPTION_LIMIT, read_description


# BAGIAN | Langkah checklist yang terikat pada satu tugas
class TaskChecklistItem(db.Model):
    __tablename__ = "task_checklist_items"
    __table_args__ = {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"}

    id: Mapped[int] = mapped_column(INTEGER(unsigned=True), primary_key=True, autoincrement=True)
    task_id: Mapped[int] = mapped_column(
        INTEGER(unsigned=True), ForeignKey("tasks.id", name="fk_checklist_items_task", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    text: Mapped[str] = mapped_column(String(200), nullable=False)
    completed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=false())

    def to_public_dict(self):
        return {"id": self.id, "text": self.text, "completed": self.completed}


# BAGIAN | Relasi tugas ke label dari katalog aplikasi
class TaskLabelAssignment(db.Model):
    __tablename__ = "task_label_assignments"
    __table_args__ = {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"}

    task_id: Mapped[int] = mapped_column(
        INTEGER(unsigned=True), ForeignKey("tasks.id", name="fk_task_label_assignments_task", ondelete="CASCADE"),
        primary_key=True,
    )
    label_key: Mapped[str] = mapped_column(String(24), primary_key=True, index=True)
    name: Mapped[str | None] = mapped_column(String(40))
    color: Mapped[str | None] = mapped_column(String(12))


# BAGIAN | Metadata lampiran privat milik tugas
class TaskAttachment(db.Model):
    __tablename__ = "task_attachments"
    __table_args__ = {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"}

    id: Mapped[int] = mapped_column(INTEGER(unsigned=True), primary_key=True, autoincrement=True)
    task_id: Mapped[int] = mapped_column(
        INTEGER(unsigned=True), ForeignKey("tasks.id", name="fk_attachments_task", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    uploaded_by_id: Mapped[int] = mapped_column(
        INTEGER(unsigned=True), ForeignKey("users.id", name="fk_attachments_uploader", ondelete="RESTRICT"),
        nullable=False, index=True,
    )
    filename: Mapped[str] = mapped_column(String(200), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(32), nullable=False, unique=True)
    content_type: Mapped[str] = mapped_column(String(100), nullable=False)
    size_bytes: Mapped[int] = mapped_column(INTEGER(unsigned=True), nullable=False)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=lambda: utc_now())

JAKARTA = ZoneInfo("Asia/Jakarta")


# BAGIAN | Timestamp UTC untuk penyimpanan
def utc_now():
    # MySQL DATETIME stores a naive value; all audit timestamps use UTC.
    return datetime.now(timezone.utc).replace(tzinfo=None)


# BAGIAN | Akun, role, dan hashing password
class User(db.Model):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('admin', 'member')", name="ck_users_role"),
        {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"},
    )

    id: Mapped[int] = mapped_column(INTEGER(unsigned=True), primary_key=True, autoincrement=True)
    full_name: Mapped[str] = mapped_column(String(100), nullable=False)
    email: Mapped[str] = mapped_column(String(254), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(10), nullable=False, default="member", server_default="member")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utc_now)

    owned_tasks: Mapped[list["Task"]] = relationship(
        back_populates="owner", foreign_keys="Task.owner_id", passive_deletes="all"
    )
    created_tasks: Mapped[list["Task"]] = relationship(
        back_populates="created_by", foreign_keys="Task.created_by_id", passive_deletes="all"
    )

    @validates("email")
    def normalize_email(self, key, value):
        return value.strip().lower()

    @validates("role")
    def validate_role(self, key, value):
        if value not in {"admin", "member"}:
            raise ValueError("Role harus admin atau member.")
        return value

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def to_public_dict(self):
        return {
            "id": self.id,
            "full_name": self.full_name,
            "email": self.email,
            "role": self.role,
            "created_at": self.created_at.isoformat() + "Z" if self.created_at else None,
        }


# BAGIAN | Data tugas, relasi, validasi, dan keterlambatan
class Task(db.Model):
    __tablename__ = "tasks"
    __table_args__ = (
        CheckConstraint("status IN ('to_do', 'in_progress', 'done')", name="ck_tasks_status"),
        CheckConstraint("priority IN ('low', 'medium', 'high')", name="ck_tasks_priority"),
        {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"},
    )

    id: Mapped[int] = mapped_column(INTEGER(unsigned=True), primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="to_do", server_default="to_do")
    priority: Mapped[str] = mapped_column(String(10), nullable=False, default="medium", server_default="medium")
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    owner_id: Mapped[int] = mapped_column(
        INTEGER(unsigned=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    created_by_id: Mapped[int] = mapped_column(
        INTEGER(unsigned=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utc_now, onupdate=utc_now)

    owner: Mapped[User] = relationship(back_populates="owned_tasks", foreign_keys=[owner_id])
    created_by: Mapped[User] = relationship(back_populates="created_tasks", foreign_keys=[created_by_id])
    label_assignments: Mapped[list[TaskLabelAssignment]] = relationship(
        order_by=TaskLabelAssignment.label_key, passive_deletes="all",
    )

    @property
    def label_keys(self):
        return [assignment.label_key for assignment in self.label_assignments]

    @validates("title")
    def validate_title(self, key, value):
        value = value.strip()
        if not 3 <= len(value) <= 120:
            raise ValueError("Judul tugas harus terdiri dari 3–120 karakter.")
        return value

    @validates("description")
    def validate_description(self, key, value):
        if value is not None and len(read_description(value)[0]) > DESCRIPTION_LIMIT:
            raise ValueError("Deskripsi tugas maksimal 1.000 karakter.")
        return value

    @validates("status")
    def validate_status(self, key, value):
        if value not in {"to_do", "in_progress", "done"}:
            raise ValueError("Status tugas tidak valid.")
        return value

    @validates("priority")
    def validate_priority(self, key, value):
        if value not in {"low", "medium", "high"}:
            raise ValueError("Prioritas tugas tidak valid.")
        return value

    @property
    def is_overdue(self):
        return self.is_overdue_on(datetime.now(JAKARTA).date())

    def is_overdue_on(self, today):
        return self.due_date is not None and self.due_date < today and self.status != "done"

    def to_public_dict(self):
        description, delta = read_description(self.description)
        result = {
            "id": self.id,
            "title": self.title,
            "description": description,
            "status": self.status,
            "priority": self.priority,
            "due_date": self.due_date.isoformat() if self.due_date else None,
            "owner_id": self.owner_id,
            "created_by_id": self.created_by_id,
            "owner": {"id": self.owner.id, "full_name": self.owner.full_name},
            "created_by": {"id": self.created_by.id, "full_name": self.created_by.full_name},
            "created_at": self.created_at.isoformat() + "Z" if self.created_at else None,
            "updated_at": self.updated_at.isoformat() + "Z" if self.updated_at else None,
            "is_overdue": self.is_overdue,
            "labels": self.label_keys,
        }
        if delta is not None:
            result["description_delta"] = delta
        return result
