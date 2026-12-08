import hashlib
import hmac
import re
import secrets
from functools import wraps

from flask import g, jsonify, request, session
from werkzeug.security import check_password_hash, generate_password_hash

from .db import connection
from .errors import ApiError


EMAIL_PATTERN = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,190}\.[^@\s]{2,}$")


def normalize_email(value):
    email = str(value or "").strip().lower()
    if len(email) > 254 or not EMAIL_PATTERN.fullmatch(email):
        raise ApiError(400, "invalid_email", "Indica un correo electrónico válido.")
    return email


def hash_token(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def password_hash(password):
    return generate_password_hash(password, method="scrypt")


def password_matches(password, encoded):
    return check_password_hash(encoded, password)


def issue_tokens():
    return secrets.token_urlsafe(36), secrets.token_urlsafe(32)


def _load_auth_context():
    token = session.get("auth_token")
    if not token:
        return None

    token_digest = hash_token(token)
    with connection() as conn:
        auth = conn.execute(
            """
            SELECT s.company_id, s.user_id, u.email, u.display_name,
                   membership.is_master, s.csrf_hash,
                   c.name AS company_name, c.rif AS company_rif,
                   c.primary_color, c.accent_color, (c.logo_data IS NOT NULL) AS logo_available
            FROM identity.sessions AS s
            JOIN identity.users AS u
              ON u.id = s.user_id
            JOIN identity.user_companies AS membership
              ON membership.company_id = s.company_id AND membership.user_id = s.user_id
            JOIN core.companies AS c ON c.id = s.company_id
            WHERE s.token_hash = %s
              AND s.expires_at > now()
              AND s.revoked_at IS NULL
              AND u.active
              AND membership.active
              AND c.active
            """,
            (token_digest,),
        ).fetchone()
        if not auth:
            session.clear()
            return None
        conn.execute(
            "UPDATE identity.sessions SET last_seen_at = now() WHERE token_hash = %s",
            (token_digest,),
        )
        if auth["is_master"]:
            permissions = conn.execute(
                "SELECT code FROM identity.permissions ORDER BY code"
            ).fetchall()
        else:
            permissions = conn.execute(
                """
                SELECT DISTINCT permission.code
                FROM identity.user_roles AS user_role
                JOIN identity.role_permissions AS role_permission
                  ON role_permission.company_id = user_role.company_id
                 AND role_permission.role_id = user_role.role_id
                JOIN identity.permissions AS permission
                  ON permission.id = role_permission.permission_id
                WHERE user_role.company_id = %s AND user_role.user_id = %s
                ORDER BY permission.code
                """,
                (auth["company_id"], auth["user_id"]),
            ).fetchall()

    auth["permissions"] = [row["code"] for row in permissions]
    return auth


def current_auth():
    if not hasattr(g, "nexo_auth"):
        g.nexo_auth = _load_auth_context()
    return g.nexo_auth


def require_auth(permission=None):
    def decorator(handler):
        @wraps(handler)
        def wrapped(*args, **kwargs):
            auth = current_auth()
            if not auth:
                return jsonify({"error": {"code": "unauthorized", "message": "Inicia sesión para continuar."}}), 401
            if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
                expected = session.get("csrf_token", "")
                supplied = request.headers.get("X-CSRF-Token", "")
                if (
                    not expected
                    or not hmac.compare_digest(expected, supplied)
                    or not hmac.compare_digest(hash_token(expected), auth["csrf_hash"])
                ):
                    return jsonify({"error": {"code": "csrf_failed", "message": "La solicitud expiró. Recarga la página e inténtalo nuevamente."}}), 403
            if permission and not auth["is_master"] and permission not in auth["permissions"]:
                return jsonify({"error": {"code": "forbidden", "message": "Tu rol no tiene permiso para esta acción."}}), 403
            return handler(*args, **kwargs)

        return wrapped

    return decorator


def require_permission_codes(codes):
    missing = [code for code in codes if code not in current_auth()["permissions"]]
    if missing:
        raise ApiError(400, "invalid_permissions", "La selección contiene permisos que no están disponibles.")
