# FILE | Konfigurasi Flask dari environment dan .env

import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import URL


# BAGIAN | Memuat pengaturan aplikasi dan koneksi database
def load_config():
    # Real environment variables take precedence over the local .env file.
    load_dotenv(Path(__file__).resolve().parents[1] / ".env", override=False)

    try:
        port = int(os.getenv("DB_PORT", "3306"))
        if not 1 <= port <= 65535:
            raise ValueError
    except ValueError:
        raise ValueError("DB_PORT harus berupa angka antara 1 dan 65535.") from None

    # URL.create handles passwords containing characters such as @, /, and #.
    database_url = URL.create(
        "mysql+pymysql",
        username=os.getenv("DB_USER", "taskflow_app"),
        password=os.getenv("DB_PASSWORD", ""),
        host=os.getenv("DB_HOST", "127.0.0.1"),
        port=port,
        database=os.getenv("DB_NAME", "taskflow"),
        query={"charset": "utf8mb4"},
    )

    return {
        "SECRET_KEY": os.getenv("SECRET_KEY"),
        "SQLALCHEMY_DATABASE_URI": database_url,
        "SQLALCHEMY_TRACK_MODIFICATIONS": False,
        "SQLALCHEMY_ENGINE_OPTIONS": {
            "pool_pre_ping": True,
            "pool_recycle": 280,
            "connect_args": {"connect_timeout": 5},
        },
        "SESSION_COOKIE_HTTPONLY": True,
        "SESSION_COOKIE_SAMESITE": "Lax",
        "SESSION_COOKIE_SECURE": os.getenv("SESSION_COOKIE_SECURE", "false").lower() == "true",
        "MAX_CONTENT_LENGTH": 64 * 1024,
    }
