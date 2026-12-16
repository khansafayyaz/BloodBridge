import os

import pytest
from selenium import webdriver
from selenium.webdriver.chrome.options import Options


def _env_flag(name):
    return os.environ.get(name, "").strip().lower() in ("1", "true", "yes", "on")


def _live_backend_allowed():
    # Only enable against an isolated Supabase test project, never production.
    return _env_flag("BLOODBRIDGE_ALLOW_LIVE_BACKEND")


def pytest_collection_modifyitems(config, items):
    if _live_backend_allowed():
        return
    skip = pytest.mark.skip(
        reason="contacts the Supabase backend; set BLOODBRIDGE_ALLOW_LIVE_BACKEND=1 "
        "only when web/js/config.js points to an isolated test project"
    )
    for item in items:
        if "live_backend" in item.keywords:
            item.add_marker(skip)


@pytest.fixture
def driver(request):
    options = Options()

    if request.config.getoption("--headless") or _env_flag("BLOODBRIDGE_HEADLESS"):
        options.add_argument("--headless=new")
        options.add_argument("--window-size=1366,900")
    else:
        options.add_argument("--start-maximized")

    if not _live_backend_allowed():
        # Keep the browser away from the Supabase project configured in
        # web/js/config.js, so UI-only tests never reach production data.
        options.add_argument("--host-resolver-rules=MAP *.supabase.co ~NOTFOUND")

    browser = webdriver.Chrome(options=options)

    try:
        yield browser
    finally:
        browser.quit()
