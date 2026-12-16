"""End-to-end regression tests for defects in docs/qa/DEFECT_REGISTER.md.

Each test reproduces the defect's documented scenario against the isolated stack.
"""
import pytest
from selenium.webdriver.common.by import By

from tests.support.pages import AuthPage, HomePage, app_state, holds_for, wait

pytestmark = [pytest.mark.e2e, pytest.mark.regression]

STARTUP_RPCS = ["/rest/v1/rpc/public_stats", "/rest/v1/rpc/get_public_requests"]


def slow_startup(control, delay_ms=2500):
    control.faults([{"path_prefix": path, "delay_ms": delay_ms} for path in STARTUP_RPCS])


def wait_until_startup_settled(driver, control, auth):
    """Wait for the delayed start-up requests to complete, then until start-up has finished (or the view changed)."""
    for path in STARTUP_RPCS:
        control.wait_for(path)
    wait(driver, 5).until(lambda d: app_state(d) == "ready" or not auth.is_displayed(By.ID, "auth-view"))


@pytest.mark.fault_injection
@pytest.mark.xfail(strict=True, reason="DEF-01 open: start-up race")
def test_def01_login_view_survives_slow_startup(driver, base_url, control):
    """DEF-01 / ST-06: a user who opens Log in while start-up requests are still pending keeps the login form."""
    slow_startup(control)
    auth = HomePage(driver, base_url).open().open_login()
    auth.login_form()
    wait_until_startup_settled(driver, control, auth)
    assert auth.is_displayed(By.ID, "login-form")
    assert holds_for(lambda: auth.is_displayed(By.ID, "login-form"), seconds=1.0)


@pytest.mark.fault_injection
@pytest.mark.xfail(strict=True, reason="DEF-01 open: start-up race")
def test_def01_invalid_login_error_visible_after_slow_startup(driver, base_url, control):
    """DEF-01 / TC06: the invalid-login error stays visible when start-up is slow (original failing scenario)."""
    slow_startup(control)
    auth = HomePage(driver, base_url).open().open_login()
    auth.login("invalid@example.com", "WrongPassword123")
    wait_until_startup_settled(driver, control, auth)
    error = auth.wait_error()
    assert "Invalid login credentials" in error
    assert driver.find_element(By.ID, "auth-error").is_displayed()


@pytest.mark.xfail(strict=True, reason="DEF-02 open")
def test_def02_contact_hidden_outside_public_view(driver, base_url):
    """DEF-02: the public contact section is not shown on the authentication view."""
    home = HomePage(driver, base_url).open()
    home.open_login().login_form()
    assert not home.is_displayed(By.ID, "contact")


@pytest.mark.xfail(strict=True, reason="DEF-03 open: missing favicon")
def test_def03_no_console_errors_on_load(driver, base_url, control):
    """DEF-03: a clean page load produces no SEVERE browser console errors (e.g. missing favicon)."""
    HomePage(driver, base_url).open()
    for path in STARTUP_RPCS:
        control.wait_for(path)
    wait(driver, 5).until(lambda d: d.execute_script("return document.readyState") == "complete")

    def no_severe():
        return not [e for e in driver.bb_console() if e.get("level") == "SEVERE"]

    # Browsers request /favicon.ico after the load event, so observe the console for a bounded window.
    holds_for(no_severe, seconds=2.0)
    severe = [e["message"] for e in driver.bb_console() if e.get("level") == "SEVERE"]
    assert severe == []
