"""EconLit EBSCOhost Metadata Extraction Pipeline.

Interactive 5-stage CLI for exporting bibliographic metadata (.ris) from
EBSCOhost's EconLit with Full Text database, retrieving export ZIP links via
IMAP, and consolidating .ris files across publication year ranges.

Shared strictly for academic research and replicability. Users must supply
their own authorized institutional EBSCOhost login URL, credentials, and
IMAP-compatible email configuration (via environment variables or runtime
prompts).
"""

from datetime import datetime
import email
from email.utils import parseaddr
import getpass
import imaplib
import os
import re
import shutil
import tempfile
import time
import zipfile

import requests
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait


DEFAULT_DOWNLOAD_DIR = os.path.join(".", "output", "ebscohost_downloads")


def _prompt_setting(env_key, prompt_text, secret=False, allow_empty=False, default_value=""):
    """Read a setting from an environment variable or prompt the user interactively."""
    env_val = os.getenv(env_key)
    if env_val is not None and (env_val.strip() != "" or allow_empty):
        return env_val.strip()

    while True:
        val = getpass.getpass(prompt_text) if secret else input(prompt_text)
        val = val.strip()
        if val:
            return val
        if allow_empty:
            return default_value
        print("Input cannot be empty. Please try again.")


def create_driver(chromedriver_path=""):
    """Initialize a Chrome WebDriver, using Selenium Manager when path is blank."""
    if chromedriver_path:
        service = Service(executable_path=chromedriver_path)
        return webdriver.Chrome(service=service)
    return webdriver.Chrome()


def login_ebscohost(driver, ebsco_login_url, userid, password):
    """Navigate to the institutional EBSCOhost portal, sign in, and reject cookies."""
    driver.get(ebsco_login_url)

    username_field = WebDriverWait(driver, 10).until(
        EC.presence_of_element_located((By.ID, "username"))
    )
    username_field.send_keys(userid)

    password_field = driver.find_element(By.ID, "password")
    password_field.send_keys(password)
    password_field.send_keys(Keys.RETURN)

    reject_button = WebDriverWait(driver, 10).until(
        EC.presence_of_element_located((By.CLASS_NAME, "osano-cm-denyAll"))
    )
    reject_button.click()


def submit_export_email(driver, email_from, email_for_export):
    """Trigger EBSCOhost email export for the current search results and return to search."""
    share_button = WebDriverWait(driver, 10).until(
        EC.element_to_be_clickable(
            (By.ID, "ctl00_ctl00_MainContentArea_MainContentArea_lnkAlertSaveShare")
        )
    )
    share_button.click()

    link_text = "E-mail a link to download exported results"
    email_link = WebDriverWait(driver, 10).until(
        EC.element_to_be_clickable((By.XPATH, f"//a[contains(text(), '{link_text}')]"))
    )
    email_link.click()

    email_from_field = WebDriverWait(driver, 10).until(
        EC.presence_of_element_located(
            (By.ID, "ctl00_ctl00_MainContentArea_MainContentArea_ctl00_edtEmailFrom")
        )
    )
    email_from_field.clear()
    email_from_field.send_keys(email_from)

    email_to_field = driver.find_element(
        By.ID, "ctl00_ctl00_MainContentArea_MainContentArea_ctl00_edtEmailAddress"
    )
    email_to_field.clear()
    email_to_field.send_keys(email_for_export)

    driver.find_element(
        By.ID, "ctl00_ctl00_MainContentArea_MainContentArea_ctl00_radFormatDirectExport"
    ).click()
    driver.find_element(
        By.ID, "ctl00_ctl00_MainContentArea_MainContentArea_ctl00_btnSubmit"
    ).click()

    continue_button = WebDriverWait(driver, 10).until(
        EC.element_to_be_clickable(
            (By.ID, "ctl00_ctl00_MainContentArea_MainContentArea_ctrlConfirmation_btnSubmit")
        )
    )
    continue_button.click()
    time.sleep(1)

    advanced_search_button = WebDriverWait(driver, 10).until(
        EC.element_to_be_clickable((By.ID, "advanced"))
    )
    advanced_search_button.click()


def main_menu():
    """Display the interactive workflow menu."""
    print("")
    print(
        "===== Main Menu (Recommended sequence: 1 -> 2 -> 3 -> 4 -> 5) ====="
    )
    print("1   Open EconLit with Full Text database on EBSCOhost")
    print("2   (~5-10 mins) Export metadata for 1886-1987 (< 25,000 results/year)")
    print("3   (~60-90 mins) Export quarterly/monthly/PT-filtered data from a year range")
    print("4   (~15-30 mins) Download and extract .ris files from @ebsco.com export emails")
    print("5   (~5 mins) Concatenate .ris files within a year range into a single file")


def function_1(config):
    """Verify institutional authentication and access to EBSCOhost EconLit."""
    start_time = time.time()
    print("You selected to open EconLit with Full Text database on EBSCOhost.")

    driver = create_driver(config["chromedriver_path"])
    login_ebscohost(
        driver,
        config["ebsco_login_url"],
        config["userid"],
        config["password"],
    )

    print("Check the new Chrome window. You should now be on EBSCOhost.")
    formatted_time = time.strftime("%H:%M:%S", time.gmtime(time.time() - start_time))
    print(f"Time elapsed: {formatted_time}")


def function_2(config):
    """Export bibliographic records for 1886-1987 in batched and yearly queries."""
    start_time = time.time()
    print("You selected to export data from 1886-1987.")

    driver = create_driver(config["chromedriver_path"])
    login_ebscohost(
        driver,
        config["ebsco_login_url"],
        config["userid"],
        config["password"],
    )
    email_for_export = config["email_for_export"]

    def process_year(year):
        try:
            print(f"Start processing for year {year}")
            time.sleep(0.5)

            search_box = WebDriverWait(driver, 10).until(
                EC.element_to_be_clickable((By.ID, "Searchbox1"))
            )
            search_box.clear()
            time.sleep(0.5)

            year_from_field = WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((By.ID, "common_DT1_FromYear"))
            )
            year_from_field.clear()
            year_from_field.send_keys(str(year))

            year_to_field = driver.find_element(By.ID, "common_DT1_ToYear")
            year_to_field.clear()
            year_to_field.send_keys(str(year))

            driver.find_element(By.ID, "SearchButton").click()
            submit_export_email(driver, f"support_{year}@ebsco.com", email_for_export)
            print(f"Completed processing for year {year}")

        except Exception as e:
            print(f"Error processing year {year}: {e}")
            raise

    def refresh_and_retry(year, max_retries=3):
        retries = 0
        while retries < max_retries:
            try:
                process_year(year)
                return
            except Exception:
                retries += 1
                print(f"Retry {retries}/{max_retries} for year {year}...")
                driver.refresh()
                time.sleep(3)
        print(f"Failed to process year {year} after {max_retries} retries.")
        raise RuntimeError(f"Max retries reached for year {year}. Returning to main menu.")

    # Multi-year batches prior to 1967 remain under the 25,000-record export limit
    for year_start, year_end in [(1886, 1942), (1943, 1957), (1958, 1966)]:
        print(f"Start processing for year {year_start} - {year_end}")
        year_from_field = WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.ID, "common_DT1_FromYear"))
        )
        year_from_field.clear()
        year_from_field.send_keys(str(year_start))

        year_to_field = driver.find_element(By.ID, "common_DT1_ToYear")
        year_to_field.clear()
        year_to_field.send_keys(str(year_end))

        driver.find_element(By.ID, "SearchButton").click()
        submit_export_email(driver, f"support_{year_start}-{year_end}@ebsco.com", email_for_export)
        print(f"Completed processing for year {year_start} - {year_end}")

    # 1987 is the final year under 25,000 results; range ends before 1988
    try:
        for year in range(1967, 1988):
            refresh_and_retry(year)
    except RuntimeError as e:
        print(e)
        print("Returning to the main menu...")
        return

    print("Check your email. Exports for 1886-1987 have been requested.")
    formatted_time = time.strftime("%H:%M:%S", time.gmtime(time.time() - start_time))
    print(f"Time elapsed: {formatted_time}")


def function_3(config):
    """Export high-volume years using adaptive quarterly -> monthly -> PT splitting."""
    start_time = time.time()
    print("You selected to export quarterly/monthly data from a specific period.")
    print("Please enter the start and end years (end year is exclusive, e.g. 2026 covers up to 2025).")
    start_year = int(input("1/2 Start year (recommended=1988, max=2100): "))
    end_year = int(input("2/2 End year exclusive (e.g. 2026, max=2100): "))
    print("This may take 1-1.5 hours; you can leave it running in the background.")

    driver = create_driver(config["chromedriver_path"])
    login_ebscohost(
        driver,
        config["ebsco_login_url"],
        config["userid"],
        config["password"],
    )
    email_for_export = config["email_for_export"]

    def process_quarter(year, start_month, end_month, retry_quarters=0):
        try:
            print(f"Start processing for {year}, months {start_month}-{end_month}")

            search_box = WebDriverWait(driver, 10).until(
                EC.element_to_be_clickable((By.ID, "Searchbox1"))
            )
            search_box.clear()
            time.sleep(0.5)

            year_from_field = driver.find_element(By.ID, "common_DT1_FromYear")
            year_from_field.clear()
            year_from_field.send_keys(str(year))

            year_to_field = driver.find_element(By.ID, "common_DT1_ToYear")
            year_to_field.clear()
            year_to_field.send_keys(str(year))

            Select(driver.find_element(By.ID, "common_DT1")).select_by_value(
                f"{start_month:02d}"
            )
            Select(driver.find_element(By.ID, "common_DT1_ToMonth")).select_by_value(
                f"{end_month:02d}"
            )

            driver.find_element(
                By.ID, "ctl00_ctl00_MainContentArea_MainContentArea_ctrlLimiters_btnSearch"
            ).click()
            time.sleep(1)

            if "No results were found" in driver.page_source:
                print(f"No results found for {year}, months {start_month}-{end_month}.")
                if retry_quarters < 4:
                    return "retry_next_quarter"
                WebDriverWait(driver, 10).until(
                    EC.element_to_be_clickable((By.ID, "advanced"))
                ).click()
                return False

            if "E-mail a link to download exported results (up to 25000)" in driver.page_source:
                print(
                    f"Results exceed 25000 for {year}, months {start_month}-{end_month}. Switching to monthly export."
                )
                WebDriverWait(driver, 10).until(
                    EC.element_to_be_clickable((By.ID, "advanced"))
                ).click()
                return "monthly"

            quarter = (start_month - 1) // 3 + 1
            if end_month - start_month == 2:
                email_from = f"support_{year}Q{quarter}@ebsco.com"
            else:
                email_from = f"support_{year}Q{quarter}M{start_month:02d}@ebsco.com"

            submit_export_email(driver, email_from, email_for_export)
            print(f"Completed processing for {year}, months {start_month}-{end_month}")
            time.sleep(0.5)
            return True

        except Exception as e:
            print(f"Error processing {year}, months {start_month}-{end_month}: {e}")
            if "Results exceed 25000" in str(e):
                return "pt_filter"
            return False

    no_result_count = 0
    for year in range(start_year, end_year):
        result = False
        for quarter in range(1, 5):
            start_month = (quarter - 1) * 3 + 1
            end_month = start_month + 2

            result = process_quarter(year, start_month, end_month, no_result_count)

            if result == "monthly":
                print(f"Processing each month individually for {year} Q{quarter}.")
                for month in range(start_month, end_month + 1):
                    month_result = process_quarter(year, month, month)

                    if month_result == "monthly":
                        print(f"Still exceeding 25000 for {year} month {month}, applying PT filter.")
                        for filter_value, suffix in [
                            ("PT Journal Article", "PTisJA"),
                            ("PT * NOT PT Journal Article", "PTisntJA"),
                        ]:
                            print(f"Applying filter: {filter_value} for {year} month {month}")

                            search_box = WebDriverWait(driver, 10).until(
                                EC.element_to_be_clickable((By.ID, "Searchbox1"))
                            )
                            search_box.clear()
                            search_box.send_keys(filter_value)
                            time.sleep(0.5)

                            year_from_field = driver.find_element(By.ID, "common_DT1_FromYear")
                            year_from_field.clear()
                            year_from_field.send_keys(str(year))

                            year_to_field = driver.find_element(By.ID, "common_DT1_ToYear")
                            year_to_field.clear()
                            year_to_field.send_keys(str(year))

                            Select(driver.find_element(By.ID, "common_DT1")).select_by_value(
                                f"{month:02d}"
                            )
                            Select(driver.find_element(By.ID, "common_DT1_ToMonth")).select_by_value(
                                f"{month:02d}"
                            )

                            driver.find_element(By.ID, "SearchButton").click()
                            time.sleep(1)

                            email_from = (
                                f"support_{year}Q{(month - 1) // 3 + 1}M{month:02d}{suffix}@ebsco.com"
                            )
                            submit_export_email(driver, email_from, email_for_export)
                            print(
                                f"Completed processing for {year}, month {month}, PT_filter = {suffix}"
                            )
                            time.sleep(1)
                        continue

                    elif not month_result:
                        print(f"Process for {year} month {month} failed, stopping the loop.")
                        break

            elif result == "retry_next_quarter":
                no_result_count += 1
                if no_result_count >= 4:
                    user_input = input(
                        f"No results found for 4 consecutive quarters starting {year}Q{quarter}. Stop? (Y/N): "
                    )
                    if user_input.lower() == "y":
                        break
                continue

            elif not result:
                print(f"Process for {year} Q{quarter} failed, stopping the loop.")
                break

        if not result:
            retries = 0
            max_retries = 3
            while retries < max_retries:
                try:
                    print(
                        f"Retry {retries}/{max_retries} for year {year}, months {start_month}-{end_month}..."
                    )
                    driver.refresh()
                    time.sleep(5)
                    retry_res = process_quarter(year, start_month, end_month, no_result_count)
                    if retry_res:
                        break
                except Exception:
                    pass
                retries += 1
            else:
                print(f"Failed to process year {year} after {max_retries} retries.")
                break

    formatted_time = time.strftime("%H:%M:%S", time.gmtime(time.time() - start_time))
    print(f"Time elapsed: {formatted_time}")


def function_4(config):
    """Fetch EBSCOhost export links over IMAP, download ZIPs, and extract .ris files."""
    start_time = time.time()
    print("You selected to download and extract .ris files from export emails.")

    email_password = _prompt_setting(
        "IMAP_PASSWORD",
        "1/3 Email password / app password: ",
        secret=True,
    )
    imap_server = _prompt_setting(
        "IMAP_SERVER",
        "2/3 IMAP server address (e.g. imap.example.com): ",
    )
    download_dir = _prompt_setting(
        "DOWNLOAD_DIR",
        f"3/3 Output directory [default: {DEFAULT_DOWNLOAD_DIR}]: ",
        allow_empty=True,
        default_value=DEFAULT_DOWNLOAD_DIR,
    )
    os.makedirs(download_dir, exist_ok=True)
    email_address = config["email_for_export"]

    try:
        mail = imaplib.IMAP4_SSL(imap_server)
        mail.login(email_address, email_password)
        mail.select("inbox")

        result, data = mail.search(None, '(SUBJECT "EBSCOhost Record Export")')
        if result != "OK":
            print("No emails found.")
            mail.logout()
            return

        email_ids = data[0].split()
        emails = []

        for idx, e_id in enumerate(email_ids, 1):
            result, msg_data = mail.fetch(e_id, "(RFC822)")
            if result != "OK":
                print(f"Failed to fetch email ID {e_id}.")
                continue

            raw_email = msg_data[0][1]
            msg = email.message_from_bytes(raw_email)
            sender = parseaddr(msg["From"])[1]
            date = email.utils.parsedate_to_datetime(msg["Date"])
            body = ""

            if msg.is_multipart():
                for part in msg.walk():
                    if part.get_content_type() == "text/plain":
                        body = part.get_payload(decode=True).decode(errors="replace")
            else:
                body = msg.get_payload(decode=True).decode(errors="replace")

            match = re.search(r"https://exports\.ebscohost\.com/sdc/[\w-]+\.zip", body)
            if match:
                emails.append({"sender": sender, "date": date, "link": match.group(0)})
            else:
                print("No download link match found in email.")

            print(f"Processed {idx}/{len(email_ids)} emails.")

        # Retain only the newest export link per sender slice
        latest_emails = {}
        for email_data in sorted(emails, key=lambda x: x["date"], reverse=True):
            sender = email_data["sender"]
            if sender not in latest_emails:
                latest_emails[sender] = email_data

        for email_data in sorted(latest_emails.values(), key=lambda x: x["date"]):
            sender = email_data["sender"]
            link = email_data["link"]
            sender_match = re.search(r"support_(.*?)@ebsco\.com", sender)
            if not sender_match:
                print(f"Skipping unrecognized sender format: {sender}")
                continue
            filename_prefix = sender_match.group(1)

            response = requests.get(link, timeout=120)
            response.raise_for_status()
            zip_path = os.path.join(download_dir, f"{filename_prefix}.zip")
            with open(zip_path, "wb") as zip_file:
                zip_file.write(response.content)

            with tempfile.TemporaryDirectory() as temp_dir:
                with zipfile.ZipFile(zip_path, "r") as zip_ref:
                    zip_ref.extractall(temp_dir)

                for file in os.listdir(temp_dir):
                    if file.endswith(".ris"):
                        old_file_path = os.path.join(temp_dir, file)
                        new_file_path = os.path.join(
                            download_dir, f"{filename_prefix}{os.path.splitext(file)[1]}"
                        )
                        if os.path.exists(new_file_path):
                            os.remove(new_file_path)
                        shutil.move(old_file_path, new_file_path)

            print(f"Processed: {filename_prefix}.ris")

        print("All emails have been processed.")
        mail.logout()

    except Exception as e:
        print(f"An error occurred: {e}")

    formatted_time = time.strftime("%H:%M:%S", time.gmtime(time.time() - start_time))
    print(f"Time elapsed: {formatted_time}")


def function_5():
    """Concatenate .ris files within a user-specified year range into one file."""
    start_time = time.time()
    print("You selected to concatenate .ris files within a year range.")

    download_dir = _prompt_setting(
        "DOWNLOAD_DIR",
        f"1/3 Directory containing .ris files [default: {DEFAULT_DOWNLOAD_DIR}]: ",
        allow_empty=True,
        default_value=DEFAULT_DOWNLOAD_DIR,
    )
    start_year = int(input("2/3 Start year for concatenation (recommended=1886): "))
    end_year = int(input("3/3 End year for concatenation (recommended=2025): "))

    print("Consolidating files, please wait...")

    try:
        total_records = 0
        combined_file_path = os.path.join(download_dir, f"combined_{start_year}-{end_year}.ris")
        processed_files = set()

        patterns = [
            r"^(\d{4})",
            r"^(\d{4}Q[1-4])",
            r"^(\d{4}Q[1-4]M\d{2})",
            r"^(\d{4}Q[1-4]M\d{2}(?:PTisJA|PTisntJA))",
        ]

        with open(combined_file_path, "w", encoding="utf-8") as combined_file:
            for file in sorted(os.listdir(download_dir)):
                if file.endswith(".ris") and not file.startswith("combined_") and file not in processed_files:
                    for pattern in patterns:
                        match = re.match(pattern, file)
                        if match:
                            year_info = match.group(1)
                            year = int(re.match(r"\d{4}", year_info).group(0))
                            if start_year <= year <= end_year:
                                print(f"Processing file: {file}")
                                file_path = os.path.join(download_dir, file)
                                with open(file_path, "r", encoding="utf-8") as ris_file:
                                    contents = ris_file.read()
                                    total_records += contents.count("Y1  -")
                                    combined_file.write(contents)
                                    combined_file.write("\n")
                                processed_files.add(file)
                                break

        print(f"combined_{start_year}-{end_year}.ris contains {total_records} records.")

    except Exception as e:
        print(f"An error occurred: {e}")

    formatted_time = time.strftime("%H:%M:%S", time.gmtime(time.time() - start_time))
    print(f"Time elapsed: {formatted_time}")


def collect_runtime_config():
    """Collect runtime configuration from environment variables or interactive prompts."""
    print(
        "===== EconLit EBSCOhost Metadata Extraction Pipeline ====="
    )
    print("Provide the following parameters (or pre-set them via environment variables):")

    userid = _prompt_setting(
        "EBSCO_USER_ID",
        "1/5 Institutional user ID (e.g. jane.doe): ",
    )
    print("1/5 User ID: received")

    password = _prompt_setting(
        "EBSCO_PASSWORD",
        "2/5 Institutional password: ",
        secret=True,
    )
    print("2/5 Password: received")

    email_for_export = _prompt_setting(
        "EXPORT_EMAIL",
        "3/5 IMAP-compatible email address for export links (avoid SSO/OAuth2-only addresses): ",
    )
    print("3/5 Export email: received")

    chromedriver_path = _prompt_setting(
        "CHROMEDRIVER_PATH",
        "4/5 Path to ChromeDriver executable (press Enter to use Selenium Manager / PATH): ",
        allow_empty=True,
        default_value="",
    )
    print("4/5 ChromeDriver setting: received")

    ebsco_login_url = _prompt_setting(
        "EBSCO_LOGIN_URL",
        "5/5 Institutional EBSCOhost EconLit login URL: ",
    )
    print("5/5 Institutional login URL: received")

    return {
        "userid": userid,
        "password": password,
        "email_for_export": email_for_export,
        "chromedriver_path": chromedriver_path,
        "ebsco_login_url": ebsco_login_url,
    }


def main():
    """Run the interactive pipeline CLI."""
    config = collect_runtime_config()

    while True:
        main_menu()
        user_selection = input(
            'Select the function you want to run (or type "exit" to quit): '
        ).strip()

        if user_selection == "1":
            function_1(config)
        elif user_selection == "2":
            function_2(config)
        elif user_selection == "3":
            function_3(config)
            print(
                "Check your email for export links and review logs for any skipped periods."
            )
        elif user_selection == "4":
            function_4(config)
        elif user_selection == "5":
            function_5()
        elif user_selection.lower() == "exit":
            print("Exiting the program. Goodbye!")
            break
        else:
            print(
                "Invalid selection. Please choose 1, 2, 3, 4, 5, or type 'exit' to quit."
            )


if __name__ == "__main__":
    main()
