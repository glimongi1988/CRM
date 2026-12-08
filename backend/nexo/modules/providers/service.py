from psycopg.errors import ForeignKeyViolation, UniqueViolation

from ...audit import record_event
from ...errors import ApiError
from .repository import get_provider, insert_provider, set_provider_status, update_provider
from ..identity.validation import normalize_rif, optional_text, parse_uuid, required_text, validate_phone_status


def validate_provider(data):
    phone = optional_text(data.get("phone"), "teléfono", 40)
    phone_status = validate_phone_status(phone, data.get("phone_status"))
    status = str(data.get("status", "active")).strip().lower()
    if status not in {"active", "inactive"}:
        raise ApiError(400, "invalid_status", "El proveedor debe estar activo o inactivo.")
    return {
        "name": required_text(data.get("name"), "nombre del proveedor", 160),
        "rif": normalize_rif(data.get("rif")),
        "address": required_text(data.get("address"), "dirección", 240),
        "city": required_text(data.get("city"), "ciudad", 100),
        "state": required_text(data.get("state"), "estado", 100),
        "assigned_salesperson_user_id": parse_uuid(data.get("assigned_salesperson_user_id"), "vendedor asignado"),
        "phone": phone,
        "phone_status": phone_status,
        "status": status,
        "notes": optional_text(data.get("notes"), "notas", 2000),
    }


def validate_assignee(conn, company_id, provider):
    user_id = provider["assigned_salesperson_user_id"]
    if user_id is None:
        return
    available = conn.execute(
        """
        SELECT 1
        FROM identity.user_companies AS membership
        JOIN identity.users AS user_account ON user_account.id = membership.user_id
        WHERE membership.company_id = %s
          AND membership.user_id = %s
          AND membership.active
          AND user_account.active
        """,
        (company_id, user_id),
    ).fetchone()
    if not available:
        raise ApiError(400, "invalid_assignee", "El vendedor asignado debe ser un usuario activo de esta empresa.")


def create_provider(conn, company_id, actor_id, data):
    provider = validate_provider(data)
    validate_assignee(conn, company_id, provider)
    try:
        provider_id = insert_provider(conn, company_id, actor_id, provider)
    except UniqueViolation as error:
        raise ApiError(409, "duplicate_rif", "Ya existe un proveedor con ese RIF en esta empresa.") from error
    except ForeignKeyViolation as error:
        raise ApiError(400, "invalid_assignee", "El vendedor asignado no pertenece a esta empresa o no está disponible.") from error
    record_event(
        conn,
        company_id,
        actor_id,
        "providers",
        "provider.create",
        "supplier",
        provider_id,
        after={key: str(value) if key == "assigned_salesperson_user_id" and value else value for key, value in provider.items()},
    )
    return provider_id


def edit_provider(conn, company_id, actor_id, provider_id, data):
    before_row = get_provider(conn, company_id, provider_id)
    if not before_row:
        raise ApiError(404, "provider_not_found", "No se encontró el proveedor solicitado en esta empresa.")
    before = {
        key: str(before_row[key]) if key == "assigned_salesperson_user_id" and before_row[key] else before_row[key]
        for key in ("name", "rif", "address", "city", "state", "assigned_salesperson_user_id", "phone", "phone_status", "status", "notes")
    }
    provider = validate_provider(data)
    validate_assignee(conn, company_id, provider)
    try:
        update_provider(conn, company_id, provider_id, provider)
    except UniqueViolation as error:
        raise ApiError(409, "duplicate_rif", "Ya existe un proveedor con ese RIF en esta empresa.") from error
    except ForeignKeyViolation as error:
        raise ApiError(400, "invalid_assignee", "El vendedor asignado no pertenece a esta empresa o no está disponible.") from error
    after = {
        key: str(value) if key == "assigned_salesperson_user_id" and value else value
        for key, value in provider.items()
    }
    record_event(conn, company_id, actor_id, "providers", "provider.update", "supplier", provider_id, before=before, after=after)


def change_provider_status(conn, company_id, actor_id, provider_id, status):
    if status not in {"active", "inactive"}:
        raise ApiError(400, "invalid_status", "El proveedor debe estar activo o inactivo.")
    before_row = get_provider(conn, company_id, provider_id)
    if not before_row:
        raise ApiError(404, "provider_not_found", "No se encontró el proveedor solicitado en esta empresa.")
    set_provider_status(conn, company_id, provider_id, status)
    record_event(
        conn,
        company_id,
        actor_id,
        "providers",
        "provider.activate" if status == "active" else "provider.deactivate",
        "supplier",
        provider_id,
        before={"status": before_row["status"]},
        after={"status": status},
    )
