"""Compatibility (browsers, viewport widths) and basic performance measurements.

Performance figures are measured on a developer machine against the local test stack; they are indicative only
and are not production performance guarantees.
"""
import statistics
import time
import uuid

import pytest
import requests
from selenium.common.exceptions import WebDriverException
from selenium.webdriver.common.by import By

from tests.e2e.conftest import build_driver
from tests.e2e.helpers import new_user, sign_in
from tests.support.db import create_user
from tests.support.pages import HomePage

WIDTHS = [360, 390, 768, 1024, 1440]


@pytest.fixture(params=["chrome", "edge"])
def any_browser(request, clean_backend):
    try:
        driver = build_driver(request.param, headless=True)
    except WebDriverException as exc:  # browser not installed on this machine
        pytest.skip(f"{request.param} unavailable: {exc.msg[:80]}")
    yield driver
    driver.quit()


@pytest.mark.compatibility
@pytest.mark.e2e
@pytest.mark.parametrize("width", WIDTHS)
def test_public_page_and_login_across_browsers_and_widths(any_browser, base_url, width):
    """NFR-06: the public page renders without horizontal overflow and the login form opens, in Chrome and Edge."""
    any_browser.set_window_size(width, 900)
    home = HomePage(any_browser, base_url).open().wait_ready()
    overflow = any_browser.execute_script(
        "return document.documentElement.scrollWidth - document.documentElement.clientWidth")
    assert overflow <= 1
    assert len(any_browser.find_elements(By.CSS_SELECTOR, "[data-public-group]")) == 8
    home.open_login().login_form()


@pytest.mark.compatibility
@pytest.mark.e2e
@pytest.mark.parametrize("width", [360, 768, 1440])
def test_signed_in_workspace_across_browsers_and_widths(any_browser, base_url, admin_sql, width):
    any_browser.set_window_size(width, 900)
    address, _ = new_user(admin_sql, "requester")
    app = sign_in(any_browser, base_url, address)
    overflow = any_browser.execute_script(
        "return document.documentElement.scrollWidth - document.documentElement.clientWidth")
    assert overflow <= 1
    assert app.page_name() == "Dashboard"


@pytest.mark.performance
@pytest.mark.e2e
def test_public_page_load_time(driver, base_url, record_property):
    """Navigation Timing for the public page against the local stack (indicative only)."""
    samples = []
    for _ in range(5):
        HomePage(driver, base_url).open().wait_ready()
        samples.append(driver.execute_script(
            "const n = performance.getEntriesByType('navigation')[0]; return n.loadEventEnd - n.startTime"))
    median = statistics.median(samples)
    record_property("public_page_load_median_ms", round(median, 1))
    assert median < 3000


@pytest.mark.performance
@pytest.mark.api
def test_nfr01_donor_search_with_500_donors(test_db, gateway, clean_backend, record_property):
    """NFR-01: 95 % of donor searches complete within 3 s with 500 synthetic donors (local stack, 20 samples)."""
    groups = ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"]
    with test_db.connect(autocommit=True) as conn:
        for i in range(500):
            create_user(conn, f"perf.{i}.{uuid.uuid4().hex[:6]}@example.test", "Test@12345", "donor",
                        blood_group=groups[i % 8], city=["Lahore", "Karachi", "Islamabad"][i % 3], verified=True,
                        availability=i % 4 != 0, phone=f"+92 333 {i:07d}")
        create_user(conn, "perf.requester@example.test", "Test@12345", "requester")
    login = requests.post(f"{gateway.url}/auth/v1/token?grant_type=password",
                          json={"email": "perf.requester@example.test", "password": "Test@12345"},
                          headers={"apikey": gateway.anon_key}, timeout=30).json()
    headers = {"apikey": gateway.anon_key, "Authorization": f"Bearer {login['access_token']}"}
    timings = []
    for _ in range(20):
        start = time.perf_counter()
        response = requests.post(f"{gateway.url}/rest/v1/rpc/get_donor_directory", json={}, headers=headers, timeout=30)
        timings.append(time.perf_counter() - start)
        assert response.status_code == 200 and len(response.json()) == 500
    p95 = sorted(timings)[int(0.95 * len(timings)) - 1]
    record_property("directory_500_p95_ms", round(p95 * 1000, 1))
    record_property("directory_500_median_ms", round(statistics.median(timings) * 1000, 1))
    assert p95 < 3.0
