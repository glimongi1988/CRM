import csv
import io

from flask import Blueprint, Response, jsonify, request

from ...db import connection
from ...errors import ApiError
from ...security import current_auth, require_auth
from ...serialization import json_safe
from ..identity.validation import parse_uuid, request_payload
from .repository import get_provider, list_assignees, list_providers
from .service import change_provider_status, create_provider, edit_provider


providers_bp = Blueprint("providers", __name__, url_prefix="/api/providers")


@providers_bp.get("")
@require_auth("providers.directory.read")
def providers_list():
    auth = current_auth()
    search = request.args.get("search", "").strip()[:120]
    status = request.args.get("status", "all").strip().lower()
    if status not in {"all", "active", "inactive"}:
        raise ApiError(400, "invalid_status_filter", "El filtro de estado no es válido.")
    with connection() as conn:
        rows = list_providers(conn, auth["company_id"], search, status)
    return jsonify(json_safe({"providers": rows}))


@providers_bp.get("/assignees")
@require_auth("providers.directory.read")
def provider_assignees():
    auth = current_auth()
    with connection() as conn:
        rows = list_assignees(conn, auth["company_id"])
    return jsonify(json_safe({"users": rows}))


@providers_bp.get("/export.csv")
@require_auth("providers.directory.export")
def export_providers():
    auth = current_auth()
    with connection() as conn:
        rows = list_providers(conn, auth["company_id"])
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, delimiter=";")
    writer.writerow(["Nombre", "RIF", "Dirección", "Ciudad", "Estado", "Vendedor asignado", "Teléfono", "Estado del teléfono", "Estado del proveedor"])
    for row in rows:
        fields = [
            row["name"], row["rif"], row["address"], row["city"], row["state"],
            row["assigned_salesperson"] or "", row["phone"], row["phone_status"], row["status"],
        ]
        writer.writerow([("'" + value) if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")) else value for value in fields])
    response = Response("\ufeff" + buffer.getvalue(), content_type="text/csv; charset=utf-8")
    response.headers["Content-Disposition"] = 'attachment; filename="proveedores-limza.csv"'
    return response


@providers_bp.post("")
@require_auth("providers.directory.create")
def provider_create():
    auth = current_auth()
    payload = request_payload(request)
    with connection() as conn:
        provider_id = create_provider(conn, auth["company_id"], auth["user_id"], payload)
        provider = get_provider(conn, auth["company_id"], provider_id)
    return jsonify(json_safe(provider)), 201


@providers_bp.put("/<provider_id>")
@require_auth("providers.directory.update")
def provider_update(provider_id):
    auth = current_auth()
    parsed_id = parse_uuid(provider_id, "proveedor")
    payload = request_payload(request)
    with connection() as conn:
        edit_provider(conn, auth["company_id"], auth["user_id"], parsed_id, payload)
        provider = get_provider(conn, auth["company_id"], parsed_id)
    return jsonify(json_safe(provider))


@providers_bp.patch("/<provider_id>/status")
@require_auth("providers.directory.archive")
def provider_status(provider_id):
    auth = current_auth()
    parsed_id = parse_uuid(provider_id, "proveedor")
    payload = request_payload(request)
    with connection() as conn:
        change_provider_status(conn, auth["company_id"], auth["user_id"], parsed_id, payload.get("status"))
    return jsonify({"ok": True})
