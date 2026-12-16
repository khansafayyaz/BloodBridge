"""Schema-level checks on a real PostgreSQL database."""
import pytest

pytestmark = [pytest.mark.db]

APP_TABLES = ["profiles", "blood_requests", "request_responses", "donation_history", "notifications",
              "contact_messages"]


def test_all_application_tables_exist(db):
    rows = db.execute("select tablename from pg_tables where schemaname = 'public'").fetchall()
    assert set(APP_TABLES) <= {r["tablename"] for r in rows}


@pytest.mark.security
@pytest.mark.parametrize("table", APP_TABLES)
def test_row_level_security_is_enabled(db, table):
    row = db.execute("select relrowsecurity from pg_class where oid = %s::regclass", (f"public.{table}",)).fetchone()
    assert row["relrowsecurity"] is True


@pytest.mark.security
def test_security_definer_functions_pin_search_path(db):
    """SECURITY DEFINER functions must set search_path to prevent object-shadowing attacks."""
    rows = db.execute(
        "select p.proname, p.proconfig from pg_proc p join pg_namespace n on n.oid = p.pronamespace "
        "where n.nspname = 'public' and p.prosecdef"
    ).fetchall()
    assert rows, "expected SECURITY DEFINER functions"
    unpinned = [r["proname"] for r in rows if not any(c.startswith("search_path=") for c in (r["proconfig"] or []))]
    assert unpinned == []


@pytest.mark.regression
@pytest.mark.xfail(strict=True, reason="DEF-05 open: create type is not guarded")
def test_def05_schema_is_idempotent(db, test_db):
    """DEF-05: applying the database setup a second time must not fail (re-runnable setup)."""
    db.execute(test_db.schema_sql(db))
