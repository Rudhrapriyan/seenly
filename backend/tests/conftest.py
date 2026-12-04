"""Tests run against a separate MySQL database, seenly_test_py, migrated with the dev seed.
Each test runs in one transaction that is rolled back (Spring's @Transactional test)."""
import pytest

from seenly import config

config.DB["database"] = "seenly_test_py"  # before anything connects
config.ENC_KEY = config.ENC_KEY or "ZGV2LW9ubHkta2V5LWRvLW5vdC11c2UtaW4tcHJvZCE="

from seenly import db, migrate  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def schema():
    migrate.migrate(seed=True)


@pytest.fixture(autouse=True)
def rollback(schema):
    c = db.conn()
    db._local.in_tx = True
    c.begin()
    try:
        yield
    finally:
        c.rollback()
        db._local.in_tx = False
