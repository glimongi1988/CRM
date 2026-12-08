import getpass
import os
import secrets
import sys
from pathlib import Path

import psycopg
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from nexo.modules.identity.validation import normalize_rif  # noqa: E402
from nexo.security import normalize_email, password_hash  # noqa: E402


def main():
    load_dotenv(ROOT / ".env")
    database_url = os.environ.get("DATABASE_URL", "").strip()
    if not database_url:
        raise RuntimeError("Define DATABASE_URL en el entorno o en .env.")
    email = normalize_email(os.environ.get("BOOTSTRAP_ADMIN_EMAIL", "glimongi@gmail.com"))
    company_rif = normalize_rif(os.environ.get("BOOTSTRAP_COMPANY_RIF", "J-503931205"))

    with psycopg.connect(database_url) as conn:
        company = conn.execute(
            "SELECT id, name FROM core.companies WHERE rif = %s AND active",
            (company_rif,),
        ).fetchone()
        if not company:
            raise RuntimeError("No existe la empresa indicada. Ejecuta primero scripts/migrate.py.")
        existing = conn.execute(
            "SELECT id FROM identity.users WHERE email = %s",
            (email,),
        ).fetchone()
        if existing:
            membership = conn.execute(
                """
                SELECT is_master FROM identity.user_companies
                WHERE company_id = %s AND user_id = %s
                """,
                (company["id"], existing["id"]),
            ).fetchone()
            if membership and membership["is_master"]:
                print(f"El administrador maestro de {company['name']} ya está configurado.")
                return
            raise RuntimeError("El correo ya existe sin privilegios maestros. No se modificó la cuenta.")

        password = getpass.getpass("Contraseña inicial del administrador (no se mostrará): ")
        confirmation = getpass.getpass("Confirma la contraseña: ")
        if not secrets.compare_digest(password, confirmation):
            raise RuntimeError("Las contraseñas no coinciden.")
        if len(password) < 10:
            raise RuntimeError("La contraseña debe tener al menos 10 caracteres.")
        if len(password) < 12:
            print("Aviso: se recomienda una contraseña de 12 caracteres o más.", file=sys.stderr)

        owner_role = conn.execute(
            """
            SELECT id FROM identity.roles
            WHERE company_id = %s AND name = 'Propietario' AND is_system
            """,
            (company["id"],),
        ).fetchone()
        if not owner_role:
            raise RuntimeError("No existe el rol maestro. Ejecuta primero scripts/migrate.py.")

        user = conn.execute(
            """
            INSERT INTO identity.users (email, display_name, password_hash)
            VALUES (%s, %s, %s)
            RETURNING id
            """,
            (email, "Administrador maestro", password_hash(password)),
        ).fetchone()
        conn.execute(
            """
            INSERT INTO identity.user_companies (company_id, user_id, is_master)
            VALUES (%s, %s, true)
            """,
            (company["id"], user["id"]),
        )
        conn.execute(
            """
            INSERT INTO identity.user_roles (company_id, user_id, role_id)
            VALUES (%s, %s, %s)
            """,
            (company["id"], user["id"], owner_role["id"]),
        )
        print(f"Administrador maestro creado para {company['name']} ({company_rif}).")
        print("La contraseña se guardó únicamente como hash scrypt.")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"Falló la inicialización del administrador: {error}", file=sys.stderr)
        raise
