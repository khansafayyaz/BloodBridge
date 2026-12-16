"""HTTP API tests corresponding to the planned Postman cases TC07-TC13 (previously NOT RUN).

They exercise the same endpoints supabase-js calls from the browser. Locally they run against the test gateway
(real PostgreSQL + RLS, emulated Auth); in CI they also run against the official Supabase stack.
"""
import datetime as dt

import pytest

pytestmark = [pytest.mark.api]
PASSWORD = "Test@12345"


def future(days=3):
    return (dt.date.today() + dt.timedelta(days=days)).isoformat()


def request_row(requester_id, **overrides):
    row = {"requester_id": requester_id, "blood_group": "O+", "units": 2, "city": "Lahore", "area": "Gulberg",
           "hospital": "Synthetic General Hospital", "needed_by": future(), "urgency": "Urgent",
           "contact": "+92 300 1234567", "note": "Synthetic test record", "public_visible": True}
    row.update(overrides)
    return row


def test_tc07_signup_creates_user_and_profile(api, unique_email):
    """TC07 (FR-03, IMP-09): signup with valid data returns a session and the trigger creates the donor profile."""
    email = unique_email("donor")
    response = api.anon().sign_up(email, PASSWORD, {"full_name": "Synthetic Donor", "role": "donor",
                                                     "blood_group": "A+", "city": "Lahore", "age": 30})
    assert response.status_code == 200, response.text
    user = api.anon().as_user(email, PASSWORD)
    profiles = user.select("profiles").json()
    assert len(profiles) == 1
    assert profiles[0]["role"] == "donor" and profiles[0]["blood_group"] == "A+"
    assert profiles[0]["verified"] is False


def test_tc07_signup_cannot_self_assign_admin(api, unique_email):
    """TC07 negative (FR-02): role metadata 'admin' is downgraded to requester by the signup trigger."""
    email = unique_email("attacker")
    assert api.anon().sign_up(email, PASSWORD, {"full_name": "Would Be Admin", "role": "admin"}).status_code == 200
    profile = api.anon().as_user(email, PASSWORD).select("profiles").json()[0]
    assert profile["role"] == "requester"


def test_tc08_login_with_valid_credentials_returns_token(api, unique_email):
    """TC08 (FR-01): valid credentials -> 200 with an access token for the user."""
    email = unique_email("req")
    api.create_user(email, PASSWORD)
    response = api.anon().sign_in(email, PASSWORD)
    assert response.status_code == 200
    body = response.json()
    assert body["access_token"] and body["user"]["email"] == email


@pytest.mark.parametrize("password", ["WrongPassword123", "", "test@12345"], ids=["wrong", "empty", "case"])
def test_tc09_login_with_invalid_credentials_is_rejected(api, unique_email, password):
    """TC09 (FR-01): wrong/empty/wrong-case password -> 400 with a generic error message."""
    email = unique_email("req")
    api.create_user(email, PASSWORD)
    response = api.anon().sign_in(email, password)
    assert response.status_code == 400
    body = response.json()
    message = body.get("msg") or body.get("error_description") or body.get("message") or ""
    assert "invalid" in message.lower()


def test_tc09_login_unknown_user_gets_same_generic_error(api, unique_email):
    """TC09 (FR-01 acceptance): unknown e-mail yields the same generic error as a wrong password."""
    known = unique_email("known")
    api.create_user(known, PASSWORD)
    unknown = api.anon().sign_in(unique_email("nobody"), PASSWORD)
    wrong = api.anon().sign_in(known, "WrongPassword123")
    assert unknown.status_code == wrong.status_code == 400
    assert unknown.json() == wrong.json()


def test_tc10_requester_creates_blood_request(api, unique_email):
    """TC10 (FR-05): a requester can create a request; it is saved with status pending."""
    email = unique_email("req")
    user_id = api.create_user(email, PASSWORD, city="Lahore")
    client = api.anon().as_user(email, PASSWORD)
    response = client.insert("blood_requests", request_row(user_id))
    assert response.status_code == 201, response.text
    assert response.json()[0]["status"] == "pending"


def test_tc10_request_for_another_user_is_rejected(api, unique_email):
    """TC10 negative (FR-02): a requester cannot create a request on behalf of another account."""
    victim = api.create_user(unique_email("victim"), PASSWORD)
    email = unique_email("req")
    api.create_user(email, PASSWORD)
    response = api.anon().as_user(email, PASSWORD).insert("blood_requests", request_row(victim))
    assert response.status_code in (401, 403), response.text


def test_tc11_requester_lists_only_own_requests(api, unique_email):
    """TC11 (FR-02, NFR-05): GET blood_requests returns the caller's own rows only."""
    a_email, b_email = unique_email("a"), unique_email("b")
    a_id = api.create_user(a_email, PASSWORD)
    b_id = api.create_user(b_email, PASSWORD)
    a = api.anon().as_user(a_email, PASSWORD)
    b = api.anon().as_user(b_email, PASSWORD)
    assert a.insert("blood_requests", request_row(a_id)).status_code == 201
    assert b.insert("blood_requests", request_row(b_id, blood_group="B+")).status_code == 201
    rows = a.select("blood_requests", "select=*&order=created_at.desc").json()
    assert [r["requester_id"] for r in rows] == [a_id]


def test_tc12_donor_search_returns_reviewed_donors_without_contacts(api, unique_email):
    """TC12 (FR-06, NFR-05): directory RPC lists reviewed donors and never exposes phone numbers."""
    api.create_user(unique_email("d1"), PASSWORD, "donor", blood_group="O+", city="Lahore", phone="+92 300 1111111",
                    verified=True, availability=True)
    api.create_user(unique_email("d2"), PASSWORD, "donor", blood_group="O+", city="Lahore", verified=False)
    email = unique_email("req")
    api.create_user(email, PASSWORD)
    response = api.anon().as_user(email, PASSWORD).rpc("get_donor_directory")
    assert response.status_code == 200
    rows = response.json()
    assert len(rows) == 1
    assert "phone" not in rows[0] and "email" not in rows[0]


def test_tc13_unauthenticated_access_to_protected_data_is_denied(api, unique_email):
    """TC13 (NFR-03): without a user token, protected tables return an error or no rows."""
    email = unique_email("req")
    user_id = api.create_user(email, PASSWORD)
    created = api.anon().as_user(email, PASSWORD).insert("blood_requests", request_row(user_id, public_visible=False))
    assert created.status_code == 201
    anon = api.anon()
    for table in ["profiles", "blood_requests", "request_responses", "donation_history", "notifications"]:
        response = anon.select(table)
        assert response.status_code in (401, 403) or response.json() == [], f"{table}: {response.text}"


def test_tc13_anonymous_directory_rpc_requires_authentication(api):
    """TC13 (FR-06): the donor directory RPC refuses anonymous callers."""
    response = api.anon().rpc("get_donor_directory")
    assert response.status_code >= 400
