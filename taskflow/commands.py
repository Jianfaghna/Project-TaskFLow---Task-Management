# FILE | Perintah Flask CLI untuk database dan akun Admin

import click
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from taskflow.extensions import db
from taskflow.models import User
from taskflow.auth.validation import validate_registration


# BAGIAN | Pemeriksaan koneksi MySQL atau MariaDB
def _database_version():
    if db.engine.dialect.name not in {"mysql", "mariadb"}:
        raise click.ClickException("Konfigurasi TaskFlow harus menggunakan MySQL atau MariaDB.")
    with db.engine.connect() as connection:
        version = connection.execute(text("SELECT VERSION()")).scalar_one()
    return version


def register_commands(app):
    # BAGIAN | CLI check-db
    @app.cli.command("check-db")
    def check_db():
        """Periksa koneksi dan versi MySQL/MariaDB tanpa mengubah data."""
        try:
            version = _database_version()
        except SQLAlchemyError:
            raise click.ClickException(
                "Koneksi database gagal. Jalankan MySQL di XAMPP dan periksa konfigurasi DB_* di .env."
            ) from None
        engine = "MariaDB" if "mariadb" in version.lower() else "MySQL"
        click.echo(f"Koneksi {engine} berhasil. Versi server: {version}")

    # BAGIAN | CLI init-db
    @app.cli.command("init-db")
    def init_db():
        """Buat tabel TaskFlow yang belum ada pada database MySQL/MariaDB."""
        try:
            _database_version()
            db.create_all()
        except SQLAlchemyError:
            raise click.ClickException(
                "Pembuatan tabel gagal. Periksa koneksi, database, dan hak akses akun MySQL."
            ) from None
        click.echo("Tabel TaskFlow siap, termasuk checklist. Tabel yang sudah ada tidak diubah.")

    # BAGIAN | CLI create-admin
    @app.cli.command("create-admin")
    @click.option("--email", prompt="Email Admin")
    @click.option("--name", prompt="Nama lengkap")
    @click.option("--show-password", is_flag=True,
                  help="Gunakan input password terlihat jika input tersembunyi tidak berfungsi di terminal.")
    def create_admin(email, name, show_password):
        """Buat akun Admin; gunakan --show-password untuk input terminal biasa."""
        if show_password:
            click.echo("Mode input terlihat: karakter password akan tampil di terminal ini.")
        password = click.prompt("Password (minimal 8 karakter)", hide_input=not show_password,
                                confirmation_prompt="Ulangi password")
        values, errors = validate_registration({
            "full_name": name, "email": email,
            "password": password, "confirm_password": password,
        })
        if errors:
            raise click.ClickException(" ".join(errors.values()))
        try:
            _database_version()
            if db.session.scalar(select(User).where(User.email == values["email"])) is not None:
                raise click.ClickException("Email sudah digunakan. Akun yang ada tidak diubah.")
            user = User(full_name=values["full_name"], email=values["email"], role="admin")
            user.set_password(values["password"])
            db.session.add(user)
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            raise click.ClickException("Akun Admin gagal dibuat. Periksa apakah email sudah digunakan.") from None
        except SQLAlchemyError:
            db.session.rollback()
            raise click.ClickException("Akun Admin gagal dibuat. Periksa koneksi MySQL dan tabel users.") from None
        click.echo("Akun Admin berhasil dibuat.")
