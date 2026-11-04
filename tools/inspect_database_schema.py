# FILE | Pengambilan metadata schema untuk audit ERD

"""Inspect schema metadata only; never read account/task records or credentials."""
import json
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT))

from sqlalchemy import inspect, text

from app import create_app
from taskflow.extensions import db

app = create_app()
with app.app_context():
    inspector = inspect(db.engine)
    with db.engine.connect() as connection:
        version = connection.scalar(text("SELECT VERSION()"))
        foreign_keys = connection.execute(text("""
            SELECT TABLE_NAME, CONSTRAINT_NAME, DELETE_RULE, UPDATE_RULE
            FROM information_schema.REFERENTIAL_CONSTRAINTS
            WHERE CONSTRAINT_SCHEMA = DATABASE()
        """)).mappings().all()
    result = {"server_version": version, "tables": {}, "referential_rules": [dict(row) for row in foreign_keys]}
    for name in inspector.get_table_names():
        result["tables"][name] = {
            "columns": [
                {"name": col["name"], "type": str(col["type"]),
                 "unsigned": getattr(col["type"], "unsigned", None), "nullable": col["nullable"],
                 "default": col.get("default"), "autoincrement": col.get("autoincrement")}
                for col in inspector.get_columns(name)
            ],
            "primary_key": inspector.get_pk_constraint(name),
            "unique_constraints": inspector.get_unique_constraints(name),
            "indexes": inspector.get_indexes(name),
            "foreign_keys": inspector.get_foreign_keys(name),
            "check_constraints": inspector.get_check_constraints(name),
            "table_options": inspector.get_table_options(name),
        }
    output = PROJECT / "artifacts" / "review" / "database-schema-review.json"
    output.write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
    print(json.dumps(result, indent=2, default=str))
