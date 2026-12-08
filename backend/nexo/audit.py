import json

from psycopg.types.json import Jsonb


def record_event(conn, company_id, actor_id, module, action, resource_type, resource_id, before=None, after=None):
    conn.execute(
        """
        INSERT INTO audit.events
            (company_id, actor_user_id, module, action, resource_type, resource_id, before_data, after_data)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            company_id,
            actor_id,
            module,
            action,
            resource_type,
            resource_id,
            Jsonb(before) if before is not None else None,
            Jsonb(after) if after is not None else None,
        ),
    )
