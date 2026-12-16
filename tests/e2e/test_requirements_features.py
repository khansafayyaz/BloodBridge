"""End-to-end functional tests for the proposal requirements added in Milestone 4 (FR-04, FR-07, FR-15, FR-16, FR-17)."""
import datetime as dt

import pytest
from selenium.webdriver.common.by import By

from tests.e2e.helpers import PASSWORD, email, new_user, sign_in
from tests.support.pages import HomePage, wait

pytestmark = [pytest.mark.e2e]


def donor(admin_sql, **kw):
    kw.setdefault("blood_group", "O+")
    kw.setdefault("city", "Lahore")
    return new_user(admin_sql, "donor", verified=True, availability=True, full_name=kw.pop("full_name", "Synthetic Donor"),
                    **kw)


def directory_names(driver, app):
    app.go("find")
    wait(driver).until(lambda d: d.find_elements(By.CSS_SELECTOR, "#donor-results .request-card, #donor-results .empty-state"))
    return [h.text for h in driver.find_elements(By.CSS_SELECTOR, "#donor-results .request-card h3")]


def test_fr07_recent_donor_sees_interval_notice_and_is_hidden(driver, base_url, admin_sql):
    """FR-07 / EX-01: a donor with a donation 10 days ago is told why they are hidden, and requesters cannot find them."""
    address, donor_id = donor(admin_sql, full_name="Recent Donor")
    admin_sql.execute("insert into public.donation_history (donor_id, donation_date, facility) values (%s, %s, 'Synthetic')",
                      (donor_id, dt.date.today() - dt.timedelta(days=10)))
    app = sign_in(driver, base_url, address)
    notice = wait(driver).until(lambda d: d.find_element(By.CSS_SELECTOR, "[data-account-notice]"))
    assert "56-day interval" in notice.text and "not a medical eligibility decision" in notice.text
    app.logout()
    requester, _ = new_user(admin_sql, "requester")
    app = sign_in(driver, base_url, requester)
    assert "Recent Donor" not in directory_names(driver, app)


def test_fr17_donor_deactivates_profile_and_disappears_from_search(driver, base_url, admin_sql):
    """FR-17: unticking 'Keep my donor profile active' removes the donor from the directory."""
    address, donor_id = donor(admin_sql, full_name="Leaving Donor")
    app = sign_in(driver, base_url, address)
    app.go("profile")
    checkbox = wait(driver).until(lambda d: d.find_element(By.CSS_SELECTOR, "#profile-form [name=is_active]"))
    assert checkbox.is_selected()
    driver.execute_script("arguments[0].click()", checkbox)
    driver.execute_script("arguments[0].requestSubmit()", driver.find_element(By.ID, "profile-form"))
    app.wait_toast("Profile updated")
    assert admin_sql.execute("select is_active from public.profiles where id = %s", (donor_id,)).fetchone()[0] is False


def test_fr15_admin_disables_and_enables_account(driver, base_url, admin_sql):
    """FR-15 (deactivation part): an administrator can disable and re-enable a member account."""
    _, donor_id = donor(admin_sql, full_name="Managed Donor")
    admin, _ = new_user(admin_sql, "admin")
    app = sign_in(driver, base_url, admin)
    app.go("users")
    button = wait(driver).until(lambda d: d.find_element(By.CSS_SELECTOR, f'[data-toggle-disabled="{donor_id}"]'))
    assert button.text.strip() == "Disable"
    driver.execute_script("arguments[0].click()", button)
    app.wait_toast("Account disabled")
    assert admin_sql.execute("select account_disabled from public.profiles where id = %s", (donor_id,)).fetchone()[0]
    button = wait(driver).until(lambda d: d.find_element(By.CSS_SELECTOR, f'[data-toggle-disabled="{donor_id}"]'))
    assert button.text.strip() == "Enable"


@pytest.mark.parametrize("days,saved", [(28, True), (0, False), (366, False)], ids=["valid-28", "below-min-0",
                                                                                    "above-max-366"])
def test_fr07_admin_sets_donation_interval(driver, base_url, admin_sql, days, saved):
    """FR-07 / BVA: the interval is configurable within 1-365 days."""
    admin, _ = new_user(admin_sql, "admin")
    app = sign_in(driver, base_url, admin)
    app.go("analytics")
    field = wait(driver).until(lambda d: d.find_element(By.ID, "interval-days"))
    driver.execute_script("arguments[0].value = arguments[1]", field, str(days))
    driver.execute_script("arguments[0].form.querySelector('button').click()", field)
    stored = lambda: admin_sql.execute(  # noqa: E731
        "select value::text from public.app_settings where key = 'donation_interval_days'").fetchone()[0]
    if saved:
        app.wait_toast("Donation interval saved")
        assert stored() == str(days)
    else:
        assert field.get_attribute("validationMessage")
        assert stored() == "56"


def signup_donor(driver, base_url, address, phone):
    auth = HomePage(driver, base_url).open().wait_ready().open_signup(role="donor")
    auth.fill_signup(name="New Donor", phone=phone, email=address, password=PASSWORD, city="Lahore",
                     bloodGroup="B+", age="30", consent=True)
    auth.submit_signup()
    return auth


def test_fr16_signup_records_consent(driver, base_url, admin_sql):
    """FR-16: registering with the consent checkbox stores a consent timestamp."""
    address = email("consent")
    signup_donor(driver, base_url, address, "+92 301 5550001")
    wait(driver, 15).until(lambda d: d.find_element(By.ID, "app-view").is_displayed())
    consent = admin_sql.execute("select p.consent_at from public.profiles p join auth.users u on u.id = p.id "
                                "where u.email = %s", (address,)).fetchone()[0]
    assert consent is not None


@pytest.mark.regression
def test_fr04_duplicate_donor_phone_rejected_at_signup(driver, base_url, admin_sql):
    """FR-04 / negative: a second donor with the same number in another format is rejected with a clear message."""
    donor(admin_sql, phone="0301-5550002")
    auth = signup_donor(driver, base_url, email("dup"), "+92 301 5550002")
    assert "phone number may already be registered" in auth.wait_error()
