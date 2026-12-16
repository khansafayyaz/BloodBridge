"""Helpers shared by end-to-end tests (synthetic users, sign-in, request creation)."""
import uuid

from selenium.webdriver.common.by import By

from tests.support.db import create_user
from tests.support.pages import AppPage, HomePage, wait

PASSWORD = "Test@12345"


def email(prefix):
    return f"{prefix}.{uuid.uuid4().hex[:8]}@example.test"


def new_user(admin_sql, role="requester", **profile):
    address = profile.pop("email", None) or email(role)
    profile.setdefault("phone", "+92 300 " + str(uuid.uuid4().int)[:7])
    user_id = create_user(admin_sql, address, profile.pop("password", PASSWORD), role, **profile)
    return address, user_id


def sign_in(driver, base_url, address, password=PASSWORD):
    home = HomePage(driver, base_url).open().wait_ready()
    app = home.open_login().login(address, password)
    return app.wait_loaded()


def fill_request_form(driver, *, blood_group="O+", units="2", hospital="Synthetic General Hospital",
                      needed_by=None, urgency="Urgent"):
    import datetime as dt

    from selenium.webdriver.support.ui import Select

    form = wait(driver).until(lambda d: d.find_element(By.ID, "request-form"))
    Select(form.find_element(By.NAME, "blood_group")).select_by_value(blood_group)
    for name, value in [("units", units), ("hospital", hospital)]:
        field = form.find_element(By.NAME, name)
        field.clear()
        field.send_keys(value)
    date = needed_by or (dt.date.today() + dt.timedelta(days=3))
    driver.execute_script("arguments[0].value = arguments[1]", form.find_element(By.NAME, "needed_by"),
                          date.isoformat())
    Select(form.find_element(By.NAME, "urgency")).select_by_visible_text(urgency)
    return form


__all__ = ["AppPage", "PASSWORD", "email", "fill_request_form", "new_user", "sign_in"]
