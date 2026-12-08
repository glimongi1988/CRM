from datetime import datetime, timedelta, timezone

from flask import Blueprint, jsonify, request, session
from werkzeug.security import check_password_hash

from ...db import connection
from ...errors import ApiError
from ...security import current_auth, hash_token, issue_tokens, normalize_email, password_matches, require_auth
from ...serialization import json_safe
from ..identity.validation import normalize_rif


auth_bp = Blueprint("auth", __name__, url_prefix="/api")


def _session_response(auth):
    return {
        "user": {
            "id": auth["user_id"],
            "email": auth["email"],
            "name": auth["display_name"],
            "is_master": auth["is_master"],
        },
        "company": {
            "id": auth["company_id"],
            "name": auth["company_name"],
            "rif": auth["company_rif"],
            "primary_color": auth["primary_color"],
            "accent_color": auth["accent_color"],
            "logo_available": auth["logo_available"],
        },
        "permissions": auth["permissions"],
        "csrf_token": session.get("csrf_token", ""),
    }


@auth_bp.post("/auth/login")
def login():
    payload = request.get_json()
    if not isinstance(payload, dict):
        raise ApiError(400, "invalid_request", "El cuerpo de la solicitud debe ser un objeto JSON.")
    email = normalize_email(payload.get("email"))
    company_rif = normalize_rif(payload.get("company_rif"))
    password = payload.get("password")
    if not isinstance(password, str) or not password:
        raise ApiError(400, "invalid_credentials", "Correo o contraseña incorrectos.")

    with connection() as conn:
        user = conn.execute(
            """
            SELECT user_account.id, membership.company_id, user_account.email,
                   user_account.display_name, user_account.password_hash
            FROM identity.users AS user_account
            JOIN identity.user_companies AS membership ON membership.user_id = user_account.id
            JOIN core.companies AS company ON company.id = membership.company_id
            WHERE user_account.email = %s
              AND company.rif = %s
              AND user_account.active
              AND membership.active
              AND company.active
            LIMIT 1
            """,
            (email, company_rif),
        ).fetchone()
        if not user or not password_matches(password, user["password_hash"]):
            raise ApiError(401, "invalid_credentials", "Correo o contraseña incorrectos.")
        token, csrf_token = issue_tokens()
        expires_at = datetime.now(timezone.utc) + timedelta(hours=12)
        conn.execute(
            """
            INSERT INTO identity.sessions (token_hash, company_id, user_id, csrf_hash, expires_at)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (hash_token(token), user["company_id"], user["id"], hash_token(csrf_token), expires_at),
        )

    session.clear()
    session.permanent = True
    session["auth_token"] = token
    session["csrf_token"] = csrf_token
    auth = current_auth()
    return jsonify(json_safe(_session_response(auth)))


@auth_bp.get("/session")
def get_session():
    auth = current_auth()
    if not auth:
        return jsonify({"error": {"code": "unauthorized", "message": "Inicia sesión para continuar."}}), 401
    return jsonify(json_safe(_session_response(auth)))


@auth_bp.post("/auth/logout")
@require_auth()
def logout():
    token = session.get("auth_token")
    with connection() as conn:
        conn.execute(
            "UPDATE identity.sessions SET revoked_at = now() WHERE token_hash = %s AND revoked_at IS NULL",
            (hash_token(token),),
        )
    session.clear()
    return jsonify({"ok": True})
