import pandas as pd
import socket
import requests
import ssl
import time
from datetime import datetime
from selenium import webdriver
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.common.by import By
from seleniumwire.webdriver import Chrome
import concurrent.futures

def check_dns(domain):
    """Check if DNS resolves for the domain."""
    try:
        socket.gethostbyname(domain)
        return True
    except Exception as e:
        print(f"An unexpected error occurred in check_dns: {e}")
        return False

def check_ssl_certificate(domain):
    """Check if the SSL certificate is valid and not expired."""
    try:
        ctx = ssl.create_default_context()

        with ctx.wrap_socket(socket.socket(), server_hostname=domain) as s:
            s.settimeout(5)
            s.connect((domain, 443))

            cert = s.getpeercert()
            exp_date = datetime.strptime(cert['notAfter'], '%b %d %H:%M:%S %Y %Z')
            return exp_date > datetime.now()

    except Exception as e:
        print(f"An unexpected error occurred in check_ssl_certificate: {e}")
        return False

def check_http_response(domain):
    """Check HTTP status codes and redirect history."""
    try:
        response = requests.get(domain, timeout=10, allow_redirects=True)
        return response.status_code, len(response.history), response.url
    except requests.RequestException as e:
        print(f"An unexpected error occurred in check_http_response: {e}")
        return None, None, None

def wait_for_redirects(driver, timeout=10, interval=0.5):
    """
    Wait for the browser to finish redirecting by comparing the current URL over time.
    Args:
        driver: The Selenium WebDriver instance.
        timeout: Maximum time to wait (in seconds).
        interval: Time to wait between checks (in seconds).
    Returns:
        final_url: The final URL after all redirects.
    """
    end_time = time.time() + timeout
    last_url = driver.current_url

    while time.time() < end_time:
        time.sleep(interval)
        current_url = driver.current_url
        if current_url == last_url:
            return current_url
        last_url = current_url

    raise TimeoutError("Timeout while waiting for redirects to complete.")


def check_selenium(domain):
    chromedriver_path = "C:\Code\chromedriver-win64\chromedriver-win64\chromedriver.exe"  # Update this pathṇ
    options = Options()
    options.add_argument("--log-level=3")
    options.add_argument("--headless")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")

    try:
        service = ChromeService(executable_path=chromedriver_path)
        driver = Chrome(service=service, options=options)

        driver.get(domain)

        final_url = wait_for_redirects(driver)
        redirect_count = 0
        final_status_code = None

        for request in driver.requests:
            if request.response:
                if 300 <= request.response.status_code < 400:
                    redirect_count += 1
                if request.url == final_url:
                    final_status_code = request.response.status_code

        driver.quit()

        return final_status_code, redirect_count, final_url

    except Exception as e:
        print(f"An unexpected error occurred in check_selenium: {e}")
        try:
            driver.quit()
        except:
            pass
        return None, None, None


def run_checks(domain):
    """Run all checks for a given domain."""
    dns = check_dns(domain)
    ssl_valid = check_ssl_certificate(domain)
    if ssl_valid:
        domain = f"https://{domain}"
    else:
        domain = f"http://{domain}"
    http_code, redirect_count, final_url = check_http_response(domain)
    selenium_code, selenium_redirect, selenium_url = check_selenium(domain)

    return {
        "Domain": domain,
        "Dns_Resolve": dns,
        "Ssl_Valid": ssl_valid,
        "Http_Status_Code": http_code,
        "Redirect_Count": redirect_count,
        "Final_Url": final_url,
        "Selenium_Status_Code": selenium_code,
        "Selenium_Redirect_Count": selenium_redirect,
        "Selenium_Final_Url": selenium_url,
    }

def check_status_parallel(test_data, eval_len=None):
    eval_len = eval_len if eval_len else len(test_data)
    results = []

    with concurrent.futures.ThreadPoolExecutor() as executor:
        results = list(executor.map(run_checks, test_data['Domain'][:eval_len]))

    result_df = pd.DataFrame(results)
    return result_df

if __name__ == "__main__":
    test_data_path = "C:\Code\check.csv"

    test_data = pd.read_csv(test_data_path)

    log_data = check_status_parallel(test_data)

    log_data.to_csv('log_data_parallel.csv', index=False)


def log_to_prediction(log_data):
    return pd.DataFrame({"Status": [None] * len(log_data)})

def eval_score(test_data, predicted_status, eval_len=None):
    """Evaluates the score by comparing the actual and predicted status."""
    eval_len = eval_len if eval_len else len(test_data)

    # Ensure both test_data and predicted_status have the same number of rows
    if len(test_data) != len(predicted_status):
        raise ValueError("The length of test_data and predicted_status must be the same.")

    correct_count = (test_data.loc[:eval_len-1, ["Status"]]
                     == predicted_status.loc[:eval_len-1, ["Status"]]).sum().iloc[0]

    print(f"Score: {correct_count}/{eval_len} =", end=" ")
    return round(correct_count / eval_len * 100, 2)
