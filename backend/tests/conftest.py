import psycopg
import pytest

from app.setup_db import set_up

# Always the local database, so tests can never touch the online one
LOCAL_DATABASE = "postgresql://budge:budge@localhost:5432/budge"


@pytest.fixture
def db():
    """A fresh copy of the tables in a separate schema, undone after each test."""
    with psycopg.connect(LOCAL_DATABASE, connect_timeout=3) as connection:
        connection.execute("CREATE SCHEMA test_run")
        connection.execute("SET LOCAL search_path TO test_run, public")
        set_up(connection)
        yield connection
        connection.rollback()
