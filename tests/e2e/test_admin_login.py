"""Admin authentication and workspace checks (investigation of the misconfigured admin account).

These run against the mocked Supabase backend (real PostgreSQL + emulated Auth); they verify the application's
admin login logic, not the shared production project.
"""
import pytest
from selenium.webdriver.common.by import By

from tests.e2e.helpers import PASSWORD, email, new_user, sign_in
from tests.support.pages import HomePage

pytestmark = [pytest.mark.e2e]

ADMIN_MENU = ["Overview", "User management", "Request management", "Analytics", "Notifications"]


def test_admin_with_valid_password_opens_admin_workspace(driver, base_url, admin_sql):
    """FR-01/FR-02: an account whose profile role is 'admin' lands in the admin workspace after login."""
    address, _ = new_user(admin_sql, "admin")
    app = sign_in(driver, base_url, address)
    labels = [label.split("\n")[-1].strip() for label in app.nav_labels()]
    assert labels == ADMIN_MENU
    assert driver.find_element(By.ID, "user-role").text == "Administrator"


def test_admin_profile_without_usable_password_cannot_sign_in(driver, base_url, admin_sql):
    """Investigation: an admin row created by SQL without a valid password hash is rejected with the generic error.

    Mirrors an auth.users row inserted directly by SQL (no password set through Supabase Auth). The fix is a
    password reset through Supabase Auth, never an application bypass.
    """
    address, user_id = new_user(admin_sql, "admin")
    admin_sql.execute("update auth.users set encrypted_password = null where id = %s", (user_id,))
    auth = HomePage(driver, base_url).open().wait_ready().open_login()
    auth.login(address, PASSWORD)
    assert "Invalid login credentials" in auth.wait_error()
    assert auth.is_displayed(By.ID, "login-form")


@pytest.mark.security
def test_requester_cannot_reach_admin_pages(driver, base_url, admin_sql):
    """FR-02: a requester's menu has no admin entries, and forcing an admin page falls back to the dashboard."""
    address, _ = new_user(admin_sql, "requester")
    app = sign_in(driver, base_url, address)
    assert "User management" not in " ".join(app.nav_labels())
    driver.execute_script("document.querySelector('#side-nav').insertAdjacentHTML('beforeend',"
                          "'<button data-page=\"users\" id=\"forced\">x</button>')")
    driver.find_element(By.ID, "forced").click()
    assert app.page_name() == "Dashboard"


def test_admin_email_is_case_insensitive(driver, base_url, admin_sql):
    """The login form lower-cases e-mail addresses before calling Supabase Auth."""
    address = email("admin")
    new_user(admin_sql, "admin", email=address)
    app = sign_in(driver, base_url, address.upper())
    assert app.page_name() == "Dashboard"
