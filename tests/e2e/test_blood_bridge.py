
import pytest
import os

from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

# URL of the locally served web/ directory, e.g.
#   python -m http.server 5500 --bind 127.0.0.1 --directory web
BASE_URL = os.environ.get("BLOODBRIDGE_BASE_URL", "http://127.0.0.1:5500/")


def test_homepage_opens(driver):
    driver.get(BASE_URL)

    assert "Blood Bridge" in driver.title


def test_login_button_opens_form(driver):
    driver.get(BASE_URL)

    driver.find_element(
        By.CSS_SELECTOR, '[data-open="login"]'
    ).click()

    form = WebDriverWait(driver, 10).until(
        EC.visibility_of_element_located(
            (By.ID, "login-form")
        )
    )

    assert form.is_displayed()


def test_signup_button_opens_form(driver):
    driver.get(BASE_URL)

    driver.find_element(
        By.CSS_SELECTOR, '[data-open="signup"]'
    ).click()

    assert driver.find_element(
        By.ID, "signup-form"
    ).is_displayed()


def test_empty_login_validation(driver):
    driver.get(BASE_URL)

    driver.find_element(
        By.CSS_SELECTOR, '[data-open="login"]'
    ).click()

    email = driver.find_element(
        By.NAME, "email"
    )

    assert email.get_attribute("required") is not None


def test_forgot_password_form(driver):
    driver.get(BASE_URL)

    driver.find_element(
        By.CSS_SELECTOR, '[data-open="login"]'
    ).click()

    driver.find_element(
        By.CSS_SELECTOR, '[data-auth-mode="forgot"]'
    ).click()

    assert driver.find_element(
        By.ID, "forgot-form"
    ).is_displayed()

@pytest.mark.live_backend
def test_invalid_login(driver):
    driver.get(BASE_URL)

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
   