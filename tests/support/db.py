"""Isolated PostgreSQL database for tests.

Uses BLOODBRIDGE_TEST_DATABASE_URL (must point to a local server, e.g. a CI service container) or starts a private
PostgreSQL with the `pgserver` package. Every test session gets a brand-new, uniquely named database that is dropped
afterwards. The production Supabase database is never used.
"""
import hashlib
import json
import os
import secrets
import uuid
from pathlib import Path
from urllib.parse import urlparse, urlunparse

import psycopg
from psycopg import sql

from .safety import LOCAL_HOSTS, ROOT, UnsafeBackendError

SUPABASE_DIR = ROOT / "supabase"
SCHEMA_FILE = SUPABASE_DIR / "schema.sql"
MIGRATIONS_DIR = SUPABASE_DIR / "migrations"
SHIM_FILE = Path(__file__).parent / "sql" / "supabase_shim.sql"
PGCRYPTO_STATEMENT = "create extension if not exists pgcrypto;"
PASSWORD_ITERATIONS = 1000  # test-only emulation; real Supabase Auth uses bcrypt


def hash_password(password: str) -> str:
    salt = secrets.token_hex(8)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), PASSWORD_ITERATIONS).hex()
    return f"pbkdf2${PASSWORD_ITERATIONS}${salt}${digest}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, iterations, salt, digest = (stored or "").split("$")
    except ValueError:
        return False
    candidate = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), int(iterations)).hex()
    return secrets.compare_digest(candidate, digest)


def migration_files():
    return sorted(MIGRATIONS_DIR.glob("*.sql")) if MIGRATIONS_DIR.exists() else []


def _with_database(url: str, dbname: str) -> str:
    parts = urlparse(url)
    return urlunparse(parts._replace(path="/" + dbname))


class TestDatabase:
    """Owns a PostgreSQL server (optional) and one throw-away database."""

    def __init__(self):
        self._server = None
        self.admin_url = None
        self.url = None
        self.dbname = f"bloodbridge_test_{uuid.uuid4().hex[:10]}"
        self.pgcrypto_available = None

    # ---- lifecycle -------------------------------------------------------------------------------------------
    def start(self):
        external = os.environ.get("BLOODBRIDGE_TEST_DATABASE_URL")
        if external:
            host = (urlparse(external).hostname or "").lower()
            if host not in LOCAL_HOSTS:
                raise UnsafeBackendError(f"BLOODBRIDGE_TEST_DATABASE_URL must be local, got {host!r}")
            self.admin_url = external
        else:
            import pgserver  # imported lazily: only needed without an external server

            data_dir = Path(os.environ.get("BLOODBRIDGE_PGDATA", ROOT / ".cache" / "pgdata"))
            data_dir.mkdir(parents=True, exist_ok=True)
            self._server = pgserver.get_server(str(data_dir), cleanup_mode="stop")
            self.admin_url = self._server.get_uri()
        with psycopg.connect(self.admin_url, autocommit=True) as conn:
            conn.execute(sql.SQL("create database {}").format(sql.Identifier(self.dbname)))
        self.url = _with_database(self.admin_url, self.dbname)
        return self

    def stop(self):
        if self.admin_url:
            try:
                with psycopg.connect(self.admin_url, autocommit=True) as conn:
                    conn.execute(sql.SQL("drop database if exists {} with (force)").format(sql.Identifier(self.dbname)))
            except psycopg.Error:
                pass
        if self._server is not None:
            self._server.cleanup()

    def connect(self, **kwargs):
        return psycopg.connect(self.url, **kwargs)

    # ---- schema ----------------------------------------------------------------------------------------------
    def _pgcrypto(self, conn) -> bool:
        if self.pgcrypto_available is None:
            self.pgcrypto_available = bool(
                conn.execute("select 1 from pg_available_extensions where name = 'pgcrypto'").fetchone()
            )
        return self.pgcrypto_available

    def schema_sql(self, conn, path: Path = SCHEMA_FILE) -> str:
        """Return a schema file's SQL, adapted only where this server lacks the pgcrypto contrib extension.

        pgcrypto is used by the schema solely for gen_random_uuid(), which is built into PostgreSQL >= 13.
        """
        text = path.read_text(encoding="utf-8")
        if not self._pgcrypto(conn) and PGCRYPTO_STATEMENT in text:
            text = text.replace(PGCRYPTO_STATEMENT, "-- pgcrypto unavailable on this test server (gen_random_uuid is core)")
        return text

    def apply_all(self, include_migrations=True):
        with self.connect(autocommit=True) as conn:
            conn.execute(SHIM_FILE.read_text(encoding="utf-8"))
            conn.execute(self.schema_sql(conn))
            if include_migrations:
                for path in migration_files():
                    conn.execute(self.schema_sql(conn, path))

    # ---- data helpers ----------------------------------------------------------------------------------------
    def truncate_all(self):
        with self.connect(autocommit=True) as conn:
            tables = [r[0] for r in conn.execute(
                "select format('%I.%I', schemaname, tablename) from pg_tables "
                "where schemaname = 'public' or (schemaname = 'auth' and tablename = 'users')"
            ).fetchall()]
            keep = {"public.app_settings"}
            targets = [t for t in tables if t not in keep]
            if targets:
                conn.execute("truncate " + ", ".join(targets) + " cascade")
            if "public.app_settings" in tables:
                conn.execute("update public.app_settings set value = '56' where key = 'donation_interval_days'")


def create_user(conn, email, password="Test@12345", role="requester", *, full_name=None, verified=None,
                availability=None, **meta):
    """Insert an auth user (the schema trigger creates the profile) and adjust profile fields as an administrator.

    `conn` must be a superuser connection (outside RLS). Returns the user id (str).
    """
    metadata = {"full_name": full_name or email.split("@")[0].replace(".", " ").title(),
                "role": "donor" if role == "donor" else "requester", **meta}
    row = conn.execute(
        "insert into auth.users (email, encrypted_password, email_confirmed_at, raw_user_meta_data) "
        "values (%s, %s, now(), %s::jsonb) returning id",
        (email, hash_password(password), json.dumps(metadata)),
    ).fetchone()
    user_id = row["id"] if isinstance(row, dict) else row[0]
    updates = {}
    if role == "admin":
        updates["role"] = "admin"
    if verified is not None:
        updates["verified"] = verified
    if availability is not None:
        updates["availability"] = availability
    if updates:
        assignments = sql.SQL(", ").join(
            sql.SQL("{} = {}").format(sql.Identifier(k), sql.Placeholder()) for k in updates
        )
        conn.execute(sql.SQL("update public.profiles set {} where id = %s").format(assignments),
                     (*updates.values(), user_id))
    return str(user_id)
