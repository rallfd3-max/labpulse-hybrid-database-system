"""Real, isolated databases. Never truncate the demo or user database."""

import os
import subprocess
import sys
from uuid import uuid4
from pathlib import Path
import pytest
import psycopg
from dotenv import load_dotenv

backend_dir = Path(__file__).resolve().parents[2]
root = backend_dir.parent
load_dotenv(root / ".env")
name = "labpulse_test_" + uuid4().hex[:12]
password = os.environ.get("POSTGRES_PASSWORD", "local-labpulse-only")
host = os.environ.get("TEST_DB_HOST", "localhost")
connection = f"postgresql://labpulse:{password}@{host}:5432/postgres"
with psycopg.connect(connection, autocommit=True) as conn:
    conn.execute(f"CREATE DATABASE {name}")
os.environ["DATABASE_URL"] = (
    f"postgresql+psycopg://labpulse:{password}@{host}:5432/{name}"
)
os.environ["MONGO_URL"] = os.environ.get("TEST_MONGO_URL", "mongodb://localhost:27017")
os.environ["MONGO_DATABASE"] = name
os.environ["REDIS_URL"] = os.environ.get("TEST_REDIS_URL", "redis://localhost:6379/15")
os.environ["JWT_SECRET"] = "isolated-test-secret-at-least-thirty-two-characters"
os.environ["SIMULATOR_API_KEY"] = "isolated-simulator-test-key"
os.environ["DEMO_PASSWORD"] = "Isolated-Test-Password!"
subprocess.run(
    [sys.executable, "-m", "alembic", "upgrade", "head"],
    cwd=backend_dir,
    check=True,
)


@pytest.fixture(scope="session", autouse=True)
def isolated_databases():
    from app.seed import seed
    from app.db import mongo, cache, engine

    cache.flushdb()
    seed(0)
    yield
    engine.dispose()
    mongo.client.drop_database(name)
    cache.flushdb()
    assert name.startswith("labpulse_test_")
    with psycopg.connect(connection, autocommit=True) as conn:
        conn.execute(f"DROP DATABASE {name} WITH (FORCE)")
