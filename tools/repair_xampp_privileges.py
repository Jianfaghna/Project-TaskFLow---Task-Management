# FILE | Alat pemeliharaan tabel hak akses XAMPP

"""Back up the specific corrupted XAMPP mysql.db table; repair only with --repair.

This is a maintenance helper, not an application command. It never resets XAMPP
data directories or changes user tables. Use only after reviewing the diagnosis.
"""

import argparse
import json
import os
from pathlib import Path
import secrets
import shutil
import sys

import pymysql
from tools.configure_xampp import connect


# BAGIAN | Backup dan opsi perbaikan tabel privilege
def run(*, repair=False):
    with connect("root", os.getenv("XAMPP_ROOT_PASSWORD", "")) as connection, connection.cursor() as cursor:
        cursor.execute("SELECT @@datadir, VERSION()")
        directory, version = cursor.fetchone()
        data = Path(directory).resolve()
        if data != Path("C:/xampp/mysql/data").resolve() or "mariadb" not in version.lower():
            raise RuntimeError("Server bukan MariaDB pada instalasi XAMPP yang didiagnosis. Tidak ada perbaikan.")
        cursor.execute("CHECK TABLE mysql.db")
        before = cursor.fetchall()
        print("Kondisi awal:", before)
        if before and before[-1][2:] == ("status", "OK"):
            print("Tabel sudah OK; tidak diperbaiki.")
            return
        backup = Path(os.environ["LOCALAPPDATA"]) / "TaskFlow" / "backups" / ("xampp-mysql-db-" + secrets.token_hex(6))
        backup.mkdir(parents=True, exist_ok=False)
        cursor.execute("SET SESSION lock_wait_timeout = 10")
        # Keep a short read lock while copying the three Aria table files.
        # The connection always releases the lock before any repair is attempted.
        cursor.execute("FLUSH TABLES WITH READ LOCK")
        try:
            for name in ("db.frm", "db.MAD", "db.MAI"):
                source = data / "mysql" / name
                if not source.is_file():
                    raise RuntimeError("Berkas tabel tidak lengkap. Perbaikan dibatalkan.")
                shutil.copy2(source, backup / name)
        finally:
            cursor.execute("UNLOCK TABLES")
        (backup / "diagnosis.json").write_text(json.dumps({"server": version, "table": "mysql.db", "check_before": before}, indent=2), encoding="utf-8")
        print("Cadangan tersimpan:", backup)
        if not repair:
            print("Hanya pencadangan; tabel belum diperbaiki.")
            return
        cursor.execute("REPAIR NO_WRITE_TO_BINLOG TABLE mysql.db QUICK")
        print("Hasil repair indeks:", cursor.fetchall())
        cursor.execute("CHECK TABLE mysql.db")
        after = cursor.fetchall()
        print("Kondisi akhir:", after)
        if not after or after[-1][2:] != ("status", "OK"):
            raise RuntimeError("Tabel belum OK. Tidak ada upaya repair tambahan/reset. Cadangan dipertahankan.")
        cursor.execute("FLUSH PRIVILEGES")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Cadangkan mysql.db XAMPP; repair indeks hanya jika --repair disetujui.")
    parser.add_argument("--repair", action="store_true")
    args = parser.parse_args()
    try:
        run(repair=args.repair)
    except (RuntimeError, OSError, pymysql.MySQLError) as error:
        print(str(error) if isinstance(error, RuntimeError) else "Pemeliharaan XAMPP gagal; tidak dilakukan reset atau perbaikan tabel lain.", file=sys.stderr)
        sys.exit(1)
