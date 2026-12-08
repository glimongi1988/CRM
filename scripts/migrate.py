import os
import sys
from pathlib import Path

import psycopg
from dotenv import load_dotenv


ROOT = Path(__file__).resolve().parents[1]
MIGRATIONS = ROOT / "database" / "migrations"


def main():
    load_dotenv(ROOT / ".env")
    database_url = os.environ.get("DATABASE_URL", "").strip()
    if not database_url:
        raise RuntimeError("Define DATABASE_URL en el entorno o en .env.")

    with psycopg.connect(database_url) as conn:
        conn.execute("CREATE SCHEMA IF NOT EXISTS core")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS core.schema_migrations (
                version varchar(180) PRIMARY KEY,
                applied_at timestamptz NOT NULL DEFAULT now()
            )
            """
        )
        for path in sorted(MIGRATIONS.glob("*.sql")):
            applied = conn.execute(
                "SELECT 1 FROM core.schema_migrations WHERE version = %s",
                (path.name,),
            ).fetchone()
            if applied:
                print(f"Ya aplicada: {path.name}")
                continue
            sql = path.read_text(encoding="utf-8")
            for statement in sql.split(";"):
                if statement.strip():
                    conn.execute(statement)
            conn.execute(
                "INSERT INTO core.schema_migrations (version) VALUES (%s)",
                (path.name,),
            )
            print(f"Aplicada: {path.name}")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"Falló la migración: {error}", file=sys.stderr)
        raise
