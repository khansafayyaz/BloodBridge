"""Database integration fixtures: each test runs in a transaction that is rolled back afterwards."""
import contextlib
import json
import uuid

import psycopg
import pytest
from psycopg import sql
from psycopg.rows import dict_row

from tests.support.db import create_user


class Actor:
    """Switches the current transaction between roles exactly like PostgREST does (role + request.jwt.claims)."""

    def __init__(self, conn):
        self.conn = conn

    def anon(self):
        self._set("anon", {"role": "anon"})

    def user(self, user_id):
        self._set("authenticated", {"role": "authenticated", "sub": str(user_id)})

    def superuser(self):
        self.conn.execute("reset role")
        self.conn.execute("select set_config('request.jwt.claims', '', true), set_config('request.jwt.claim.sub', '', true)")

    def _set(self, role, claims):
        self.conn.execute("reset role")
        self.conn.execute(sql.SQL("set local role {}").format(sql.Identifier(role)))
        self.conn.execute("select set_config('request.jwt.claims', %s, true)", (json.dumps(claims),))
        self.conn.execute("select set_config('request.jwt.claim.sub', %s, true)", (claims.get("sub", ""),))


@pytest.fixture
def db(test_db, clean_backend):
    with test_db.connect(row_factory=dict_row) as conn:
        try:
            yield conn
        finally:
            conn.rollback()


@pytest.fixture
def actor(db):
    return Actor(db)


@pytest.fixture
def make_user(db, actor):
    def make(role="requester", **kwargs):
        actor.superuser()
        email = kwargs.pop("email", f"{role}.{uuid.uuid4().hex[:8]}@example.test")
        return create_user(db, email, kwargs.pop("password", "Test@12345"), role, **kwargs)
    return make


@pytest.fixture
def expect_error(db):
    """Assert that a statement fails with a given SQLSTATE, keeping the outer transaction usable (savepoint)."""
    @contextlib.contextmanager
    def check(*sqlstates):
        with pytest.raises(psycopg.Error) as info:
            with db.transaction():
                yield
        assert info.value.sqlstate in sqlstates, f"expected {sqlstates}, got {info.value.sqlstate}: {info.value}"
    return check


@pytest.fixture
def make_request(db, actor):
    def make(requester_id, **overrides):
        actor.superuser()
        row = {"requester_id": requester_id, "blood_group": "O+", "units": 1, "city": "Lahore",
               "hospital": "Synthetic Hospital", "needed_by": "2099-01-01", "urgency": "Normal",
               "contact": "+92 300 1234567"}
        row.update(overrides)
        cols = sql.SQL(", ").join(sql.Identifier(c) for c in row)
        vals = sql.SQL(", ").join(sql.Placeholder() for _ in row)
        return str(db.execute(sql.SQL("insert into public.blood_requests ({}) values ({}) returning id")
                              .format(cols, vals), list(row.values())).fetchone()["id"])
    return make
