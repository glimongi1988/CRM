import re
from uuid import UUID

from ...errors import ApiError


def request_payload(request):
    if not request.is_json:
        raise ApiError(400, "json_required", "Envía los datos en formato JSON.")
    payload = request.get_json()
    if not isinstance(payload, dict):
        raise ApiError(400, "invalid_request", "El cuerpo de la solicitud debe ser un objeto JSON.")
    return payload


def required_text(value, label, maximum):
    result = str(value or "").strip()
    if not result:
        raise ApiError(400, "required_field", f"El campo {label} es obligatorio.")
    if len(result) > maximum:
        raise ApiError(400, "field_too_long", f"El campo {label} supera el máximo de {maximum} caracteres.")
    return result


def optional_text(value, label, maximum):
    result = str(value or "").strip()
    if len(result) > maximum:
        raise ApiError(400, "field_too_long", f"El campo {label} supera el máximo de {maximum} caracteres.")
    return result


def parse_uuid(value, label):
    if value in (None, ""):
        return None
    try:
        return UUID(str(value))
    except (TypeError, ValueError, AttributeError) as error:
        raise ApiError(400, "invalid_identifier", f"El identificador de {label} no es válido.") from error


def valid_role_ids(value):
    if not isinstance(value, list):
        raise ApiError(400, "invalid_roles", "Selecciona uno o más roles de acceso.")
    identifiers = [parse_uuid(item, "rol") for item in value]
    if not identifiers:
        raise ApiError(400, "invalid_roles", "Selecciona al menos un rol de acceso.")
    if len(set(identifiers)) != len(identifiers):
        raise ApiError(400, "invalid_roles", "No repitas un rol en la selección.")
    return identifiers


def password_value(value, minimum=12):
    if not isinstance(value, str) or len(value) < minimum:
        raise ApiError(400, "weak_password", f"La contraseña debe tener al menos {minimum} caracteres.")
    if len(value) > 1024:
        raise ApiError(400, "weak_password", "La contraseña excede el tamaño permitido.")
    return value


def normalize_rif(value):
    compact = re.sub(r"[\s.-]", "", str(value or "").upper())
    if not re.fullmatch(r"[JGVE]\d{9}", compact):
        raise ApiError(400, "invalid_rif", "El RIF debe incluir una letra válida y nueve dígitos.")
    return f"{compact[0]}-{compact[1:]}"


def validate_phone_status(phone, value):
    status = str(value or "inactive").strip().lower()
    if status not in {"active", "inactive"}:
        raise ApiError(400, "invalid_phone_status", "El teléfono debe marcarse como activo o inactivo.")
    if status == "active" and not phone:
        raise ApiError(400, "phone_required", "Indica un teléfono para marcarlo como activo.")
    return status
