"""UI audit: screenshots and measurable UI checks across roles, pages and viewport widths.

Runs entirely against the isolated test stack (local PostgreSQL + test gateway) with synthetic data.

Usage:
    python tools/qa/ui_audit.py OUTPUT_DIR [--widths 360,390,768,1024,1440] [--screenshots 390,1440]

Writes OUTPUT_DIR/audit.json and PNG screenshots named <role>-<page>-<width>.png.
"""
import argparse
import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from selenium.webdriver.common.by import By  # noqa: E402

from tests.e2e.conftest import build_driver  # noqa: E402
from tests.support.db import TestDatabase, create_user  # noqa: E402
from tests.support.gateway import Gateway  # noqa: E402
from tests.support.pages import AuthPage, HomePage, wait  # noqa: E402
from tests.support.webserver import WebServer  # noqa: E402

PASSWORD = "Test@12345"

CHECKS_JS = r"""
const vw = document.documentElement.clientWidth;
const visible = el => { const r = el.getBoundingClientRect(); const s = getComputedStyle(el);
  return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none'; };
const name = el => (el.getAttribute('aria-label') || el.getAttribute('title') || el.textContent || '').trim();
const labelled = el => el.labels?.length || el.getAttribute('aria-label') || el.getAttribute('aria-labelledby');
const controls = [...document.querySelectorAll('input:not([type=hidden]), select, textarea')].filter(visible);
const buttons = [...document.querySelectorAll('button, a[href]')].filter(visible);
const overflow = [...document.querySelectorAll('body *')].filter(el => {
  const r = el.getBoundingClientRect(); return visible(el) && r.right > vw + 1 && getComputedStyle(el).position !== 'fixed';
}).slice(0, 8).map(el => el.id ? '#' + el.id : el.tagName.toLowerCase() + '.' + [...el.classList].join('.'));
const small = buttons.filter(el => { const r = el.getBoundingClientRect(); return r.height < 24 || r.width < 24; })
  .slice(0, 8).map(el => name(el).slice(0, 30) || el.outerHTML.slice(0, 40));
return {
  scrollWidth: document.documentElement.scrollWidth, clientWidth: vw,
  horizontalOverflow: document.documentElement.scrollWidth > vw + 1, overflowingElements: overflow,
  unlabelledControls: controls.filter(el => !labelled(el)).map(el => el.name || el.id || el.type),
  unnamedButtons: buttons.filter(el => !name(el)).length,
  smallTargets: small,
};
"""

FOCUS_JS = r"""
const el = document.querySelector(arguments[0]); if (!el) return null;
el.focus(); const s = getComputedStyle(el);
return { outlineStyle: s.outlineStyle, outlineWidth: s.outlineWidth, boxShadow: s.boxShadow };
"""


def open_auth(driver, mode):
    """Open the login/signup view via the header control even when it is hidden at small widths (audit only)."""
    driver.execute_script("document.querySelector(`.header-actions [data-open=\"${arguments[0]}\"]`).click()", mode)
    wait(driver).until(lambda d: d.find_element(By.ID, "auth-view").is_displayed())


def seed(conn):
    today = dt.date.today()
    users = {}
    users["admin"] = create_user(conn, "admin@example.test", PASSWORD, "admin", full_name="Ayesha Admin",
                                 phone="+92 300 7000001")
    users["requester"] = create_user(conn, "requester@example.test", PASSWORD, "requester", full_name="Maryam Khalid",
                                     city="Lahore", area="Johar Town", phone="+92 300 7000002")
    users["donor"] = create_user(conn, "donor@example.test", PASSWORD, "donor", full_name="Hamza Ali", blood_group="O+",
                                 city="Lahore", area="Gulberg", age=28, verified=True, availability=True,
                                 phone="+92 300 7000003")
    for i, (name, group, city) in enumerate([("Sara Ahmed", "O+", "Lahore"), ("Bilal Khan", "A-", "Lahore"),
                                             ("Zoya Iqbal", "B+", "Karachi"), ("Usman Raza", "O-", "Lahore")]):
        create_user(conn, f"donor{i}@example.test", PASSWORD, "donor", full_name=name, blood_group=group, city=city,
                    age=30, verified=i != 3, availability=i != 1, phone=f"+92 300 71000{i:02d}")
    rows = [("O+", 2, "Demo City Hospital", 2, "Urgent", "pending"), ("A+", 1, "Demo General Hospital", 4, "Normal", "contacted"),
            ("B+", 3, "Demo Medical Centre", 1, "Critical", "fulfilled")]
    for group, units, hospital, days, urgency, status in rows:
        conn.execute("insert into public.blood_requests (requester_id, blood_group, units, city, area, hospital, needed_by,"
                     " urgency, contact, public_visible, status) values (%s,%s,%s,'Lahore','Johar Town',%s,%s,%s,"
                     "'+92 300 7000002', true, %s)",
                     (users["requester"], group, units, hospital, today + dt.timedelta(days=days), urgency, status))
    conn.execute("insert into public.donation_history (donor_id, donation_date, facility, note) values "
                 "(%s, %s, 'Demo Community Blood Centre', 'Synthetic record')", (users["donor"], today - dt.timedelta(days=120)))
    return users


PAGES = {
    "public": [("home", None), ("login", "login"), ("signup", "signup")],
    "donor": [("dashboard", "dashboard"), ("requests", "requests"), ("history", "history"), ("profile", "profile")],
    "requester": [("dashboard", "dashboard"), ("find", "find"), ("create", "create"), ("myrequests", "myrequests")],
    "admin": [("dashboard", "dashboard"), ("users", "users"), ("requests", "requests"), ("analytics", "analytics")],
}
EMAILS = {"donor": "donor@example.test", "requester": "requester@example.test", "admin": "admin@example.test"}


def audit(out, widths, shot_widths):
    out.mkdir(parents=True, exist_ok=True)
    db = TestDatabase().start()
    results = []
    try:
        db.apply_all()
        with db.connect(autocommit=True) as conn:
            seed(conn)
        gw = Gateway(db.url).start()
        web = WebServer(gw.url, gw.anon_key).start()
        driver = build_driver("chrome", headless=True)
        try:
            for width in widths:
                driver.set_window_size(width, 900)
                for role, pages in PAGES.items():
                    driver.delete_all_cookies()
                    driver.get(web.url)
                    driver.execute_script("localStorage.clear()")
                    home = HomePage(driver, web.url).open().wait_ready()
                    if role != "public":
                        open_auth(driver, "login")
                        AuthPage(driver).login(EMAILS[role], PASSWORD).wait_loaded()
                    for page, target in pages:
                        if role == "public" and target:
                            home.open().wait_ready()
                            open_auth(driver, target)
                        elif role != "public":
                            driver.execute_script(
                                "document.querySelector(`#side-nav [data-page=\"${arguments[0]}\"]`).click()", target)
                            wait(driver).until(lambda d: d.find_element(By.ID, "app-content").text.strip())
                        driver.execute_script("window.scrollTo(0, 0)")
                        result = driver.execute_script(CHECKS_JS)
                        result.update({"role": role, "page": page, "width": width})
                        if width in shot_widths:
                            name = f"{role}-{page}-{width}.png"
                            driver.save_screenshot(str(out / name))
                            result["screenshot"] = name
                        results.append(result)
                    if role != "public":
                        driver.execute_script("document.getElementById('logout').click()")
            driver.set_window_size(1440, 900)
            HomePage(driver, web.url).open().wait_ready()
            focus = {sel: driver.execute_script(FOCUS_JS, sel) for sel in
                     ['.header-actions [data-open="login"]', '#main-nav a', '#contact-form input[name=name]']}
        finally:
            driver.quit()
            web.stop()
            gw.stop()
    finally:
        db.stop()
    summary = {
        "screens": len(results),
        "screens_with_horizontal_overflow": [f"{r['role']}/{r['page']}@{r['width']}" for r in results if r["horizontalOverflow"]],
        "unlabelled_controls": sorted({f"{r['role']}/{r['page']}: {c}" for r in results for c in r["unlabelledControls"]}),
        "unnamed_buttons": sum(r["unnamedButtons"] for r in results),
        "small_targets": sorted({f"{r['role']}/{r['page']}: {t}" for r in results for t in r["smallTargets"]}),
        "focus_styles": focus,
    }
    (out / "audit.json").write_text(json.dumps({"summary": summary, "results": results}, indent=1), encoding="utf-8")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("out", type=Path)
    parser.add_argument("--widths", default="360,390,768,1024,1440")
    parser.add_argument("--screenshots", default="390,1440")
    args = parser.parse_args()
    summary = audit(args.out, [int(w) for w in args.widths.split(",")], {int(w) for w in args.screenshots.split(",")})
    print(json.dumps({k: (v if not isinstance(v, list) else {"count": len(v), "examples": v[:12]}) for k, v in summary.items()},
                     indent=1))


if __name__ == "__main__":
    main()
