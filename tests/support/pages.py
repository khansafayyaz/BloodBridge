"""Selenium page objects for the BloodBridge single-page application."""
import time

from selenium.common.exceptions import StaleElementReferenceException
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait

DEFAULT_WAIT = 10


def wait(driver, timeout=DEFAULT_WAIT):
    return WebDriverWait(driver, timeout, ignored_exceptions=(StaleElementReferenceException,))


def app_state(driver):
    """Start-up state published by the app on <html data-app-state> ('starting' | 'ready'); None if unsupported."""
    return driver.execute_script("return document.documentElement.dataset.appState || null")


def click(driver, element):
    """Real user click after centring the element, so sticky headers or toasts at the viewport edge do not cover it."""
    driver.execute_script("arguments[0].scrollIntoView({block: 'center', inline: 'center', behavior: 'instant'})", element)
    wait(driver).until(lambda d: element.is_displayed() and element.is_enabled())
    element.click()


def holds_for(predicate, seconds, interval=0.1):
    """Return True if predicate() stays truthy for the whole bounded window (a stability check, not a fixed sleep)."""
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if not predicate():
            return False
        time.sleep(interval)
    return True


class BasePage:
    def __init__(self, driver, base_url=None):
        self.driver = driver
        self.base_url = base_url

    def find(self, by, value):
        return self.driver.find_element(by, value)

    def visible(self, by, value, timeout=DEFAULT_WAIT):
        return wait(self.driver, timeout).until(EC.visibility_of_element_located((by, value)))

    def clickable(self, by, value, timeout=DEFAULT_WAIT):
        return wait(self.driver, timeout).until(EC.element_to_be_clickable((by, value)))

    def is_displayed(self, by, value):
        elements = self.driver.find_elements(by, value)
        return bool(elements) and elements[0].is_displayed()

    def wait_ready(self, timeout=DEFAULT_WAIT):
        wait(self.driver, timeout).until(lambda d: app_state(d) == "ready")
        return self

    def toast_texts(self):
        return [t.text for t in self.driver.find_elements(By.CSS_SELECTOR, "#toast-region .toast")]

    def wait_toast(self, contains, timeout=DEFAULT_WAIT):
        return wait(self.driver, timeout).until(lambda d: any(contains in t for t in self.toast_texts()))


class HomePage(BasePage):
    def open(self):
        self.driver.get(self.base_url)
        return self

    def open_login(self):
        click(self.driver, self.clickable(By.CSS_SELECTOR, '.header-actions [data-open="login"]'))
        return AuthPage(self.driver)

    def open_signup(self, role=None):
        selector = f'[data-open="signup"][data-role="{role}"]' if role else '.header-actions [data-open="signup"]'
        click(self.driver, self.clickable(By.CSS_SELECTOR, selector))
        return AuthPage(self.driver)

    def stat(self, name):
        return self.find(By.ID, f"stat-{name}").text

    def public_request_cards(self):
        return self.driver.find_elements(By.CSS_SELECTOR, "#public-requests .urgent-card")


class AuthPage(BasePage):
    def login_form(self):
        return self.visible(By.ID, "login-form")

    def login(self, email, password):
        form = self.login_form()
        form.find_element(By.NAME, "email").send_keys(email)
        form.find_element(By.NAME, "password").send_keys(password)
        click(self.driver, form.find_element(By.CSS_SELECTOR, "button[type=submit], button.auth-submit"))
        return AppPage(self.driver)

    def error_text(self):
        return self.find(By.ID, "auth-error").text.strip()

    def wait_error(self, timeout=DEFAULT_WAIT):
        return wait(self.driver, timeout).until(lambda d: self.error_text() or False)

    def switch(self, mode):
        self.clickable(By.CSS_SELECTOR, f'[data-auth-mode="{mode}"]').click()
        return self

    def choose_role(self, role):
        self.clickable(By.CSS_SELECTOR, f'[data-role-choice="{role}"]').click()
        return self

    def fill_signup(self, **fields):
        form = self.visible(By.ID, "signup-form")
        for name, value in fields.items():
            element = form.find_element(By.NAME, name)
            if element.tag_name == "select":
                Select(element).select_by_value(value)
            elif element.get_attribute("type") == "checkbox":
                if bool(value) != element.is_selected():
                    click(self.driver, element)
            else:
                element.clear()
                element.send_keys(str(value))
        return form

    def submit_signup(self):
        click(self.driver, self.find(By.CSS_SELECTOR, "#signup-form button.auth-submit"))


class AppPage(BasePage):
    def wait_loaded(self, timeout=DEFAULT_WAIT):
        self.visible(By.ID, "app-view", timeout)
        return self

    def page_name(self):
        return self.find(By.ID, "page-name").text

    def nav_labels(self):
        return [b.text.strip() for b in self.driver.find_elements(By.CSS_SELECTOR, "#side-nav button")]

    def go(self, page):
        click(self.driver, self.clickable(By.CSS_SELECTOR, f'#side-nav [data-page="{page}"]'))
        return self

    def content(self):
        return self.find(By.ID, "app-content")

    def logout(self):
        click(self.driver, self.clickable(By.ID, "logout"))
        return HomePage(self.driver)
