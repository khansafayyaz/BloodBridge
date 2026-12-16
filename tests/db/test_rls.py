"""Row Level Security and authorisation decision-table tests (FR-02, NFR-03, NFR-05) on real PostgreSQL."""
import pytest

pytestmark = [pytest.mark.db, pytest.mark.security]


def visible_ids(db, table):
    return {str(r["id"]) for r in db.execute(f"select id from public.{table}").fetchall()}


@pytest.mark.parametrize("table", ["profiles", "blood_requests", "request_responses", "donation_history",
                                   "notifications", "contact_messages"])
def test_anon_cannot_read_tables(db, actor, expect_error, table):
    actor.anon()
    with expect_error("42501"):
        db.execute(f"select * from public.{table}")


def test_profile_visibility_decision_table(db, actor, make_user):
    """Own profile: visible. Other member: hidden. Admin: sees all."""
    donor = make_user("donor", blood_group="O+", city="Lahore", verified=True)
    requester = make_user("requester")
    admin = make_user("admin")
    actor.user(requester)
    assert visible_ids(db, "profiles") == {requester}
    actor.user(donor)
    assert visible_ids(db, "profiles") == {donor}
    actor.user(admin)
    assert {donor, requester, admin} <= visible_ids(db, "profiles")


def test_member_cannot_escalate_own_role(db, actor, make_user, expect_error):
    requester = make_user("requester")
    actor.user(requester)
    with expect_error("42501"):
        db.execute("update public.profiles set role = 'admin' where id = %s", (requester,))


def test_donor_cannot_self_verify(db, actor, make_user, expect_error):
    donor = make_user("donor", blood_group="A+", verified=False)
    actor.user(donor)
    with expect_error("42501"):
        db.execute("update public.profiles set verified = true where id = %s", (donor,))


def test_member_can_update_safe_own_fields(db, actor, make_user):
    requester = make_user("requester", city="Lahore")
    actor.user(requester)
    db.execute("update public.profiles set city = 'Karachi' where id = %s", (requester,))
    actor.superuser()
    assert db.execute("select city from public.profiles where id = %s", (requester,)).fetchone()["city"] == "Karachi"


def test_member_cannot_modify_other_profiles(db, actor, make_user):
    victim = make_user("donor", blood_group="B+", city="Lahore")
    attacker = make_user("requester")
    actor.user(attacker)
    result = db.execute("update public.profiles set city = 'Hacked' where id = %s", (victim,))
    assert result.rowcount == 0


def test_requests_visible_only_to_owner_and_admin(db, actor, make_user, make_request):
    owner = make_user("requester")
    other = make_user("requester")
    donor = make_user("donor", blood_group="O+", city="Lahore", verified=True)
    admin = make_user("admin")
    request_id = make_request(owner)
    for user, expected in [(owner, {request_id}), (other, set()), (donor, set()), (admin, {request_id})]:
        actor.user(user)
        assert visible_ids(db, "blood_requests") == expected


def test_donor_cannot_create_requests(db, actor, make_user, expect_error):
    donor = make_user("donor", blood_group="O+")
    actor.user(donor)
    with expect_error("42501"):
        db.execute("insert into public.blood_requests (requester_id, blood_group, units, city, hospital, needed_by, "
                   "urgency, contact) values (%s, 'O+', 1, 'Lahore', 'H', '2099-01-01', 'Normal', '1')", (donor,))


def test_donor_requests_rpc_hides_requester_contact(db, actor, make_user, make_request):
    """NFR-05: donors see matching requests through an RPC that omits contact and notes."""
    requester = make_user("requester")
    donor = make_user("donor", blood_group="O+", city="Lahore", verified=True)
    make_request(requester, note="private note")
    actor.user(donor)
    rows = db.execute("select * from public.get_donor_requests()").fetchall()
    assert len(rows) == 1
    assert "contact" not in rows[0] and "note" not in rows[0]


def test_unverified_donor_sees_no_requests(db, actor, make_user, make_request):
    requester = make_user("requester")
    donor = make_user("donor", blood_group="O+", city="Lahore", verified=False)
    make_request(requester)
    actor.user(donor)
    assert db.execute("select * from public.get_donor_requests()").fetchall() == []


def test_donor_contact_disclosed_only_after_response(db, actor, make_user, make_request):
    requester = make_user("requester")
    donor = make_user("donor", blood_group="O+", city="Lahore", verified=True, phone="+92 300 7654321")
    request_id = make_request(requester)
    actor.user(requester)
    assert db.execute("select * from public.get_request_donor_contacts(%s)", (request_id,)).fetchall() == []
    actor.user(donor)
    db.execute("select public.respond_to_request(%s)", (request_id,))
    actor.user(requester)
    contacts = db.execute("select * from public.get_request_donor_contacts(%s)", (request_id,)).fetchall()
    assert [c["donor_phone"] for c in contacts] == ["+92 300 7654321"]


def test_contacts_rpc_rejects_non_owner(db, actor, make_user, make_request, expect_error):
    requester = make_user("requester")
    other = make_user("requester")
    request_id = make_request(requester)
    actor.user(other)
    with expect_error("P0001"):
        db.execute("select * from public.get_request_donor_contacts(%s)", (request_id,))


def test_notifications_private_to_recipient(db, actor, make_user, make_request):
    requester = make_user("requester")
    donor = make_user("donor", blood_group="O+", city="Lahore", verified=True, availability=True)
    other = make_user("requester")
    make_request(requester)  # trigger notifies the matching donor
    actor.user(donor)
    assert len(db.execute("select * from public.notifications").fetchall()) == 1
    actor.user(other)
    assert db.execute("select * from public.notifications").fetchall() == []


def test_contact_messages_insertable_by_anon_readable_by_admin_only(db, actor, make_user):
    admin = make_user("admin")
    member = make_user("requester")
    actor.anon()
    db.execute("insert into public.contact_messages (name, email, subject, message) "
               "values ('Synthetic', 'a@example.test', 'Hello', 'A synthetic message body.')")
    actor.user(member)
    assert db.execute("select * from public.contact_messages").fetchall() == []
    actor.user(admin)
    assert len(db.execute("select * from public.contact_messages").fetchall()) == 1
