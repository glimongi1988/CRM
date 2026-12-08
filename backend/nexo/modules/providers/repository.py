def list_providers(conn, company_id, search="", status="all"):
    clauses = ["supplier.company_id = %s"]
    values = [company_id]
    if status in {"active", "inactive"}:
        clauses.append("supplier.status = %s")
        values.append(status)
    if search:
        clauses.append(
            """(
                supplier.name ILIKE %s OR supplier.rif ILIKE %s OR
                supplier.city ILIKE %s OR supplier.state ILIKE %s OR
                supplier.phone ILIKE %s OR COALESCE(user_account.display_name, '') ILIKE %s
            )"""
        )
        wildcard = f"%{search}%"
        values.extend([wildcard] * 6)
    where_clause = " AND ".join(clauses)
    return conn.execute(
        f"""
        SELECT supplier.id, supplier.name, supplier.rif, supplier.address, supplier.city,
               supplier.state, supplier.assigned_salesperson_user_id,
               user_account.display_name AS assigned_salesperson,
               supplier.phone, supplier.phone_status, supplier.status, supplier.notes,
               supplier.created_at, supplier.updated_at
        FROM providers.suppliers AS supplier
        LEFT JOIN identity.users AS user_account ON user_account.id = supplier.assigned_salesperson_user_id
        WHERE {where_clause}
        ORDER BY lower(supplier.name), supplier.id
        """,
        values,
    ).fetchall()


def list_assignees(conn, company_id):
    return conn.execute(
        """
        SELECT user_account.id, user_account.display_name, user_account.email
        FROM identity.user_companies AS membership
        JOIN identity.users AS user_account ON user_account.id = membership.user_id
        WHERE membership.company_id = %s AND membership.active AND user_account.active
        ORDER BY lower(user_account.display_name)
        """,
        (company_id,),
    ).fetchall()


def get_provider(conn, company_id, provider_id):
    return conn.execute(
        """
        SELECT supplier.id, supplier.name, supplier.rif, supplier.address, supplier.city,
               supplier.state, supplier.assigned_salesperson_user_id,
               user_account.display_name AS assigned_salesperson,
               supplier.phone, supplier.phone_status, supplier.status, supplier.notes,
               supplier.created_at, supplier.updated_at
        FROM providers.suppliers AS supplier
        LEFT JOIN identity.users AS user_account ON user_account.id = supplier.assigned_salesperson_user_id
        WHERE supplier.company_id = %s AND supplier.id = %s
        """,
        (company_id, provider_id),
    ).fetchone()


def insert_provider(conn, company_id, actor_id, provider):
    return conn.execute(
        """
        INSERT INTO providers.suppliers
            (company_id, name, rif, address, city, state, assigned_salesperson_user_id,
             phone, phone_status, status, notes, created_by_user_id)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING id
        """,
        (
            company_id,
            provider["name"],
            provider["rif"],
            provider["address"],
            provider["city"],
            provider["state"],
            provider["assigned_salesperson_user_id"],
            provider["phone"],
            provider["phone_status"],
            provider["status"],
            provider["notes"],
            actor_id,
        ),
    ).fetchone()["id"]


def update_provider(conn, company_id, provider_id, provider):
    conn.execute(
        """
        UPDATE providers.suppliers
        SET name = %s, rif = %s, address = %s, city = %s, state = %s,
            assigned_salesperson_user_id = %s, phone = %s, phone_status = %s,
            status = %s, notes = %s, updated_at = now()
        WHERE company_id = %s AND id = %s
        """,
        (
            provider["name"],
            provider["rif"],
            provider["address"],
            provider["city"],
            provider["state"],
            provider["assigned_salesperson_user_id"],
            provider["phone"],
            provider["phone_status"],
            provider["status"],
            provider["notes"],
            company_id,
            provider_id,
        ),
    )


def set_provider_status(conn, company_id, provider_id, status):
    conn.execute(
        """
        UPDATE providers.suppliers
        SET status = %s, updated_at = now()
        WHERE company_id = %s AND id = %s
        """,
        (status, company_id, provider_id),
    )
