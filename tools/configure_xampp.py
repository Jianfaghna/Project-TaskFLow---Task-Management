# FILE | Penyiapan koneksi aplikasi ke MariaDB XAMPP

"""Point TaskFlow to an already imported XAMPP database without resetting data.

Default: inspect only. --apply creates a dedicated app account if needed and
updates .env. Root credentials are used only during this local setup operation.
"""

import argparse
import getpass
import os
from pathlib import Path
import secrets
import sys

from dotenv import dotenv_values, set_key
import pymysql

from taskflow.models import Task, User

PROJECT = Path(__file__).resolve().parents[1]


def connect(user, password, *, database=None):
    return pymysql.connect(host="127.0.0.1", port=3306, user=user, password=password,
                           database=database, charset="utf8mb4", autocommit=True,
                           connect_timeout=3, read_timeout=10, write_timeout=10)


# BAGIAN | Memeriksa schema, akun database, dan konfigurasi
def configure(*, apply=False, root_password=""):
    with connect("root", root_password) as connection, connection.cursor() as cursor:
        cursor.execute("SELECT VERSION()")
        print("Server XAMPP:", cursor.fetchone()[0])
        cursor.execute("SELECT TABLE_NAME FROM information_schema.TABLES WHERE TABLE_SCHEMA = %s", ("taskflow",))
        tables = {row[0] for row in cursor.fetchall()}
        print("Tabel TaskFlow:", ", ".join(sorted(tables)) or "belum diimport")
        if not {"users", "tasks"} <= tables:
            raise RuntimeError("Import sql/taskflow_schema.sql melalui phpMyAdmin dahulu, lalu jalankan konfigurasi kembali.")
        for model in (User, Task):
            cursor.execute("SELECT COLUMN_NAME FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s",
                           ("taskflow", model.__tablename__))
            columns = {row[0] for row in cursor.fetchall()}
            if columns != set(model.__table__.columns.keys()):
                raise RuntimeError(f"Struktur {model.__tablename__} belum sesuai ERD; tabel tidak diubah.")
        cursor.execute("SELECT (SELECT COUNT(*) FROM taskflow.users), (SELECT COUNT(*) FROM taskflow.tasks)")
        users, tasks = cursor.fetchone()
        print(f"Data XAMPP: {users} pengguna, {tasks} tugas.")
        if not apply:
            return
        env_path = PROJECT / ".env"
        values = dotenv_values(env_path)
        if not values.get("SECRET_KEY"):
            raise RuntimeError("SECRET_KEY belum tersedia. Isi .env dahulu; secret key tidak diganti otomatis.")
        password = values.get("DB_PASSWORD")
        if not password or password in {"ganti-dengan-password-akun-mysql", "ganti-dengan-password-akun-database"}:
            password = secrets.token_urlsafe(32)
        cursor.execute("SELECT COUNT(*) FROM mysql.user WHERE User = %s AND Host = %s", ("taskflow_app", "127.0.0.1"))
        if cursor.fetchone()[0]:
            try:
                with connect("taskflow_app", password):
                    pass
            except pymysql.MySQLError:
                raise RuntimeError("Akun taskflow_app sudah ada dengan password berbeda. Akun tidak diubah; sesuaikan DB_PASSWORD dahulu.") from None
        else:
            cursor.execute("CREATE USER 'taskflow_app'@'127.0.0.1' IDENTIFIED BY %s", (password,))
        cursor.execute("GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, REFERENCES ON taskflow.* TO 'taskflow_app'@'127.0.0.1'")
        with connect("taskflow_app", password, database="taskflow") as app_connection, app_connection.cursor() as app_cursor:
            app_cursor.execute("SELECT COUNT(*) FROM users")
        backup = PROJECT / ".env.before-xampp"
        if not backup.exists():
            with backup.open("xb") as output:
                output.write(env_path.read_bytes())
        for key, value in {"DB_HOST": "127.0.0.1", "DB_PORT": "3306", "DB_NAME": "taskflow",
                           "DB_USER": "taskflow_app", "DB_PASSWORD": password}.items():
            set_key(str(env_path), key, value)
        print(".env dialihkan ke XAMPP port 3306. SECRET_KEY dipertahankan.")
        print("Konfigurasi sebelumnya disimpan di .env.before-xampp (diabaikan Git).")
        print("Akun dan tugas yang sudah ada pada kedua server tidak diubah/dipindahkan.")


def main():
    parser = argparse.ArgumentParser(description="Periksa/konfigurasikan TaskFlow untuk XAMPP port 3306.")
    parser.add_argument("--apply", action="store_true", help="Buat akun koneksi aplikasi jika perlu dan isi .env.")
    parser.add_argument("--ask-password", action="store_true", help="Minta password root XAMPP secara tersembunyi.")
    args = parser.parse_args()
    password = getpass.getpass("Password root XAMPP: ") if args.ask_password else os.getenv("XAMPP_ROOT_PASSWORD", "")
    try:
        configure(apply=args.apply, root_password=password)
    except RuntimeError as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)
    except pymysql.MySQLError as error:
        code = error.args[0] if error.args and isinstance(error.args[0], int) else "tidak tersedia"
        if code == 1034:
            print("Tabel indeks internal MariaDB bermasalah; ini bukan error password koneksi. Detail server:", file=sys.stderr)
            print(error.args[1], file=sys.stderr)
            sys.exit(1)
        print(f"Koneksi/konfigurasi XAMPP gagal (kode {code}). Jalankan MySQL di XAMPP; jika root memakai password, gunakan --ask-password. Rahasia tidak ditampilkan.", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
