from flask import Blueprint, jsonify, request

from ...db import connection
from ...errors import ApiError
from ...security import current_auth, require_auth
from ...serialization import json_safe
from .service import create_role, create_user, list_permissions, list_roles, list_users, set_user_active, update_role
from .validation import parse_uuid, request_payload


identity_bp = Blueprint("identity", __name__, url_prefix="/api")


@identity_bp.get("/access")
@require_auth("identity.access.read")
def access_overview():
    auth = current_auth()
    with connection() as conn:
        result = {
            "permissions": list_permissions(conn),
            "roles": list_roles(conn, auth["company_id"]),
            "users": list_users(conn, auth["company_id"]),
        }
    return jsonify(json_safe(result))


@identity_bp.post("/roles")
@require_auth("identity.roles.create")
def add_role():
    auth = current_auth()
    payload = request_payload(request)
    with connection() as conn:
        allowed = None if auth["is_master"] else set(auth["permissions"])
        role_id = create_role(conn, auth["company_id"], auth["user_id"], payload, allowed)
    return jsonify({"id": str(role_id)}), 201


@identity_bp.put("/roles/<role_id>")
@require_auth("identity.roles.update")
def edit_role(role_id):
    auth = current_auth()
    parsed_id = parse_uuid(role_id, "rol")
    payload = request_payload(request)
    with connection() as conn:
        allowed = None if auth["is_master"] else set(auth["permissions"])
        update_role(conn, auth["company_id"], auth["user_id"], parsed_id, payload, allowed)
    return jsonify({"ok": True})


@identity_bp.post("/users")
@require_auth("identity.users.create")
def add_user():
    auth = current_auth()
    payload = request_payload(request)
    with connection() as conn:
        allowed = None if auth["is_master"] else set(auth["permissions"])
        user_id = create_user(conn, auth["company_id"], auth["user_id"], payload, auth["is_master"], allowed)
    return jsonify({"id": str(user_id)}), 201


@identity_bp.patch("/users/<user_id>/active")
@require_auth("identity.users.update")
def change_user_status(user_id):
    auth = current_auth()
    parsed_id = parse_uuid(user_id, "usuario")
    payload = request_payload(request)
    active = payload.get("active")
    if not isinstance(active, bool):
        raise ApiError(400, "invalid_status", "El estado debe ser activo o inactivo.")
    with connection() as conn:
        set_user_active(conn, auth["company_id"], auth["user_id"], parsed_id, active)
    return jsonify({"ok": True})
