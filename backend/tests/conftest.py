import psycopg
import pytest
from fakes import fake_embed

from app.load_content import load_content
from app.setup_db import set_up

# Always the local database, so tests can never touch the online one
LOCAL_DATABASE = "postgresql://budge:budge@localhost:5432/budge"


@pytest.fixture(autouse=True)
def no_tracing(monkeypatch):
    """Tests must never send traces, even when keys are set on this computer."""
    monkeypatch.delenv("LANGFUSE_PUBLIC_KEY", raising=False)


@pytest.fixture
def db():
    """A fresh copy of the tables in a separate schema, undone after each test."""
    with psycopg.connect(LOCAL_DATABASE, connect_timeout=3) as connection:
        connection.execute("CREATE SCHEMA test_run")
        connection.execute("SET LOCAL search_path TO test_run, public")
        set_up(connection)
        load_content(connection, fake_embed)
        yield connection
        connection.rollback()


@pytest.fixture
def new_game(db):
    """Start a game with the given order, or with no order."""
    release_id = db.execute(
        "INSERT INTO releases (git_sha, prompt_version) VALUES ('test', 'test') RETURNING id"
    ).fetchone()[0]

    def start(scenario_id, level="trainee"):
        return db.execute(
            "INSERT INTO games (scenario_id, release_id, level, model)"
            " VALUES (%s, %s, %s, 'fake') RETURNING id",
            [scenario_id, release_id, level],
        ).fetchone()[0]

    return start
