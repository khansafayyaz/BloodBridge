"""Regression tests for frontend defects that need a signed-in user (DEF-07, DEF-08, DEF-10, DEF-16)."""
import pytest
from selenium.webdriver.common.by import By

from tests.e2e.helpers import fill_request_form, new_user, sign_in
from tests.support.pages import wait

pytestmark = [pytest.mark.e2e, pytest.mark.regression]


def test_def07_missing_profile_is_recreated_on_sign_in(driver, base_url, admin_sql):
    """DEF-07: a requester whose profile row is missing can still sign in; the profile is recreated."""
    address, user_id = new_user(admin_sql, "requester", city="Lahore")
    admin_sql.execute("delete from public.profiles where id = %s", (user_id,))
    app = sign_in(driver, base_url, address)
    assert app.page_name() == "Dashboard"
    row = admin_sql.execute("select role, blood_group from public.profiles where id = %s", (user_id,)).fetchone()
    assert row == ("requester", None)


@pytest.mark.fault_injection
def test_def16_double_submit_creates_one_request(driver, base_url, admin_sql, control):
    """DEF-16: double-clicking 'Submit blood request' while the request is in flight creates one record."""
    address, _ = new_user(admin_sql, "requester", city="Lahore")
    app = sign_in(driver, base_url, address)
    app.go("create")
    form = fill_request_form(driver)
    control.faults([{"path_prefix": "/rest/v1/blood_requests", "method": "POST", "delay_ms": 1500}])
    button = form.find_element(By.CSS_SELECTOR, "button[type=submit]")
    driver.execute_script("arguments[0].click(); arguments[0].click();", button)
    app.wait_toast("submitted", timeout=15)
    count = admin_sql.execute("select count(*) from public.blood_requests").fetchone()[0]
    assert count == 1


@pytest.mark.fault_injection
def test_def08_backend_error_is_reported(driver, base_url, admin_sql, control):
    """DEF-08 / NFR-04: when reloading data fails after an action, the user sees an error message."""
    address, _ = new_user(admin_sql, "requester", city="Lahore")
    app = sign_in(driver, base_url, address)
    app.go("create")
    form = fill_request_form(driver)
    control.faults([{"path_prefix": "/rest/v1/notifications", "status": 500, "times": 5}])
    submit = form.find_element(By.CSS_SELECTOR, "button[type=submit]")
    # The sign-in toast can overlay the button; a script click keeps the test focused on error handling.
    driver.execute_script("arguments[0].click()", submit)
    wait(driver, 10).until(lambda d: d.find_elements(By.CSS_SELECTOR, "#toast-region .toast.error"))


def test_def10_help_link_shows_help(driver, base_url, admin_sql):
    """DEF-10: the sidebar 'Visit help centre' link opens in-app help."""
    address, _ = new_user(admin_sql, "requester")
    sign_in(driver, base_url, address)
    driver.find_element(By.ID, "help-link").click()
    modal = wait(driver).until(lambda d: d.find_element(By.ID, "modal"))
    wait(driver).until(lambda d: modal.is_displayed())
    assert "Frequently asked" in modal.text


def test_def20_contact_form_confirms_submission(driver, base_url, admin_sql):
    """DEF-20 / IMP-07: submitting the public contact form shows a confirmation and stores the message."""
    from tests.support.pages import HomePage

    HomePage(driver, base_url).open().wait_ready()
    form = driver.find_element(By.ID, "contact-form")
    values = {"name": "Synthetic Visitor", "email": "visitor@example.test", "subject": "Demo question",
              "message": "This is a synthetic contact message for testing."}
    for name, value in values.items():
        form.find_element(By.NAME, name).send_keys(value)
    driver.execute_script("arguments[0].requestSubmit()", form)
    wait(driver).until(lambda d: "Thank you" in d.find_element(By.ID, "contact-feedback").text)
    assert admin_sql.execute("select count(*) from public.contact_messages").fetchone()[0] == 1


@pytest.mark.compatibility
def test_def21_sign_out_reachable_on_short_screens(driver, base_url, admin_sql):
    """DEF-21: on a 650 px tall window the sidebar 'Sign out' button can still be reached and used."""
    driver.set_window_size(1280, 650)
    address, _ = new_user(admin_sql, "requester")
    app = sign_in(driver, base_url, address)
    home = app.logout()
    wait(driver).until(lambda d: d.find_element(By.ID, "public-view").is_displayed())
    assert not driver.find_element(By.ID, "app-view").is_displayed()
    assert home is not None


@pytest.mark.fault_injection
def test_public_statistics_not_shown_as_zero_when_unavailable(driver, base_url, control):
    """No fabricated figures: if the statistics service fails, the counters show '—' instead of 0."""
    from tests.support.pages import HomePage

    control.faults([{"path_prefix": "/rest/v1/rpc/public_stats", "status": 500, "times": 5}])
    HomePage(driver, base_url).open().wait_ready()
    assert [driver.find_element(By.ID, i).text for i in ("stat-donors", "stat-requests", "stat-fulfilled")] == ["—"] * 3


def test_public_statistics_show_real_counts(driver, base_url, admin_sql):
    from tests.support.pages import HomePage

    new_user(admin_sql, "donor", blood_group="A+", verified=True)
    new_user(admin_sql, "donor", blood_group="B+", verified=False)
    HomePage(driver, base_url).open().wait_ready()
    assert driver.find_element(By.ID, "stat-donors").text == "1"
