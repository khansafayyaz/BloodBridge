"""Shared pytest configuration: isolated backend stack, command-line options and failure evidence."""
import base64
import json
import os
import re
from pathlib import Path

import pytest

from tests.support.safety import ROOT

REPORTS = ROOT / "reports"
ARTIFACTS = REPORTS / "artifacts"


def pytest_addoption(parser):
    # Registered here (not in tests/e2e/) so pytest loads it at start-up.
    parser.addoption("--headless", action="store_true", default=False,
                     help="Run the browser headless (or set BLOODBRIDGE_HEADLESS=1).")
    parser.addoption("--browser", action="store", default=os.environ.get("BLOODBRIDGE_BROWSER", "chrome"),
                     choices=["chrome", "edge"], help="Browser for end-to-end tests (default: chrome).")


# ---- isolated backend stack (created lazily, once per session) --------------------------------------------------
@pytest.fixture(scope="session")
def test_db():
    from tests.support.db import TestDatabase

    db = TestDatabase().start()
    try:
        db.apply_all()
        yield db
    finally:
        db.stop()


@pytest.fixture(scope="session")
def gateway(test_db):
    from tests.support.gateway import Gateway

    gw = Gateway(test_db.url).start()
    yield gw
    gw.stop()


@pytest.fixture(scope="session")
def web_server(gateway):
    from tests.support.webserver import WebServer

    server = WebServer(gateway.url, gateway.anon_key).start()
    yield server
    server.stop()


@pytest.fixture
def base_url(web_server):
    return web_server.url


@pytest.fixture
def clean_backend(test_db, gateway):
    """Empty every application table and clear injected faults before a test (independent tests)."""
    test_db.truncate_all()
    import requests

    requests.post(gateway.url + "/__test__/reset", timeout=10)
    yield
    requests.post(gateway.url + "/__test__/reset", timeout=10)


@pytest.fixture
def control(gateway):
    from tests.support.control import GatewayControl

    return GatewayControl(gateway.url)


@pytest.fixture
def admin_sql(test_db, clean_backend):
    """Autocommit superuser connection for arranging synthetic data (bypasses RLS by design)."""
    with test_db.connect(autocommit=True) as conn:
        yield conn


# ---- failure evidence ------------------------------------------------------------------------------------------
@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if report.when != "call" or not report.failed:
        return
    driver = item.funcargs.get("driver")
    if driver is None:
        return
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    stem = re.sub(r"[^A-Za-z0-9_.-]+", "_", item.nodeid)[-150:]
    extras = getattr(report, "extras", [])
    html = item.config.pluginmanager.getplugin("html")
    try:
        png = driver.get_screenshot_as_png()
        (ARTIFACTS / f"{stem}.png").write_bytes(png)
        if html:
            extras.append(html.extras.png(base64.b64encode(png).decode(), name="screenshot"))
    except Exception:  # browser may already be gone
        pass
    logs = getattr(driver, "bb_console", None)
    if callable(logs):
        entries = logs()
        (ARTIFACTS / f"{stem}.console.json").write_text(json.dumps(entries, indent=1), encoding="utf-8")
        if html:
            extras.append(html.extras.text(json.dumps(entries, indent=1), name="browser console"))
    report.extras = extras


def pytest_html_report_title(report):
    report.title = "BloodBridge automated test report"


def pytest_configure(config):
    Path(REPORTS).mkdir(exist_ok=True)
