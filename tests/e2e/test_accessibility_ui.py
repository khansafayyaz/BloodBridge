"""Accessibility and UI consistency checks (DEF-15, DEF-17, DEF-22, DEF-23, DEF-24, DEF-25).

Automated checks cover measurable WCAG 2.2 AA criteria only (names/labels 1.3.1/4.1.2, contrast 1.4.3,
focus visible 2.4.7); they do not replace a manual accessibility review with assistive technology.
"""
import pytest
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys

from tests.e2e.helpers import new_user, sign_in
from tests.support.pages import HomePage, wait

pytestmark = [pytest.mark.e2e, pytest.mark.regression]

UNLABELLED_JS = r"""
const visible = el => { const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0; };
return [...document.querySelectorAll('input:not([type=hidden]), select, textarea')].filter(visible)
  .filter(el => !(el.labels?.length || el.getAttribute('aria-label') || el.getAttribute('aria-labelledby')))
  .map(el => el.name || el.id || el.type);
"""

# Rendered text contrast: effective background found by walking up to the first opaque background colour.
CONTRAST_JS = r"""
const parse = c => (c.match(/[\d.]+/g) || []).map(Number);
const lum = ([r, g, b]) => { const f = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
  return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b); };
const bgOf = el => { for (let n = el; n; n = n.parentElement) { const c = parse(getComputedStyle(n).backgroundColor);
  if (getComputedStyle(n).backgroundImage !== 'none') return null; if (c.length === 3 || c[3] >= 0.95) return c; } return [255, 255, 255]; };
const failures = [];
const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
const seen = new Set();
while (walker.nextNode()) {
  const el = walker.currentNode.parentElement; const text = walker.currentNode.textContent.trim();
  if (!text || seen.has(el)) continue; seen.add(el);
  const r = el.getBoundingClientRect(); const s = getComputedStyle(el);
  if (r.width === 0 || r.height === 0 || s.visibility === 'hidden' || +s.opacity < 0.5) continue;
  if (el.closest('[aria-hidden=true], .brand-mark, .floating-plus, .art-orbit')) continue;
  const fg = parse(s.color); const bg = bgOf(el); if (!bg) continue;
  const alpha = fg.length === 4 ? fg[3] : 1;
  const mixed = fg.slice(0, 3).map((v, i) => v * alpha + bg[i] * (1 - alpha));
  const [a, b] = [lum(mixed), lum(bg)].sort((x, y) => y - x); const ratio = (a + 0.05) / (b + 0.05);
  const size = parseFloat(s.fontSize); const bold = +s.fontWeight >= 700;
  const large = size >= 24 || (bold && size >= 18.66);
  if (ratio < (large ? 3 : 4.5)) failures.push(`${ratio.toFixed(2)} ${s.color} "${text.slice(0, 40)}"`);
}
return failures;
"""


def unlabelled(driver):
    return driver.execute_script(UNLABELLED_JS)


def test_def15_public_and_auth_forms_have_accessible_names(driver, base_url):
    home = HomePage(driver, base_url).open().wait_ready()
    assert unlabelled(driver) == []
    auth = home.open_login()
    auth.login_form()
    assert unlabelled(driver) == []
    auth.switch("signup")
    wait(driver).until(lambda d: d.find_element(By.ID, "signup-form"))
    assert unlabelled(driver) == []
    auth.choose_role("requester")
    wait(driver).until(lambda d: d.find_element(By.NAME, "relationship"))
    assert unlabelled(driver) == []


@pytest.mark.parametrize("role,pages", [("requester", ["find", "create", "profile"]), ("donor", ["profile"]),
                                        ("admin", ["users", "requests", "analytics"])])
def test_def15_workspace_forms_have_accessible_names(driver, base_url, admin_sql, role, pages):
    extra = {"blood_group": "O+", "verified": True} if role == "donor" else {}
    address, _ = new_user(admin_sql, role, **extra)
    app = sign_in(driver, base_url, address)
    for page in pages:
        app.go(page)
        wait(driver).until(lambda d: d.find_element(By.ID, "app-content").text.strip())
        assert unlabelled(driver) == [], page


def test_def17_menu_and_notification_controls_are_accessible(driver, base_url, admin_sql):
    driver.set_window_size(390, 844)
    home = HomePage(driver, base_url).open().wait_ready()
    menu = driver.find_element(By.ID, "mobile-menu")
    assert menu.get_attribute("aria-expanded") == "false" and menu.get_attribute("aria-controls") == "main-nav"
    menu.click()
    assert menu.get_attribute("aria-expanded") == "true"
    address, _ = new_user(admin_sql, "requester")
    driver.set_window_size(1366, 900)
    app = sign_in(driver, base_url, address)
    bell = driver.find_element(By.ID, "notification-button")
    assert "♧" not in bell.text
    assert bell.get_attribute("aria-label").startswith("Notifications")
    assert app is not None and home is not None


@pytest.mark.compatibility
def test_def22_login_available_on_mobile(driver, base_url):
    driver.set_window_size(390, 844)
    home = HomePage(driver, base_url).open().wait_ready()
    login = driver.find_element(By.CSS_SELECTOR, '.header-actions [data-open="login"]')
    assert login.is_displayed()
    home.open_login().login_form()


def test_def23_public_header_hidden_when_signed_in(driver, base_url, admin_sql):
    address, _ = new_user(admin_sql, "requester")
    sign_in(driver, base_url, address)
    assert not driver.find_element(By.CSS_SELECTOR, ".site-header").is_displayed()
    driver.find_element(By.ID, "logout").click()
    wait(driver).until(lambda d: d.find_element(By.CSS_SELECTOR, ".site-header").is_displayed())


def test_def24_keyboard_focus_is_visible(driver, base_url):
    HomePage(driver, base_url).open().wait_ready()
    field = driver.find_element(By.CSS_SELECTOR, "#contact-form [name=name]")
    driver.execute_script("arguments[0].scrollIntoView({block:'center', behavior:'instant'})", field)
    driver.find_element(By.TAG_NAME, "body").send_keys(Keys.TAB)  # ensure keyboard modality
    field.send_keys("")
    style = driver.execute_script(
        "const s = getComputedStyle(arguments[0]); return [s.outlineStyle, parseFloat(s.outlineWidth)]", field)
    assert style[0] != "none" and style[1] >= 2


@pytest.mark.parametrize("width", [390, 1440])
def test_def25_public_text_contrast_meets_wcag_aa(driver, base_url, width):
    driver.set_window_size(width, 900)
    HomePage(driver, base_url).open().wait_ready()
    assert driver.execute_script(CONTRAST_JS) == []


def test_def25_workspace_text_contrast_meets_wcag_aa(driver, base_url, admin_sql):
    address, _ = new_user(admin_sql, "admin")
    app = sign_in(driver, base_url, address)
    failures = []
    for page in ["dashboard", "users", "requests", "analytics"]:
        app.go(page)
        wait(driver).until(lambda d: d.find_element(By.ID, "app-content").text.strip())
        failures += [f"{page}: {f}" for f in driver.execute_script(CONTRAST_JS)]
    assert failures == []


def test_toasts_never_block_clicks(driver, base_url, admin_sql):
    """Toasts are announced politely and do not intercept clicks on controls underneath them."""
    address, _ = new_user(admin_sql, "requester")
    sign_in(driver, base_url, address)
    region = driver.find_element(By.ID, "toast-region")
    assert driver.execute_script("return getComputedStyle(arguments[0]).pointerEvents", region) == "none"
    assert region.get_attribute("aria-live") == "polite"
