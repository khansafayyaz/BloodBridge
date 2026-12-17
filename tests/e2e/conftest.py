import os

import pytest
from selenium import webdriver


def _env_flag(name):
    return os.environ.get(name, "").strip().lower() in ("1", "true", "yes", "on")


def _live_backend_allowed():
    # Only enable against an isolated hosted Supabase test project, never production.
    return _env_flag("BLOODBRIDGE_ALLOW_LIVE_BACKEND")


def pytest_collection_modifyitems(config, items):
    if _live_backend_allowed():
        return
    skip = pytest.mark.skip(
        reason="contacts a hosted Supabase project; set BLOODBRIDGE_ALLOW_LIVE_BACKEND=1 "
        "only with a dedicated test project"
    )
    for item in items:
        if "live_backend" in item.keywords:
            item.add_marker(skip)


def build_driver(browser, headless, width=1366, height=900):
    if browser == "edge":
        options = webdriver.EdgeOptions()
    else:
        options = webdriver.ChromeOptions()
    if headless:
        options.add_argument("--headless=new")
        options.add_argument(f"--window-size={width},{height}")
    else:
        options.add_argument("--start-maximized")
    # Hosted Supabase is never reachable from automated browsers: the app talks to the local test gateway only.
    options.add_argument("--host-resolver-rules=MAP *.supabase.co ~NOTFOUND")
    options.add_argument("--disable-search-engine-choice-screen")
    options.set_capability("goog:loggingPrefs", {"browser": "ALL"})
    driver = webdriver.Edge(options=options) if browser == "edge" else webdriver.Chrome(options=options)
    seen = []

    def console():
        try:
            seen.extend(driver.get_log("browser"))
        except Exception:
            pass
        return seen

    driver.bb_console = console
    driver.bb_browser = browser
    return driver


@pytest.fixture
def driver(request, clean_backend):
    headless = request.config.getoption("--headless") or _env_flag("BLOODBRIDGE_HEADLESS")
    browser = build_driver(request.config.getoption("--browser"), headless)
    try:
        yield browser
    finally:
        browser.quit()
