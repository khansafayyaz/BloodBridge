"""Proposal requirements implemented in migration 20261216110000 (FR-04, FR-07, FR-15, FR-16, FR-17)."""
import datetime as dt

import pytest

pytestmark = [pytest.mark.db]


def db_today(db):
    """The database's current_date (the interval rule is evaluated in the database's time zone)."""
    return db.execute("select current_date as d").fetchone()["d"]


def add_donation(db, actor, donor, days_ago):
    actor.superuser()
    db.execute("insert into public.donation_history (donor_id, donation_date, facility) "
               "values (%s, current_date - %s::int, 'Synthetic')", (donor, days_ago))


def directory_ids(db, actor, requester):
    actor.user(requester)
    return {str(r["id"]) for r in db.execute("select id from public.get_donor_directory()").fetchall()}


def donor(make_user, **kw):
    kw.setdefault("blood_group", "O+")
    kw.setdefault("city", "Lahore")
    return make_user("donor", verified=True, availability=True, **kw)


# ---- FR-07: donation interval (boundary value analysis from the proposal: 55 excluded, 56 and 57 pass) -------
@pytest.mark.parametrize("days_ago,listed", [(55, False), (56, True), (57, True)])
def test_fr07_directory_applies_donation_interval(db, actor, make_user, days_ago, listed):
    requester = make_user("requester")
    d = donor(make_user)
    add_donation(db, actor, d, days_ago)
    assert (d in directory_ids(db, actor, requester)) is listed


def test_fr07_first_time_donor_passes_interval_filter(db, actor, make_user):
    requester = make_user("requester")
    d = donor(make_user)
    assert d in directory_ids(db, actor, requester)


def test_fr07_interval_is_configurable_by_admin(db, actor, make_user, expect_error):
    requester, admin = make_user("requester"), make_user("admin")
    d = donor(make_user)
    add_donation(db, actor, d, 30)
    assert d not in directory_ids(db, actor, requester)
    actor.user(requester)
    result = db.execute("update public.app_settings set value = '28' where key = 'donation_interval_days'")
    assert result.rowcount == 0
    actor.user(admin)
    db.execute("update public.app_settings set value = '28' where key = 'donation_interval_days'")
    assert d in directory_ids(db, actor, requester)


@pytest.mark.parametrize("value", ["0", "366", "\"56\""])
def test_fr07_interval_setting_rejects_invalid_values(db, actor, make_user, expect_error, value):
    admin = make_user("admin")
    actor.user(admin)
    with expect_error("42501", "23514"):
        db.execute("update public.app_settings set value = %s::jsonb where key = 'donation_interval_days'", (value,))


def test_fr07_donor_within_interval_cannot_respond(db, actor, make_user, make_request, expect_error):
    requester = make_user("requester")
    d = donor(make_user)
    request_id = make_request(requester)
    add_donation(db, actor, d, 10)
    actor.user(d)
    assert db.execute("select * from public.get_donor_requests()").fetchall() == []
    with expect_error("P0001"):
        db.execute("select public.respond_to_request(%s)", (request_id,))


def test_fr07_matching_notification_skips_recent_donor(db, actor, make_user, make_request):
    requester = make_user("requester")
    recent, eligible = donor(make_user), donor(make_user)
    add_donation(db, actor, recent, 5)
    make_request(requester)
    actor.superuser()
    notified = {str(r["user_id"]) for r in db.execute("select user_id from public.notifications").fetchall()}
    assert eligible in notified and recent not in notified


def test_fr07_donor_can_read_own_interval_status(db, actor, make_user):
    d = donor(make_user)
    add_donation(db, actor, d, 20)
    actor.user(d)
    status = db.execute("select * from public.my_donation_status()").fetchone()
    assert status["interval_days"] == 56 and status["within_interval"] is True
    assert status["next_eligible_date"] == db_today(db) + dt.timedelta(days=36)


def test_fr07_last_donation_dates_not_exposed_to_other_members(db, actor, make_user, expect_error):
    requester = make_user("requester")
    d = donor(make_user)
    actor.user(requester)
    with expect_error("42501"):
        db.execute("select public.within_donation_interval(%s)", (d,))


# ---- FR-04: duplicate donor contact numbers (equivalence partitioning of phone formats) -----------------------
@pytest.mark.parametrize("first,second,duplicate", [
    ("0300-0000001", "+92 300 0000001", True),
    ("+92 300 0000001", "923000000001", True),
    ("0300 0000001", "0300-0000002", False),
], ids=["local-vs-international", "spaces-vs-digits", "different-numbers"])
def test_fr04_duplicate_donor_phone(db, make_user, expect_error, first, second, duplicate):
    donor(make_user, phone=first)
    if duplicate:
        with expect_error("23505"):
            donor(make_user, phone=second)
    else:
        donor(make_user, phone=second)


def test_fr04_requesters_may_share_numbers(db, make_user):
    make_user("requester", phone="0300-0000001")
    make_user("requester", phone="+92 300 0000001")


# ---- FR-16: consent recorded --------------------------------------------------------------------------------
def test_fr16_consent_timestamp_recorded_at_registration(db, actor, make_user):
    with_consent = make_user("donor", blood_group="A+", consent=True)
    without = make_user("requester")
    actor.superuser()
    rows = {str(r["id"]): r["consent_at"] for r in
            db.execute("select id, consent_at from public.profiles where id = any(%s::uuid[])",
                       ([with_consent, without],)).fetchall()}
    assert rows[with_consent] is not None and rows[without] is None


# ---- FR-17 / FR-15: deactivation ----------------------------------------------------------------------------
def test_fr17_donor_can_deactivate_own_profile(db, actor, make_user):
    requester = make_user("requester")
    d = donor(make_user)
    actor.user(d)
    db.execute("update public.profiles set is_active = false where id = %s", (d,))
    assert d not in directory_ids(db, actor, requester)


def test_fr15_admin_disables_account_and_member_cannot_reenable(db, actor, make_user, make_request, expect_error):
    requester, admin = make_user("requester"), make_user("admin")
    d = donor(make_user)
    actor.user(admin)
    db.execute("update public.profiles set account_disabled = true where id = %s", (d,))
    assert d not in directory_ids(db, actor, requester)
    actor.user(d)
    with expect_error("42501"):
        db.execute("update public.profiles set account_disabled = false where id = %s", (d,))


def test_fr15_disabled_requester_cannot_create_requests(db, actor, make_user, expect_error):
    requester, admin = make_user("requester"), make_user("admin")
    actor.user(admin)
    db.execute("update public.profiles set account_disabled = true where id = %s", (requester,))
    actor.user(requester)
    with expect_error("42501"):
        db.execute("insert into public.blood_requests (requester_id, blood_group, units, city, hospital, needed_by, "
                   "urgency, contact) values (%s, 'O+', 1, 'Lahore', 'H', '2099-01-01', 'Normal', '1')", (requester,))
