"""Deployment security headers and third-party script checks (DEF-13, DEF-14, DEF-19)."""
import json
import tomllib
from urllib.parse import urlparse

import pytest
from selenium.webdriver.common.by import By

from tests.e2e.helpers import new_user
from tests.support.pages import AuthPage, HomePage, wait
from tests.support.safety import ROOT
from tests.support.webserver import WebServer

pytestmark = [pytest.mark.security]


def deployment_headers():
    netlify = tomllib.loads((ROOT / "netlify.toml").read_text(encoding="utf-8"))
    vercel = json.loads((ROOT / "vercel.json").read_text(encoding="utf-8"))
    return (netlify["headers"][0]["values"],
            {h["key"]: h["value"] for h in vercel["headers"][0]["headers"]},
            netlify, vercel)


def test_netlify_and_vercel_send_identical_headers():
    netlify_headers, vercel_headers, _, _ = deployment_headers()
    assert netlify_headers == vercel_headers


@pytest.mark.parametrize("header", ["Content-Security-Policy", "Strict-Transport-Security", "X-Frame-Options",
                                    "X-Content-Type-Options", "Referrer-Policy", "Permissions-Policy"])
def test_required_security_header_present(header):
    assert header in deployment_headers()[0]


def test_csp_disallows_inline_and_third_party_scripts():
    csp = deployment_headers()[0]["Content-Security-Policy"]
    directives = dict(part.strip().split(" ", 1) for part in csp.split(";"))
    assert directives["script-src"] == "'self'"
    assert "'none'" in directives["frame-ancestors"] and "'none'" in directives["object-src"]


def test_only_web_directory_is_published():
    """DEF-19: both hosts publish web/ only."""
    _, _, netlify, vercel = deployment_headers()
    assert netlify["build"]["publish"] == "web"
    assert vercel["outputDirectory"] == "web"


@pytest.fixture
def csp_server(gateway):
    """Serve web/ with the deployment headers; connect-src also allows the local test gateway."""
    headers = dict(deployment_headers()[0])
    headers.pop("Strict-Transport-Security")  # HSTS is meaningless on http://127.0.0.1
    gateway_origin = "{0.scheme}://{0.netloc}".format(urlparse(gateway.url))
    headers["Content-Security-Policy"] = headers["Content-Security-Policy"].replace(
        "connect-src 'self'", f"connect-src 'self' {gateway_origin}")
    server = WebServer(gateway.url, gateway.anon_key, extra_headers=headers).start()
    yield server
    server.stop()


def csp_violations(driver):
    return [e["message"] for e in driver.bb_console() if "Content Security Policy" in e["message"]]


@pytest.mark.e2e
def test_application_works_under_deployment_csp(driver, csp_server, admin_sql):
    """The deployment CSP does not break start-up, sign-in or the dashboard."""
    address, _ = new_user(admin_sql, "requester", city="Lahore")
    home = HomePage(driver, csp_server.url).open().wait_ready()
    assert len(driver.find_elements(By.CSS_SELECTOR, "[data-public-group]")) == 8
    home.open_login().login(address, "Test@12345").wait_loaded()
    assert csp_violations(driver) == []


@pytest.mark.e2e
def test_no_third_party_scripts_loaded(driver, base_url):
    """DEF-13: every script is served from the site's own origin (supabase-js is self-hosted)."""
    HomePage(driver, base_url).open().wait_ready()
    scripts = driver.execute_script(
        "return [...document.scripts].map(s => s.src).filter(Boolean)"
        ".concat(performance.getEntriesByType('resource').filter(e => e.initiatorType === 'script').map(e => e.name))")
    origin = "{0.scheme}://{0.netloc}".format(urlparse(base_url))
    assert scripts and all(src.startswith(origin) for src in scripts), scripts
