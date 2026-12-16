"""Black-box input validation through the UI: equivalence partitioning (EP), boundary value analysis (BVA),
negative tests and a role/page decision table."""
import datetime as dt
import uuid

import pytest
from selenium.webdriver.common.by import By

from tests.e2e.helpers import PASSWORD, email, fill_request_form, new_user, sign_in
from tests.support.pages import HomePage, click, wait

pytestmark = [pytest.mark.e2e]


def open_signup(driver, base_url, role):
    auth = HomePage(driver, base_url).open().wait_ready().open_login()
    auth.switch("signup").choose_role(role)
    return auth


def signup_values(**overrides):
    values = {"name": "Validation User", "phone": "+92 302 " + str(uuid.uuid4().int)[:7],
              "email": email("val"), "password": PASSWORD, "city": "Lahore", "consent": True}
    values.update(overrides)
    return values


def validity(driver, form, name):
    return driver.execute_script("return arguments[0].validity.valid", form.find_element(By.NAME, name))


# ---- Signup: password length (BVA around the 8-character minimum) ------------------------------------------------
@pytest.mark.parametrize("length,accepted", [(7, False), (8, True)], ids=["7-chars", "8-chars"])
def test_signup_password_length_boundary(driver, base_url, admin_sql, length, accepted):
    auth = open_signup(driver, base_url, "requester")
    values = signup_values(password="Aa1!" + "x" * (length - 4))
    form = auth.fill_signup(**values)
    assert validity(driver, form, "password") is accepted
    if accepted:
        auth.submit_signup()
        wait(driver, 15).until(lambda d: d.find_element(By.ID, "app-view").is_displayed())
        assert admin_sql.execute("select count(*) from auth.users where email = %s", (values["email"],)).fetchone()[0] == 1


# ---- Signup: donor age (BVA 17/18/65/66 and an invalid class) ------------------------------------------------------
@pytest.mark.parametrize("age,accepted", [("17", False), ("18", True), ("65", True), ("66", False)])
def test_signup_donor_age_boundaries(driver, base_url, age, accepted):
    auth = open_signup(driver, base_url, "donor")
    form = auth.fill_signup(**signup_values(bloodGroup="A+", age=age))
    assert validity(driver, form, "age") is accepted


# ---- Signup: equivalence classes for e-mail format and required consent -------------------------------------------
@pytest.mark.parametrize("address,valid", [("user@example.test", True), ("user@", False), ("user.example.test", False),
                                           ("", False)], ids=["valid", "missing-domain", "missing-at", "empty"])
def test_signup_email_equivalence_classes(driver, base_url, address, valid):
    auth = open_signup(driver, base_url, "requester")
    values = signup_values()
    values.pop("email")
    form = auth.fill_signup(**values)
    field = form.find_element(By.NAME, "email")
    field.clear()
    field.send_keys(address)
    assert validity(driver, form, "email") is valid


def test_signup_requires_consent(driver, base_url, admin_sql):
    """FR-16 negative: the form cannot be submitted without consent and no account is created."""
    auth = open_signup(driver, base_url, "requester")
    values = signup_values(consent=False)
    form = auth.fill_signup(**values)
    assert validity(driver, form, "consent") is False
    auth.submit_signup()
    assert admin_sql.execute("select count(*) from auth.users where email = %s", (values["email"],)).fetchone()[0] == 0


def test_signup_duplicate_email_is_rejected(driver, base_url, admin_sql):
    """Negative: registering an e-mail that already exists shows the Auth error and keeps the form."""
    existing, _ = new_user(admin_sql, "requester")
    auth = open_signup(driver, base_url, "requester")
    auth.fill_signup(**signup_values(email=existing))
    auth.submit_signup()
    assert "already registered" in auth.wait_error()


# ---- Login negative tests -------------------------------------------------------------------------------------
@pytest.mark.parametrize("field", ["email", "password"])
def test_login_required_fields(driver, base_url, field):
    form = HomePage(driver, base_url).open().wait_ready().open_login().login_form()
    assert form.find_element(By.NAME, field).get_attribute("required") is not None
    assert validity(driver, form, field) is False


def test_login_wrong_password_keeps_user_on_login(driver, base_url, admin_sql):
    address, _ = new_user(admin_sql, "requester")
    auth = HomePage(driver, base_url).open().wait_ready().open_login()
    auth.login(address, "WrongPassword123")
    assert "Invalid login credentials" in auth.wait_error()
    assert not driver.find_element(By.ID, "app-view").is_displayed()


# ---- Blood request form: BVA on units and needed-by date ---------------------------------------------------------
@pytest.mark.parametrize("units,valid", [("0", False), ("1", True), ("10", True), ("11", False)])
def test_request_units_boundaries(driver, base_url, admin_sql, units, valid):
    address, _ = new_user(admin_sql, "requester", city="Lahore")
    app = sign_in(driver, base_url, address)
    app.go("create")
    form = fill_request_form(driver, units=units)
    assert validity(driver, form, "units") is valid


@pytest.mark.parametrize("offset,valid", [(-1, False), (0, True), (1, True)], ids=["yesterday", "today", "tomorrow"])
def test_request_needed_by_boundaries(driver, base_url, admin_sql, offset, valid):
    address, _ = new_user(admin_sql, "requester", city="Lahore")
    app = sign_in(driver, base_url, address)
    app.go("create")
    today = dt.date.fromisoformat(driver.execute_script(
        "const d = new Date(); d.setMinutes(d.getMinutes() - d.getTimezoneOffset()); return d.toISOString().slice(0, 10)"))
    form = fill_request_form(driver, needed_by=today + dt.timedelta(days=offset))
    assert validity(driver, form, "needed_by") is valid


def test_request_with_invalid_units_is_not_saved(driver, base_url, admin_sql):
    """NFR-04 / negative: even if browser validation is bypassed, the client check blocks 11 units and nothing is saved."""
    address, user_id = new_user(admin_sql, "requester", city="Lahore")
    app = sign_in(driver, base_url, address)
    app.go("create")
    form = fill_request_form(driver)
    driver.execute_script("arguments[0].noValidate = true; arguments[0].querySelector('[name=units]').value = '11'", form)
    click(driver, form.find_element(By.CSS_SELECTOR, "button[type=submit]"))
    app.wait_toast("check all required fields")
    assert admin_sql.execute("select count(*) from public.blood_requests where requester_id = %s",
                             (user_id,)).fetchone()[0] == 0


def test_request_note_with_html_is_rendered_as_text(driver, base_url, admin_sql):
    """Security / XSS: user-supplied HTML in a hospital name is displayed as text, not executed."""
    address, _ = new_user(admin_sql, "requester", city="Lahore")
    app = sign_in(driver, base_url, address)
    app.go("create")
    payload = '<img src=x onerror="window.__xss=1">Hospital'
    form = fill_request_form(driver, hospital=payload)
    click(driver, form.find_element(By.CSS_SELECTOR, "button[type=submit]"))
    app.wait_toast("submitted")
    assert payload in driver.find_element(By.ID, "app-content").text
    assert driver.execute_script("return window.__xss === undefined") is True


# ---- Decision table: role x workspace page --------------------------------------------------------------------
PAGES = ["dashboard", "profile", "requests", "history", "find", "create", "myrequests", "notifications", "users",
         "analytics"]
ALLOWED = {
    "donor": {"dashboard", "profile", "requests", "history", "notifications"},
    "requester": {"dashboard", "profile", "find", "create", "myrequests", "notifications"},
    "admin": {"dashboard", "users", "requests", "analytics", "notifications"},
}


@pytest.mark.security
@pytest.mark.parametrize("role", ["donor", "requester", "admin"])
def test_role_page_decision_table(driver, base_url, admin_sql, role):
    """FR-02: each role's menu shows exactly its permitted pages; any other page falls back to the dashboard."""
    extra = {"blood_group": "O+", "verified": True} if role == "donor" else {}
    address, _ = new_user(admin_sql, role, **extra)
    sign_in(driver, base_url, address)
    menu = {b.get_attribute("data-page") for b in driver.find_elements(By.CSS_SELECTOR, "#side-nav [data-page]")}
    assert menu == ALLOWED[role]
    for page in PAGES:
        driver.execute_script("""
          const b = document.createElement('button'); b.dataset.page = arguments[0]; b.id = 'probe';
          document.getElementById('side-nav').append(b); b.click(); b.remove();""", page)
        current = driver.execute_script("return document.querySelector('#side-nav .active')?.dataset.page")
        assert current == (page if page in ALLOWED[role] else "dashboard"), (role, page)
