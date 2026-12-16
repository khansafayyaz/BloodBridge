
"""Original Selenium suite (SQE report ST-01..ST-06 / test-case CSV TC01..TC06).

Assertions are unchanged from the original tests. The application is served by the managed test web server against
the isolated backend (see tests/conftest.py), instead of a manually started Live Server and the production project.
"""
import pytest

from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

pytestmark = [pytest.mark.e2e, pytest.mark.smoke]


def test_homepage_opens(driver, base_url):
    """TC01 / ST-01"""
    driver.get(base_url)

    assert "Blood Bridge" in driver.title


def test_login_button_opens_form(driver, base_url):
    """TC02 / ST-02 (FR-01)"""
    driver.get(base_url)

    driver.find_element(
        By.CSS_SELECTOR, '[data-open="login"]'
    ).click()

    form = WebDriverWait(driver, 10).until(
        EC.visibility_of_element_located(
            (By.ID, "login-form")
        )
    )

    assert form.is_displayed()


def test_signup_button_opens_form(driver, base_url):
    """TC03 / ST-03"""
    driver.get(base_url)

    driver.find_element(
        By.CSS_SELECTOR, '[data-open="signup"]'
    ).click()

    assert driver.find_element(
        By.ID, "signup-form"
    ).is_displayed()


def test_empty_login_validation(driver, base_url):
    """TC04 / ST-04 (FR-01)"""
    driver.get(base_url)

    driver.find_element(
        By.CSS_SELECTOR, '[data-open="login"]'
    ).click()

    email = driver.find_element(
        By.NAME, "email"
    )

    assert email.get_attribute("required") is not None


def test_forgot_password_form(driver, base_url):
    """TC05 / ST-05 (IMP-01)"""
    driver.get(base_url)

    driver.find_element(
        By.CSS_SELECTOR, '[data-open="login"]'
    ).click()

    driver.find_element(
        By.CSS_SELECTOR, '[data-auth-mode="forgot"]'
    ).click()

    assert driver.find_element(
        By.ID, "forgot-form"
    ).is_displayed()

def test_invalid_login(driver, base_url):
    """TC06 / ST-06 (FR-01, DEF-01)"""
    driver.get(base_url)

    driver.find_element(By.CSS_SELECTOR, '[data-open="login"]').click()

    login_form = WebDriverWait(driver, 10).until(
        EC.visibility_of_element_located((By.ID, "login-form"))
    )

    login_form.find_element(By.NAME, "email").send_keys("invalid@example.com")
    login_form.find_element(By.NAME, "password").send_keys("WrongPassword123")

    submit_button = login_form.find_element(By.TAG_NAME, "button")
    submit_button.click()

    error = WebDriverWait(driver, 15).until(
        EC.visibility_of_element_located((By.ID, "auth-error"))
    )

    WebDriverWait(driver, 15).until(
        lambda d: error.text.strip() != ""
    )

    assert error.text.strip() != ""
   