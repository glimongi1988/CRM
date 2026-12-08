from uuid import uuid4

from psycopg.errors import UniqueViolation

from ...audit import record_event
from ...errors import ApiError
from ...security import normalize_email, password_hash
from .validation import optional_text, password_value, required_text, valid_role_ids


def list_permissions(conn):
    return conn.execute(
        """
        SELECT code, module, submodule, action, label
        FROM identity.permissions
        ORDER BY module, submodule, action
        """
    ).fetchall()


def list_roles(conn, company_id):
    return conn.execute(
        """
        SELECT role.id, role.name, role.description, role.is_system, role.active,
               COALESCE(array_agg(permission.code) FILTER (WHERE permission.code IS NOT NULL), '{}') AS permission_codes
        FROM identity.roles AS role
        LEFT JOIN identity.role_permissions AS role_permission
          ON role_permission.company_id = role.company_id AND role_permission.role_id = role.id
        LEFT JOIN identity.permissions AS permission ON permission.id = role_permission.permission_id
        WHERE role.company_id = %s
        GROUP BY role.company_id, role.id
        ORDER BY role.is_system DESC, role.name
        """,
        (company_id,),
    ).fetchall()


def list_users(conn, company_id):
    return conn.execute(
        """
        SELECT user_account.id, user_account.email, user_account.display_name,
               user_account.active AS account_active,
               membership.active, membership.is_master,
               COALESCE(array_agg(role.name) FILTER (WHERE role.name IS NOT NULL), '{}') AS roles
        FROM identity.user_companies AS membership
        JOIN identity.users AS user_account ON user_account.id = membership.user_id
        LEFT JOIN identity.user_roles AS user_role
          ON user_role.company_id = membership.company_id AND user_role.user_id = membership.user_id
        LEFT JOIN identity.roles AS role
          ON role.company_id = user_role.company_id AND role.id = user_role.role_id
        WHERE membership.company_id = %s
        GROUP BY user_account.id, membership.company_id, membership.active, membership.is_master
        ORDER BY membership.is_master DESC, user_account.display_name
        """,
        (company_id,),
    ).fetchall()


def create_role(conn, company_id, actor_id, data, allowed_permission_codes=None):
    name = required_text(data.get("name"), "nombre del rol", 80)
    description = optional_text(data.get("description"), "descripción", 240)
    codes = data.get("permission_codes", [])
    if not isinstance(codes, list) or any(not isinstance(code, str) for code in codes):
        raise ApiError(400, "invalid_permissions", "La selección de permisos no es válida.")
    if len(codes) != len(set(codes)):
        raise ApiError(400, "invalid_permissions", "No repitas permisos en un mismo rol.")
    valid_codes = {row["code"] for row in list_permissions(conn)}
    if not set(codes).issubset(valid_codes):
        raise ApiError(400, "invalid_permissions", "La selección contiene permisos no disponibles.")
    if allowed_permission_codes is not None and not set(codes).issubset(allowed_permission_codes):
        raise ApiError(403, "permission_escalation", "No puedes conceder permisos que tu propio acceso no incluye.")

    role_id = uuid4()
    try:
        conn.execute(
            """
            INSERT INTO identity.roles (id, company_id, name, description)
            VALUES (%s, %s, %s, %s)
            """,
            (role_id, company_id, name, description),
        )
    except UniqueViolation as error:
        raise ApiError(409, "duplicate_role", "Ya existe un rol con ese nombre en esta empresa.") from error

    if codes:
        conn.execute(
            """
            INSERT INTO identity.role_permissions (company_id, role_id, permission_id)
            SELECT %s, %s, permission.id
            FROM identity.permissions AS permission
            WHERE permission.code = ANY(%s)
            """,
            (company_id, role_id, codes),
        )
    record_event(conn, company_id, actor_id, "identity", "role.create", "role", role_id, after={"name": name, "permission_codes": codes})
    return role_id


def update_role(conn, company_id, actor_id, role_id, data, allowed_permission_codes=None):
    name = required_text(data.get("name"), "nombre del rol", 80)
    description = optional_text(data.get("description"), "descripción", 240)
    codes = data.get("permission_codes", [])
    if not isinstance(codes, list) or any(not isinstance(code, str) for code in codes):
        raise ApiError(400, "invalid_permissions", "La selección de permisos no es válida.")
    if len(codes) != len(set(codes)):
        raise ApiError(400, "invalid_permissions", "No repitas permisos en un mismo rol.")
    valid_codes = {row["code"] for row in list_permissions(conn)}
    if not set(codes).issubset(valid_codes):
        raise ApiError(400, "invalid_permissions", "La selección contiene permisos no disponibles.")
    if allowed_permission_codes is not None and not set(codes).issubset(allowed_permission_codes):
        raise ApiError(403, "permission_escalation", "No puedes conceder permisos que tu propio acceso no incluye.")

    role = conn.execute(
        "SELECT id, name, description, is_system FROM identity.roles WHERE company_id = %s AND id = %s",
        (company_id, role_id),
    ).fetchone()
    if not role:
        raise ApiError(404, "role_not_found", "No se encontró el rol solicitado.")
    if role["is_system"]:
        raise ApiError(403, "system_role", "El rol principal del sistema no se puede modificar.")

    before = {"name": role["name"], "description": role["description"]}
    try:
        conn.execute(
            "UPDATE identity.roles SET name = %s, description = %s WHERE company_id = %s AND id = %s",
            (name, description, company_id, role_id),
        )
    except UniqueViolation as error:
        raise ApiError(409, "duplicate_role", "Ya existe un rol con ese nombre en esta empresa.") from error
    conn.execute(
        "DELETE FROM identity.role_permissions WHERE company_id = %s AND role_id = %s",
        (company_id, role_id),
    )
    if codes:
        conn.execute(
            """
            INSERT INTO identity.role_permissions (company_id, role_id, permission_id)
            SELECT %s, %s, permission.id
            FROM identity.permissions AS permission
            WHERE permission.code = ANY(%s)
            """,
            (company_id, role_id, codes),
        )
    record_event(
        conn,
        company_id,
        actor_id,
        "identity",
        "role.update",
        "role",
        role_id,
        before=before,
        after={"name": name, "description": description, "permission_codes": codes},
    )


def create_user(conn, company_id, actor_id, data, is_master=False, allowed_permission_codes=None):
    name = required_text(data.get("name"), "nombre", 120)
    email = normalize_email(data.get("email"))
    password = password_value(data.get("password"))
    role_ids = valid_role_ids(data.get("role_ids"))
    roles = conn.execute(
        "SELECT id, is_system FROM identity.roles WHERE company_id = %s AND active AND id = ANY(%s)",
        (company_id, role_ids),
    ).fetchall()
    if len(roles) != len(role_ids):
        raise ApiError(400, "invalid_roles", "Uno o más roles no pertenecen a esta empresa o están inactivos.")
    if not is_master and any(role["is_system"] for role in roles):
        raise ApiError(403, "system_role_assignment", "Solo el administrador maestro puede asignar el rol Propietario.")
    if allowed_permission_codes is not None:
        requested_permissions = conn.execute(
            """
            SELECT DISTINCT permission.code
            FROM identity.role_permissions AS role_permission
            JOIN identity.permissions AS permission ON permission.id = role_permission.permission_id
            WHERE role_permission.company_id = %s AND role_permission.role_id = ANY(%s)
            """,
            (company_id, role_ids),
        ).fetchall()
        if not {row["code"] for row in requested_permissions}.issubset(allowed_permission_codes):
            raise ApiError(403, "permission_escalation", "No puedes asignar permisos que tu propio acceso no incluye.")
    if conn.execute("SELECT 1 FROM identity.users WHERE email = %s", (email,)).fetchone():
        raise ApiError(409, "duplicate_email", "Ese correo ya tiene una cuenta. Para reutilizarlo hace falta un flujo de invitación.")

    user_id = uuid4()
    try:
        conn.execute(
            """
            INSERT INTO identity.users (id, email, display_name, password_hash)
            VALUES (%s, %s, %s, %s)
            """,
            (user_id, email, name, password_hash(password)),
        )
    except UniqueViolation as error:
        raise ApiError(409, "duplicate_email", "Ese correo ya tiene una cuenta.") from error
    conn.execute(
        "INSERT INTO identity.user_companies (company_id, user_id) VALUES (%s, %s)",
        (company_id, user_id),
    )
    conn.executemany(
        "INSERT INTO identity.user_roles (company_id, user_id, role_id) VALUES (%s, %s, %s)",
        [(company_id, user_id, role_id) for role_id in role_ids],
    )
    record_event(
        conn,
        company_id,
        actor_id,
        "identity",
        "user.create",
        "user",
        user_id,
        after={"email": email, "display_name": name, "role_ids": [str(role_id) for role_id in role_ids]},
    )
    return user_id


def set_user_active(conn, company_id, actor_id, user_id, active):
    membership = conn.execute(
        """
        SELECT membership.is_master, user_account.display_name
        FROM identity.user_companies AS membership
        JOIN identity.users AS user_account ON user_account.id = membership.user_id
        WHERE membership.company_id = %s AND membership.user_id = %s
        """,
        (company_id, user_id),
    ).fetchone()
    if not membership:
        raise ApiError(404, "user_not_found", "No se encontró el usuario solicitado en esta empresa.")
    if membership["is_master"]:
        raise ApiError(403, "master_user", "El usuario maestro no se puede desactivar.")
    if user_id == actor_id and not active:
        raise ApiError(403, "self_deactivation", "No puedes desactivar tu propio acceso.")
    conn.execute(
        "UPDATE identity.user_companies SET active = %s WHERE company_id = %s AND user_id = %s",
        (active, company_id, user_id),
    )
    record_event(
        conn,
        company_id,
        actor_id,
        "identity",
        "user.activate" if active else "user.deactivate",
        "user",
        user_id,
        after={"active": active},
    )
