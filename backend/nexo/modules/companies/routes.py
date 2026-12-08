import base64
import binascii
import re
from datetime import datetime, timedelta, timezone

from flask import Blueprint, Response, g, jsonify, request, session
from psycopg.errors import UniqueViolation

from ...audit import record_event
from ...db import connection
from ...errors import ApiError
from ...security import current_auth, hash_token, issue_tokens, require_auth
from ...serialization import json_safe
from ..identity.validation import normalize_rif, parse_uuid, request_payload, required_text
from ..auth.routes import _session_response


companies_bp = Blueprint("companies", __name__, url_prefix="/api")
COLOR_PATTERN = re.compile(r"^#[0-9A-Fa-f]{6}$")
LOGO_MIME_TYPES = {"image/png", "image/jpeg", "image/webp", "image/gif"}


def decode_logo(payload):
    encoded = payload.get("logo_data")
    mime_type = payload.get("logo_mime_type")
    if not encoded and not mime_type:
        return None, None
    if not isinstance(encoded, str) or mime_type not in LOGO_MIME_TYPES:
        raise ApiError(400, "invalid_logo", "El logo debe ser PNG, JPG, WEBP o GIF.")
    try:
        image_data = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError) as error:
        raise ApiError(400, "invalid_logo", "El archivo del logo no tiene un formato Base64 válido.") from error
    if not image_data or len(image_data) > 256 * 1024:
        raise ApiError(400, "invalid_logo_size", "El logo debe pesar como máximo 256 KB.")
    return image_data, mime_type


@companies_bp.get("/companies")
@require_auth()
def list_companies():
    auth = current_auth()
    with connection() as conn:
        rows = conn.execute(
            """
            SELECT company.id, company.name, company.rif, company.primary_color,
                   company.accent_color, (company.logo_data IS NOT NULL) AS logo_available,
                   membership.is_master
            FROM identity.user_companies AS membership
            JOIN core.companies AS company ON company.id = membership.company_id
            WHERE membership.user_id = %s AND membership.active AND company.active
            ORDER BY lower(company.name)
            """,
            (auth["user_id"],),
        ).fetchall()
    return jsonify(json_safe({"companies": rows, "active_company_id": auth["company_id"]}))


@companies_bp.post("/companies")
@require_auth()
def create_company():
    auth = current_auth()
    if not auth["is_master"]:
        raise ApiError(403, "master_required", "Solo el administrador maestro puede crear empresas.")
    payload = request_payload(request)
    name = required_text(payload.get("name"), "nombre de la empresa", 120)
    rif = normalize_rif(payload.get("rif"))
    primary = str(payload.get("primary_color") or "#3C4A91").upper()
    accent = str(payload.get("accent_color") or "#087C72").upper()
    currency = str(payload.get("base_currency") or "VES").upper()
    if not COLOR_PATTERN.fullmatch(primary) or not COLOR_PATTERN.fullmatch(accent):
        raise ApiError(400, "invalid_color", "Usa colores hexadecimales con el formato #RRGGBB.")
    if currency not in {"USD", "VES"}:
        raise ApiError(400, "invalid_currency", "La moneda base debe ser USD o VES.")
    logo_data, logo_mime = decode_logo(payload)

    try:
        with connection() as conn:
            company = conn.execute(
                """
                INSERT INTO core.companies
                    (name, rif, base_currency, primary_color, accent_color, logo_data, logo_mime_type)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                RETURNING id, name, rif, primary_color, accent_color,
                          (logo_data IS NOT NULL) AS logo_available
                """,
                (name, rif, currency, primary, accent, logo_data, logo_mime if logo_data else None),
            ).fetchone()
            role = conn.execute(
                """
                INSERT INTO identity.roles (company_id, name, description, is_system)
                VALUES (%s, 'Propietario', 'Acceso total a todos los módulos y funciones.', true)
                RETURNING id
                """,
                (company["id"],),
            ).fetchone()
            conn.execute(
                """
                INSERT INTO identity.role_permissions (company_id, role_id, permission_id)
                SELECT %s, %s, id FROM identity.permissions
                """,
                (company["id"], role["id"]),
            )
            conn.execute(
                """
                INSERT INTO identity.user_companies (company_id, user_id, is_master)
                VALUES (%s, %s, true)
                """,
                (company["id"], auth["user_id"]),
            )
            conn.execute(
                """
                INSERT INTO identity.user_roles (company_id, user_id, role_id)
                VALUES (%s, %s, %s)
                """,
                (company["id"], auth["user_id"], role["id"]),
            )
            record_event(
                conn,
                company["id"],
                auth["user_id"],
                "companies",
                "company.create",
                "company",
                company["id"],
                after={"name": name, "rif": rif},
            )
    except UniqueViolation as error:
        raise ApiError(409, "duplicate_company", "Ya existe una empresa con ese nombre o RIF.") from error
    return jsonify(json_safe(company)), 201


@companies_bp.patch("/companies/branding")
@require_auth()
def update_company_branding():
    auth = current_auth()
    if not auth["is_master"]:
        raise ApiError(403, "master_required", "Solo el administrador maestro puede modificar la identidad de la empresa.")
    payload = request_payload(request)
    primary = str(payload.get("primary_color") or auth["primary_color"]).upper()
    accent = str(payload.get("accent_color") or auth["accent_color"]).upper()
    if not COLOR_PATTERN.fullmatch(primary) or not COLOR_PATTERN.fullmatch(accent):
        raise ApiError(400, "invalid_color", "Usa colores hexadecimales con el formato #RRGGBB.")
    remove_logo = payload.get("remove_logo", False)
    if not isinstance(remove_logo, bool):
        raise ApiError(400, "invalid_logo_action", "La acción del logo no es válida.")
    logo_data, logo_mime = decode_logo(payload)
    if remove_logo and logo_data:
        raise ApiError(400, "invalid_logo_action", "No se puede subir y eliminar el logo en la misma operación.")

    with connection() as conn:
        if remove_logo:
            row = conn.execute(
                """
                UPDATE core.companies
                SET primary_color = %s, accent_color = %s, logo_data = NULL,
                    logo_mime_type = NULL
                WHERE id = %s
                RETURNING id, name, rif, primary_color, accent_color,
                          (logo_data IS NOT NULL) AS logo_available
                """,
                (primary, accent, auth["company_id"]),
            ).fetchone()
        elif logo_data:
            row = conn.execute(
                """
                UPDATE core.companies
                SET primary_color = %s, accent_color = %s, logo_data = %s,
                    logo_mime_type = %s
                WHERE id = %s
                RETURNING id, name, rif, primary_color, accent_color,
                          (logo_data IS NOT NULL) AS logo_available
                """,
                (primary, accent, logo_data, logo_mime, auth["company_id"]),
            ).fetchone()
        else:
            row = conn.execute(
                """
                UPDATE core.companies
                SET primary_color = %s, accent_color = %s
                WHERE id = %s
                RETURNING id, name, rif, primary_color, accent_color,
                          (logo_data IS NOT NULL) AS logo_available
                """,
                (primary, accent, auth["company_id"]),
            ).fetchone()
        record_event(
            conn,
            auth["company_id"],
            auth["user_id"],
            "companies",
            "company.branding.update",
            "company",
            auth["company_id"],
            before={"primary_color": auth["primary_color"], "accent_color": auth["accent_color"]},
            after={"primary_color": primary, "accent_color": accent, "logo_available": row["logo_available"]},
        )
    return jsonify(json_safe(row))


@companies_bp.get("/companies/<company_id>/logo")
@require_auth()
def get_company_logo(company_id):
    auth = current_auth()
    parsed_id = parse_uuid(company_id, "empresa")
    with connection() as conn:
        logo = conn.execute(
            """
            SELECT company.logo_data, company.logo_mime_type
            FROM core.companies AS company
            JOIN identity.user_companies AS membership ON membership.company_id = company.id
            WHERE company.id = %s
              AND membership.user_id = %s
              AND membership.active
              AND company.active
            """,
            (parsed_id, auth["user_id"]),
        ).fetchone()
    if not logo or not logo["logo_data"]:
        raise ApiError(404, "logo_not_found", "No se encontró el logo de esa empresa.")
    response = Response(logo["logo_data"], mimetype=logo["logo_mime_type"])
    response.headers["Cache-Control"] = "private, max-age=300"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@companies_bp.post("/session/company")
@require_auth()
def switch_company():
    auth = current_auth()
    payload = request_payload(request)
    rif = normalize_rif(payload.get("rif"))
    with connection() as conn:
        company = conn.execute(
            """
            SELECT company.id, company.name, company.rif
            FROM identity.user_companies AS membership
            JOIN core.companies AS company ON company.id = membership.company_id
            WHERE membership.user_id = %s
              AND membership.active
              AND company.active
              AND company.rif = %s
            """,
            (auth["user_id"], rif),
        ).fetchone()
        if not company:
            raise ApiError(403, "company_access_denied", "Tu cuenta no tiene acceso a esa empresa.")
        token, csrf_token = issue_tokens()
        old_token_hash = hash_token(session.get("auth_token", ""))
        changed = conn.execute(
            """
            UPDATE identity.sessions
            SET token_hash = %s, company_id = %s, csrf_hash = %s,
                expires_at = %s, last_seen_at = now()
            WHERE token_hash = %s AND revoked_at IS NULL
            RETURNING token_hash
            """,
            (
                hash_token(token),
                company["id"],
                hash_token(csrf_token),
                datetime.now(timezone.utc) + timedelta(hours=12),
                old_token_hash,
            ),
        ).fetchone()
        if not changed:
            raise ApiError(401, "session_expired", "La sesión expiró. Inicia sesión nuevamente.")

    session.clear()
    session.permanent = True
    session["auth_token"] = token
    session["csrf_token"] = csrf_token
    if hasattr(g, "nexo_auth"):
        del g.nexo_auth
    return jsonify(json_safe(_session_response(current_auth())))
