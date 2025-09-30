import pandas as pd
import socket
import ssl
import time
from datetime import datetime
import requests
from selenium import webdriver
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from seleniumwire.webdriver import Chrome
from concurrent.futures import ThreadPoolExecutor  # Import ThreadPoolExecutor

# Global Cache Dictionaries
dns_cache = {}
ssl_cache = {}

# Global WebDriver instance
driver = None

def initialize_selenium_driver():
    """Initialize a single Selenium WebDriver instance."""
    global driver
    if driver is None:
        chromedriver_path = "C:\\Code\\chromedriver-win64\\chromedriver-win64\\chromedriver.exe"  # Update this path
        options = Options()
        options.add_argument("--log-level=3")
        options.add_argument("--headless")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        
        service = ChromeService(executable_path=chromedriver_path)
        driver = Chrome(service=service, options=options)
    
def check_dns(domain):
    """Check if DNS resolves for the domain with caching."""
    if domain in dns_cache:
        return dns_cache[domain]
    
    try:
        socket.gethostbyname(domain)
        dns_cache[domain] = True
        return True
    except Exception as e:
        dns_cache[domain] = False
        print(f"DNS Error for {domain}: {e}")
        return False

def check_ssl_certificate(domain):
    """Check if SSL certificate is valid with caching."""
    if domain in ssl_cache:
        return ssl_cache[domain]
    
    try:
        ctx = ssl.create_default_context()
        with ctx.wrap_socket(socket.socket(), server_hostname=domain) as s:
            s.settimeout(5)
            s.connect((domain, 443))
            cert = s.getpeercert()
            exp_date = datetime.strptime(cert['notAfter'], '%b %d %H:%M:%S %Y %Z')
            ssl_valid = exp_date > datetime.now()
            ssl_cache[domain] = ssl_valid
            return ssl_valid
    except Exception as e:
        ssl_cache[domain] = False
        print(f"SSL Error for {domain}: {e}")
        return False

def check_http_response(domain):
    """Check HTTP status code, redirect history, and final URL."""
    try:
        response = requests.get(domain, timeout=10, allow_redirects=True)
        return response.status_code, len(response.history), response.url
    except requests.RequestException as e:
        print(f"HTTP Error for {domain}: {e}")
        return None, None, None

def wait_for_redirects(driver, timeout=10, interval=0.5):
    """Wait for browser redirects to finish."""
    end_time = time.time() + timeout
    last_url = driver.current_url
    while time.time() < end_time:
        time.sleep(interval)
        current_url = driver.current_url
        if current_url == last_url:
            return current_url
        last_url = current_url
    raise TimeoutError("Timeout waiting for redirects.")

def check_selenium(domain):
    """Check selenium for status code and redirect count using the shared WebDriver."""
    initialize_selenium_driver()  # Initialize the WebDriver once if not already done
    try:
        driver.get(domain)
        final_url = wait_for_redirects(driver)
        redirect_count = 0
        final_status_code = None
        for request in driver.requests:
            if request.response and 300 <= request.response.status_code < 400:
                redirect_count += 1
            if request.url == final_url:
                final_status_code = request.response.status_code
        return final_status_code, redirect_count, final_url
    except Exception as e:
        print(f"Selenium Error for {domain}: {e}")
        return None, None, None

def determine_status(domain, dns, ssl_valid, http_code, redirect_count, selenium_code, selenium_redirect, final_url, selenium_final_url):
    """Determine the operational status based on the checks."""
    # Priority: Check Selenium for redirect first
    if selenium_final_url != domain:
        return "Redirecting"
    
    # Check for DNS, SSL, and HTTP status
    if not dns or not ssl_valid or (http_code is None or http_code >= 400):
        return "Non-Operational"
    
    # Handle redirects based on HTTP status
    if redirect_count > 0 and final_url != domain:
        return "Redirecting"

    # If all checks pass
    return "Operational"

def run_checks(domain):
    """Run all checks for a given domain and return results."""
    dns = check_dns(domain)
    ssl_valid = check_ssl_certificate(domain)
    if ssl_valid:
        domain_url = f"https://{domain}"
    else:
        domain_url = f"http://{domain}"
    
    http_code, redirect_count, final_url = check_http_response(domain_url)
    selenium_code, selenium_redirect, selenium_url = check_selenium(domain_url)

    # Determine the operational status using the selenium final URL
    status = determine_status(domain, dns, ssl_valid, http_code, redirect_count, selenium_code, selenium_redirect, final_url, selenium_url)

    return {
        "Domain": domain_url,
        "Dns_Resolve": dns,
        "Ssl_Valid": ssl_valid,
        "Http_Status_Code": http_code,
        "Redirect_Count": redirect_count,
        "Final_Url": final_url,
        "Selenium_Status_Code": selenium_code,
        "Selenium_Redirect_Count": selenium_redirect,
        "Selenium_Final_Url": selenium_url,
        "Status": status
    }

def check_status_parallel(test_data, eval_len=None):
    """Run checks in parallel using ThreadPoolExecutor."""
    eval_len = eval_len if eval_len else len(test_data)
    results = []

    with ThreadPoolExecutor() as executor:
        results = list(executor.map(run_checks, test_data['Domain'][:eval_len]))

    result_df = pd.DataFrame(results)
    return result_df

if __name__ == "__main__":
    test_data_path = "C:\\Code\\check.csv"
    test_data = pd.read_csv(test_data_path)

    log_data = check_status_parallel(test_data)

    log_data.to_csv('log_data_optimized1.csv', index=False)

    # Close the driver after all tasks are completed
    if driver:
        driver.quit()

def log_to_prediction(log_data):
    return pd.DataFrame({"Status": [None] * len(log_data)})

def eval_score(test_data, predicted_status, eval_len=None):
    """Evaluates the score by comparing the actual and predicted status."""
    eval_len = eval_len if eval_len else len(test_data)
    if len(test_data) != len(predicted_status):
        raise ValueError("The length of test_data and predicted_status must be the same.")

    correct_count = (test_data.loc[:eval_len-1, ["Status"]] == predicted_status.loc[:eval_len-1, ["Status"]]).sum().iloc[0]
    print(f"Score: {correct_count}/{eval_len} = {round(correct_count / eval_len * 100, 2)}%")
    return round(correct_count / eval_len * 100, 2)
