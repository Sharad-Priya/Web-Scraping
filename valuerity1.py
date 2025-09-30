import requests
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.chrome.options import Options
import time
import re
import pandas as pd  # For exporting to Excel

# Set up Selenium WebDriver
chrome_options = Options()
chrome_options.add_argument("--headless")  # Run in headless mode
chrome_driver_path = "C:\\Code\\chromedriver-win64\\chromedriver-win64\\chromedriver.exe"  # Replace with your path
service = Service(chrome_driver_path)
driver = webdriver.Chrome(service=service, options=chrome_options)

companies = {
    "Lone Star Blower": "https://lonestarblower.com/",
    "Great American Coil": "https://www.greatamericancoil.com/",
    "Geotex Engineering": "https://geotex-engineering.com/",
    "Air Relief Technologies": "https://airrelief.com/",
    "Superior Threaded Products": "https://stphou.com/"
}

def search_company_info(company, website):
    company_info = {
        "Company Name": company,
        "Website": website,
        "LinkedIn Page": None,
        "Description": None,
        "Headquarters": None,
        "Total Revenue (USDm)": None,
        "EBITDA (USDm)": None,
        "# Employees": None,
        "Key Products/Solutions": None,
        "Key End Use Industries": None,
        "Key Clients": None,
        "Certifications": None,
        "Trade Licenses": None,
        "Company USP": None,
        "Ownership": None,
        "CEO/Board": None,
        "CEO/Board LinkedIn": None,
        "Phone/Mail ID": None
    }

    try:
        driver.get(website)
        time.sleep(3)
    except Exception as e:
        print(f"Error accessing website for {company}: {e}")
        return company_info

    # Meta description
    try:
        description = driver.find_element(By.XPATH, '//meta[@name="description"]')
        company_info["Description"] = description.get_attribute('content')
    except:
        pass

    # Get page source content
    page_content = driver.page_source.lower()

    # Extract phone and email
    phone_match = re.findall(r'\(?\+?[0-9]*\)?[0-9_\- \(\)]{7,}', page_content)
    email_match = re.findall(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b', page_content)

    if phone_match:
        company_info["Phone/Mail ID"] = phone_match[0]
    if email_match:
        company_info["Phone/Mail ID"] = email_match[0]

    if "headquarters" in page_content:
        company_info["Headquarters"] = "Mentioned on website"

    # Revenue and employees
    revenue_match = re.search(r'(revenue|sales).*?(\d+[\d,\.]*)\s*(million|billion|usd)?', page_content)
    if revenue_match:
        company_info["Total Revenue (USDm)"] = revenue_match.group(2)

    employees_match = re.search(r'(employees|staff).*?(\d+[\d,]*)', page_content)
    if employees_match:
        company_info["# Employees"] = employees_match.group(2)

    # LinkedIn
    try:
        linkedin = driver.find_element(By.XPATH, '//a[contains(@href, "linkedin.com/company")]')
        company_info["LinkedIn Page"] = linkedin.get_attribute('href')
    except:
        pass

    return company_info

# Collect data for all companies
all_data = []
for company, website in companies.items():
    info = search_company_info(company, website)
    all_data.append(info)
    print(f"\nCollected data for {company}")
    time.sleep(2)

# Export to Excel
df = pd.DataFrame(all_data)
df.to_excel("company_info_output.xlsx", index=False)
print("\n✅ Data saved to company_info_output.xlsx")

# Close browser
driver.quit()
