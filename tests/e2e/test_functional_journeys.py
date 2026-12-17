"""System (end-to-end) tests of complete user journeys per role, against the mocked Supabase backend.

Requirement IDs refer to docs/qa/REQUIREMENTS_TRACEABILITY_MATRIX.csv.
"""
import datetime as dt

import pytest
from selenium.webdriver.common.by import By

from tests.e2e.helpers import fill_request_form, new_user, sign_in
from tests.support.pages import HomePage, click, wait

pytestmark = [pytest.mark.e2e]


def insert_request(admin_sql, requester_id, **overrides):
    row = {"blood_group": "O+", "units": 2, "city": "Lahore", "hospital": "Synthetic General Hospital",
           "needed_by": dt.date.today() + dt.timedelta(days=3), "urgency": "Urgent", "contact": "+92 300 5550100",
           "status": "pending", "target_donor_id": None, "public_visible": False}
    row.update(overrides)
    cols = ", ".join(row)
    marks = ", ".join(["%s"] * len(row))
    return str(admin_sql.execute(f"insert into public.blood_requests (requester_id, {cols}) values (%s, {marks}) "
                                 "returning id", (requester_id, *row.values())).fetchone()[0])


def content(driver):
    return driver.find_element(By.ID, "app-content")


def press(driver, selector):
    element = wait(driver).until(lambda d: d.find_element(By.CSS_SELECTOR, selector))
    click(driver, element)


def test_requester_creates_request_and_sees_it_pending(driver, base_url, admin_sql):
    """FR-05 / TC10 (UI): a requester submits a valid request; it appears in My requests as Pending."""
    address, user_id = new_user(admin_sql, "requester", city="Lahore")
    app = sign_in(driver, base_url, address)
    app.go("create")
    form = fill_request_form(driver, blood_group="AB-", units="3", hospital="Synthetic Heart Institute")
    click(driver, form.find_element(By.CSS_SELECTOR, "button[type=submit]"))
    app.wait_toast("submitted")
    assert app.page_name() == "My requests"
    text = content(driver).text
    assert "Synthetic Heart Institute" in text and "Pending" in text
    row = admin_sql.execute("select blood_group, units, status from public.blood_requests where requester_id = %s",
                            (user_id,)).fetchone()
    assert row == ("AB-", 3, "pending")


def test_donor_responds_and_requester_sees_contact(driver, base_url, admin_sql):
    """FR-06/FR-14/NFR-05: donor responds to a matching request; only then does the requester see the donor's phone."""
    requester, requester_id = new_user(admin_sql, "requester", city="Lahore")
    donor, _ = new_user(admin_sql, "donor", blood_group="O+", city="Lahore", verified=True, availability=True,
                        full_name="Responding Donor", phone="+92 300 5559999")
    insert_request(admin_sql, requester_id, hospital="Synthetic Trauma Centre")
    app = sign_in(driver, base_url, requester)
    app.go("myrequests")
    assert "+92 300 5559999" not in content(driver).text
    app.logout()
    app = sign_in(driver, base_url, donor)
    app.go("requests")
    press(driver, "[data-accept]")
    app.wait_toast("response has been sent")
    assert "Responded" in content(driver).text
    app.logout()
    app = sign_in(driver, base_url, requester)
    app.go("myrequests")
    text = content(driver).text
    assert "Donor responded: Responding Donor" in text and "+92 300 5559999" in text and "Contacted" in text


def test_direct_request_marks_donor_as_requested(driver, base_url, admin_sql):
    """IMP-06 / DEF-09: sending a direct request shows 'Request sent' for that donor and notifies them."""
    requester, _ = new_user(admin_sql, "requester", city="Lahore")
    _, donor_id = new_user(admin_sql, "donor", blood_group="B+", city="Lahore", verified=True, availability=True,
                           full_name="Directory Donor")
    app = sign_in(driver, base_url, requester)
    app.go("find")
    press(driver, f'[data-contact="{donor_id}"]')
    app.wait_toast("Connection request sent")
    card = wait(driver).until(lambda d: [c for c in d.find_elements(By.CSS_SELECTOR, "#donor-results .request-card")
                                         if "Directory Donor" in c.text])[0]
    assert "Request sent" in card.text
    notes = admin_sql.execute("select count(*) from public.notifications where user_id = %s", (donor_id,)).fetchone()[0]
    assert notes == 1


def test_admin_verifies_donor_from_queue(driver, base_url, admin_sql):
    """IMP-08: an admin reviews a donor from the verification queue; the donor becomes searchable."""
    admin, _ = new_user(admin_sql, "admin")
    _, donor_id = new_user(admin_sql, "donor", blood_group="A+", verified=False, full_name="Queued Donor")
    app = sign_in(driver, base_url, admin)
    assert "Queued Donor" in content(driver).text
    press(driver, f'[data-verify="{donor_id}"]')
    app.wait_toast("Donor profile reviewed")
    assert admin_sql.execute("select verified from public.profiles where id = %s", (donor_id,)).fetchone()[0] is True
    assert "No donor profiles waiting for review" in content(driver).text


@pytest.mark.parametrize("status,actions", [
    ("pending", ["Contacted", "Fulfilled", "Cancel"]),
    ("contacted", ["Fulfilled", "Cancel"]),
    ("fulfilled", []),
    ("cancelled", []),
])
def test_admin_request_actions_follow_state_model(driver, base_url, admin_sql, status, actions):
    """FR-10 / state transition testing (UI): only valid next states are offered for each status."""
    admin, _ = new_user(admin_sql, "admin")
    _, requester_id = new_user(admin_sql, "requester")
    request_id = insert_request(admin_sql, requester_id, status=status)
    app = sign_in(driver, base_url, admin)
    app.go("requests")
    wait(driver).until(lambda d: d.find_elements(By.CSS_SELECTOR, "#admin-request-table tbody tr"))
    buttons = [b.text.strip() for b in driver.find_elements(By.CSS_SELECTOR, f'[data-set-status="{request_id}"]')]
    assert buttons == actions
    if not actions:
        assert "Closed" in driver.find_element(By.ID, "admin-request-table").text


def test_admin_moves_request_through_valid_transitions(driver, base_url, admin_sql):
    """FR-10: pending -> contacted -> fulfilled via the UI, after which the request is closed."""
    admin, _ = new_user(admin_sql, "admin")
    _, requester_id = new_user(admin_sql, "requester")
    request_id = insert_request(admin_sql, requester_id)
    app = sign_in(driver, base_url, admin)
    app.go("requests")
    for target, remaining in [("contacted", ["Fulfilled", "Cancel"]), ("fulfilled", [])]:
        press(driver, f'[data-set-status="{request_id}"][data-status="{target}"]')
        # Wait for the re-rendered table (not for a toast, which may still be showing from the previous step).
        wait(driver).until(lambda d, expected=remaining: [
            b.text.strip() for b in d.find_elements(By.CSS_SELECTOR, f'[data-set-status="{request_id}"]')] == expected)
        status = admin_sql.execute("select status::text from public.blood_requests where id = %s",
                                   (request_id,)).fetchone()[0]
        assert status == target
    assert "Closed" in driver.find_element(By.ID, "admin-request-table").text


def test_requester_closes_own_request(driver, base_url, admin_sql):
    """FR-10: a requester can mark an open request fulfilled; the action buttons then disappear."""
    requester, requester_id = new_user(admin_sql, "requester")
    request_id = insert_request(admin_sql, requester_id)
    app = sign_in(driver, base_url, requester)
    app.go("myrequests")
    press(driver, f'[data-fulfill="{request_id}"]')
    app.wait_toast("Request status updated")
    assert driver.find_elements(By.CSS_SELECTOR, f'[data-fulfill="{request_id}"]') == []
    assert "Fulfilled" in content(driver).text


def test_donor_availability_toggle_persists(driver, base_url, admin_sql):
    """FR-12: the donor availability switch updates the profile."""
    donor, donor_id = new_user(admin_sql, "donor", blood_group="O-", verified=True, availability=False)
    app = sign_in(driver, base_url, donor)
    toggle = wait(driver).until(lambda d: d.find_element(By.ID, "availability-toggle"))
    assert not toggle.is_selected()
    click(driver, toggle)
    app.wait_toast("Availability updated")
    assert admin_sql.execute("select availability from public.profiles where id = %s", (donor_id,)).fetchone()[0]


def test_donor_records_donation_history(driver, base_url, admin_sql):
    """IMP-04: a donor adds a confirmed donation; it appears in the history table."""
    donor, donor_id = new_user(admin_sql, "donor", blood_group="A+", verified=True)
    app = sign_in(driver, base_url, donor)
    app.go("history")
    press(driver, "[data-add-donation]")
    form = wait(driver).until(lambda d: d.find_element(By.ID, "donation-form"))
    driver.execute_script("arguments[0].value = arguments[1]", form.find_element(By.NAME, "date"),
                          (dt.date.today() - dt.timedelta(days=90)).isoformat())
    form.find_element(By.NAME, "facility").send_keys("Synthetic Blood Bank")
    click(driver, form.find_element(By.CSS_SELECTOR, "button"))
    app.wait_toast("Donation record saved")
    assert "Synthetic Blood Bank" in content(driver).text
    count = admin_sql.execute("select count(*) from public.donation_history where donor_id = %s", (donor_id,)).fetchone()[0]
    assert count == 1


def test_donation_date_cannot_be_in_the_future(driver, base_url, admin_sql):
    """BVA: the donation date input's maximum is today (tomorrow is invalid)."""
    donor, _ = new_user(admin_sql, "donor", blood_group="A+", verified=True)
    app = sign_in(driver, base_url, donor)
    app.go("history")
    press(driver, "[data-add-donation]")
    date = wait(driver).until(lambda d: d.find_element(By.CSS_SELECTOR, "#donation-form [name=date]"))
    today = driver.execute_script("const d = new Date(); d.setMinutes(d.getMinutes() - d.getTimezoneOffset());"
                                  "return d.toISOString().slice(0, 10)")
    assert date.get_attribute("max") == today
    tomorrow = (dt.date.fromisoformat(today) + dt.timedelta(days=1)).isoformat()
    driver.execute_script("arguments[0].value = arguments[1]", date, tomorrow)
    assert driver.execute_script("return arguments[0].validity.rangeOverflow", date) is True


def test_notifications_can_be_marked_read(driver, base_url, admin_sql):
    """IMP-03: a member reads a notification and marks it as read; the unread badge disappears."""
    requester, user_id = new_user(admin_sql, "requester")
    admin_sql.execute("insert into public.notifications (user_id, title, message) values (%s, 'Synthetic notice', "
                      "'Synthetic message')", (user_id,))
    app = sign_in(driver, base_url, requester)
    assert driver.find_element(By.ID, "notification-count").text == "1"
    app.go("notifications")
    press(driver, "[data-read]")
    wait(driver).until(lambda d: "Read" in content(d).text and not d.find_elements(By.CSS_SELECTOR, "[data-read]"))
    assert not driver.find_element(By.ID, "notification-count").is_displayed()


def test_session_persists_across_reload_and_logout_clears_it(driver, base_url, admin_sql):
    """IMP-02: a signed-in session survives a page reload; logging out returns to the public site."""
    requester, _ = new_user(admin_sql, "requester", full_name="Persistent User")
    sign_in(driver, base_url, requester)
    driver.refresh()
    wait(driver).until(lambda d: d.find_element(By.ID, "app-view").is_displayed())
    assert driver.find_element(By.ID, "user-name").text == "Persistent User"
    click(driver, driver.find_element(By.ID, "logout"))
    wait(driver).until(lambda d: d.find_element(By.ID, "public-view").is_displayed())
    driver.refresh()
    HomePage(driver, base_url).wait_ready()
    assert not driver.find_element(By.ID, "app-view").is_displayed()


def test_forgot_password_shows_neutral_confirmation(driver, base_url):
    """IMP-01 / TC05: requesting a recovery e-mail shows the same neutral message for any address."""
    auth = HomePage(driver, base_url).open().wait_ready().open_login()
    auth.switch("forgot")
    form = wait(driver).until(lambda d: d.find_element(By.ID, "forgot-form"))
    form.find_element(By.NAME, "email").send_keys("someone@example.test")
    click(driver, form.find_element(By.TAG_NAME, "button"))
    assert "If this email is registered" in auth.wait_error()


def test_password_reset_requires_matching_passwords(driver, base_url):
    """IMP-01 negative: the reset form rejects mismatched passwords before calling Supabase."""
    driver.get(base_url + "#type=recovery")
    form = wait(driver).until(lambda d: d.find_element(By.ID, "reset-form"))
    form.find_element(By.NAME, "password").send_keys("NewPassw0rd!")
    form.find_element(By.NAME, "confirm").send_keys("Different0rd!")
    click(driver, form.find_element(By.TAG_NAME, "button"))
    assert wait(driver).until(lambda d: d.find_element(By.ID, "auth-error").text) == "Passwords do not match."


@pytest.mark.security
def test_admin_csv_export_neutralises_formulas(driver, base_url, admin_sql):
    """DEF-12 / FR-13 end to end: a hospital name starting with '=' is exported as text."""
    admin, _ = new_user(admin_sql, "admin")
    _, requester_id = new_user(admin_sql, "requester")
    insert_request(admin_sql, requester_id, hospital='=HYPERLINK("http://example.test","x")')
    app = sign_in(driver, base_url, admin)
    app.go("analytics")
    driver.execute_script("""
      window.__csv = null;
      const original = URL.createObjectURL;
      URL.createObjectURL = blob => { blob.text().then(t => { window.__csv = t; }); return original(blob); };
      HTMLAnchorElement.prototype.click = function () {};
    """)
    press(driver, "[data-export-report]")
    csv = wait(driver).until(lambda d: d.execute_script("return window.__csv"))
    assert "\"'=HYPERLINK(\"\"http://example.test\"\",\"\"x\"\")\"" in csv
    assert csv.splitlines()[0].startswith('"Request ID","Blood group"')
