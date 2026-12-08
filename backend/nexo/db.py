from contextlib import contextmanager

import psycopg
from flask import current_app
from psycopg.rows import dict_row


@contextmanager
def connection():
    with psycopg.connect(
        current_app.config["DATABASE_URL"],
        row_factory=dict_row,
    ) as conn:
        yield conn
