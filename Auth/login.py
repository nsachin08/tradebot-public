import json
from time import sleep
from urllib.parse import parse_qs, urlparse

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from Auth.credentials_manager import load_credentials
from Auth.emailOtp import get_otp_from_email
from utils.queueLogger import logger

# environment variables
phone_number = load_credentials("phone_number")
password = load_credentials("password")
email = load_credentials("email")
email_password = load_credentials("email_password")
chrome_driver_path = load_credentials("chrome_driver_path")
cookies_file = load_credentials("cookies_file")


def load_cookies_from_json(cookies_file, driver):
    """Loads cookies from a JSON file into the browser session."""
    try:
        with open(cookies_file, "r") as f:
            cookies = json.load(f)
            for cookie in cookies:
                driver.add_cookie(cookie)
            logger.info(f"Cookies loaded successfully from {cookies_file}")
    except Exception as e:
        logger.info(f"Error loading cookies: {e}")


def cookies_available(cookies_file):
    """Checks if the cookies file exists and contains valid cookies."""
    try:
        with open(cookies_file, "r") as f:
            cookies = json.load(f)
            if cookies:
                return True
            else:
                return False
    except FileNotFoundError:
        logger.info(f"{cookies_file} not found!")
        return False


def open_browser(login_url):
    try:
        # path to chromdriver
        service = Service(executable_path=chrome_driver_path)
        driver = webdriver.Chrome(service=service)
        # Open the login URL in the browser
        driver.get(login_url)
        logger.info(f"Successfully opened URL: {login_url}")
        if cookies_available(cookies_file):
            load_cookies_from_json(cookies_file, driver)
            driver.refresh()  # Refresh the page to apply the cookies
            logger.info("Cookies applied and page refreshed.")

        password_input = WebDriverWait(driver, 10).until(
            EC.visibility_of_element_located(
                (By.XPATH, "//fieldset[.//label[contains(text(), 'Password')]]//input")
            )
        )
        password_input.send_keys(password)

        sign_in_button = WebDriverWait(driver, 20).until(
            EC.element_to_be_clickable(
                (By.XPATH, "//button[contains(text(), 'Sign In')]")
            )
        )
        sign_in_button.click()
        logger.info("Sign In button clicked!")

        sleep(30)

        otp = get_otp_from_email(
            email,
            email_password,
            load_credentials("sender"),
            load_credentials("subject"),
        )

        logger.info(f"OTP extracted from email: {otp}")

        otp_container = WebDriverWait(driver, 20).until(
            EC.visibility_of_element_located(
                (By.XPATH, "//div[@class='_2yKdmlQmGuVaNr_msI8kV_']//input")
            )
        )
        logger.info("OTP input container found!")

        # Input the OTP
        otp_container.send_keys(otp)
        logger.info("OTP entered successfully!")

        submit_button = WebDriverWait(driver, 20).until(
            EC.element_to_be_clickable(
                (By.XPATH, "//button[contains(text(), 'Submit')]")
            )
        )
        submit_button.click()

        sleep(5)

        # Fetch the new URL
        new_url = driver.current_url
        logger.info(f"New URL: {new_url}")

        # Parse the URL to extract the requestToken
        parsed_url = urlparse(new_url)
        query_params = parse_qs(parsed_url.query)
        request_token = query_params.get("requestToken", [None])[0]

        # logger.info and save the requestToken
        if request_token:
            logger.info(f"Request Token: {request_token}")
        else:
            logger.info("Request Token not found in the URL!")

        return request_token

    except Exception as e:
        logger.info(f"Error occurred while opening the URL: {e}")
        driver.quit()

    finally:
        driver.quit()
        logger.info("Closed Browser Succeesfully")


# open_browser(login_url= login_url)
