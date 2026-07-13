import argparse
import logging
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Optional
from urllib.parse import quote

import pandas as pd
from selenium import webdriver
from selenium.common.exceptions import NoSuchElementException, TimeoutException, WebDriverException
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

BASE_DIR = Path(__file__).resolve().parent
INPUT_DIR = BASE_DIR / "input"
OUTPUT_DIR = BASE_DIR / "output"
LOG_DIR = BASE_DIR / "logs"
INPUT_FILE = INPUT_DIR / "search.xlsx"


def setup_logging() -> logging.Logger:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    log_file = LOG_DIR / f"run_{timestamp}.log"

    logger = logging.getLogger("google_maps_scraper")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()

    formatter = logging.Formatter("%(asctime)s - %(levelname)s - %(message)s")

    file_handler = logging.FileHandler(log_file)
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    stream_handler = logging.StreamHandler(sys.stdout)
    stream_handler.setFormatter(formatter)
    logger.addHandler(stream_handler)

    return logger, log_file


def ensure_directories() -> None:
    INPUT_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    LOG_DIR.mkdir(parents=True, exist_ok=True)


def load_queries(input_path: Path) -> List[str]:
    if not input_path.exists():
        raise FileNotFoundError(f"Input file not found: {input_path}")

    df = pd.read_excel(input_path)
    if df.empty:
        return []

    query_column = "Query" if "Query" in df.columns else df.columns[0]
    queries = []
    for value in df[query_column].dropna():
        query = str(value).strip()
        if query:
            queries.append(query)

    return list(dict.fromkeys(queries))


def init_driver(headless: bool = True) -> webdriver.Chrome:
    chrome_options = Options()
    if headless:
        chrome_options.add_argument("--headless=new")
    chrome_options.add_argument("--window-size=1920,1080")
    chrome_options.add_argument("--disable-gpu")
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_argument("--disable-blink-features=AutomationControlled")
    chrome_options.add_argument("--remote-allow-origins=*")
    chrome_options.add_argument("--lang=en-US")
    chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
    chrome_options.add_experimental_option("useAutomationExtension", False)
    chrome_options.add_experimental_option(
        "prefs",
        {"profile.default_content_setting_values.notifications": 2},
    )

    return webdriver.Chrome(options=chrome_options)


def accept_cookies(driver: webdriver.Chrome) -> None:
    try:
        cookie_button = driver.find_element(By.XPATH, "//*[contains(text(), 'Accept all') or contains(text(), 'Accept')]" )
        cookie_button.click()
    except NoSuchElementException:
        pass


def search_google_maps(driver: webdriver.Chrome, query: str, logger: logging.Logger) -> None:
    logger.info(f"Searching: {query}")
    encoded_query = quote(query)
    driver.get(f"https://www.google.com/maps/search/{encoded_query}")
    driver.set_page_load_timeout(60)
    time.sleep(5)
    accept_cookies(driver)

    wait = WebDriverWait(driver, 20)
    search_box = None
    for selector in [
        'input[aria-label="Search Google Maps"]',
        'input[aria-label="Search"]',
        'textarea[aria-label="Search Google Maps"]',
    ]:
        try:
            search_box = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, selector)))
            break
        except TimeoutException:
            continue

    if search_box is not None:
        search_box.clear()
        search_box.send_keys(query)
        search_box.send_keys(Keys.ENTER)
        time.sleep(5)


def scroll_until_end(driver: webdriver.Chrome, logger: logging.Logger) -> None:
    logger.info("Scrolling the results list until the end is reached...")
    last_height = driver.execute_script("return document.body.scrollHeight")

    for _ in range(30):
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(2)

        if any(text in driver.page_source for text in ["You've reached the end of the list.", "end of the list"]):
            logger.info("Reached the end of the results list.")
            break

        new_height = driver.execute_script("return document.body.scrollHeight")
        if new_height == last_height:
            break
        last_height = new_height


def extract_listing_urls(driver: webdriver.Chrome) -> List[str]:
    urls = []
    for link in driver.find_elements(By.CSS_SELECTOR, 'a[href*="/maps/place/"]'):
        href = link.get_attribute("href")
        if href and "/maps/place/" in href:
            urls.append(href.split("?", 1)[0])
    return list(dict.fromkeys(urls))


def extract_text_by_selectors(driver: webdriver.Chrome, selectors: List[str]) -> Optional[str]:
    for selector in selectors:
        try:
            element = driver.find_element(By.CSS_SELECTOR, selector)
            value = element.text.strip()
            if value:
                return value
        except NoSuchElementException:
            continue
    return None


def extract_phone(driver: webdriver.Chrome) -> Optional[str]:
    try:
        phone_link = driver.find_element(By.CSS_SELECTOR, 'a[href^="tel:"]')
        value = phone_link.get_attribute("href")
        if value and value.startswith("tel:"):
            return value.replace("tel:", "")
    except NoSuchElementException:
        pass

    for selector in [
        '[data-item-id="phone"]',
        'button[data-item-id="phone"]',
        '[aria-label*="Phone"]',
    ]:
        try:
            value = driver.find_element(By.CSS_SELECTOR, selector).text.strip()
            if value:
                return value
        except NoSuchElementException:
            continue

    return None


def extract_listing_details(driver: webdriver.Chrome, url: str, query: str) -> Dict[str, Optional[str]]:
    driver.get(url)
    time.sleep(2)

    wait = WebDriverWait(driver, 10)
    wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))

    business_name = extract_text_by_selectors(driver, ["h1.DUwDvf", "h1", "[role='heading']", "div[role='heading']"])
    address = extract_text_by_selectors(driver, ["[data-item-id='address']", "button[data-item-id='address']", "[aria-label*='Address']", "div[data-item-id='address']"])
    website = None
    try:
        website_link = driver.find_element(By.CSS_SELECTOR, 'a[href*="http"]')
        candidate = website_link.get_attribute("href")
        if candidate and not candidate.startswith("https://www.google.com"):
            website = candidate
    except NoSuchElementException:
        pass

    phone = extract_phone(driver)
    rating = None
    try:
        rating_element = driver.find_element(By.CSS_SELECTOR, '[aria-label*="star"]')
        rating = rating_element.get_attribute("aria-label")
    except NoSuchElementException:
        pass
    except WebDriverException:
        pass

    return {
        "Search Query": query,
        "Business Name": business_name,
        "Address": address,
        "Phone": phone,
        "Website": website,
        "Rating": rating,
    }


def normalize_value(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    cleaned = re.sub(r"\s+", " ", value).strip()
    return cleaned or None


def normalize_phone(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    digits = re.sub(r"\D", "", value)
    return digits or None


def normalize_url(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    value = value.strip()
    if value.startswith("http"):
        return value
    if value.startswith("www"):
        return f"https://{value}"
    return value or None


def deduplicate_records(records: List[Dict[str, Optional[str]]]) -> List[Dict[str, Optional[str]]]:
    seen = set()
    unique_records: List[Dict[str, Optional[str]]] = []

    for record in records:
        name = normalize_value(record.get("Business Name")) or ""
        address = normalize_value(record.get("Address")) or ""
        website = normalize_url(record.get("Website")) or ""

        key = (name.lower(), address.lower()) if name or address else website.lower()
        if not key:
            continue
        if key in seen:
            continue
        seen.add(key)
        unique_records.append(record)

    return unique_records


def write_output(records: List[Dict[str, Optional[str]]], output_path: Path) -> None:
    df = pd.DataFrame(records)
    df = df[["Search Query", "Business Name", "Address", "Phone", "Website", "Rating"]]
    df = df.fillna("")
    df.to_excel(output_path, index=False)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Scrape Google Maps business listings from search queries")
    parser.add_argument("--max-listings-per-query", type=int, default=None, help="Limit how many listings to process per query for testing")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    ensure_directories()
    logger, log_file = setup_logging()

    logger.info("Starting Google Maps lead collection workflow")
    logger.info(f"Using input file: {INPUT_FILE}")

    try:
        queries = load_queries(INPUT_FILE)
    except FileNotFoundError as exc:
        logger.error(str(exc))
        return

    if not queries:
        logger.warning("No queries were found in the input workbook.")
        return

    logger.info(f"Loaded {len(queries)} queries")

    driver = None
    all_records: List[Dict[str, Optional[str]]] = []
    failed_listings = 0

    try:
        driver = init_driver(headless=False)
        for query in queries:
            try:
                search_google_maps(driver, query, logger)
                scroll_until_end(driver, logger)

                listing_urls = extract_listing_urls(driver)
                if args.max_listings_per_query is not None:
                    listing_urls = listing_urls[: args.max_listings_per_query]
                logger.info(f"Found {len(listing_urls)} listings for query: {query}")

                for url in listing_urls:
                    try:
                        record = extract_listing_details(driver, url, query)
                        record["Business Name"] = normalize_value(record.get("Business Name"))
                        record["Address"] = normalize_value(record.get("Address"))
                        record["Phone"] = normalize_phone(record.get("Phone"))
                        record["Website"] = normalize_url(record.get("Website"))
                        record["Rating"] = normalize_value(record.get("Rating"))
                        all_records.append(record)
                    except Exception as exc:
                        failed_listings += 1
                        logger.warning(f"Failed to process listing {url}: {exc}")
            except Exception as exc:
                logger.exception(f"Failed to process query '{query}': {exc}")

        unique_records = deduplicate_records(all_records)
        timestamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
        output_path = OUTPUT_DIR / f"GoogleMaps_{timestamp}.xlsx"
        write_output(unique_records, output_path)

        logger.info(f"Finished. Records written to {output_path}")
        logger.info(f"Total businesses collected: {len(all_records)}")
        logger.info(f"Duplicate records removed: {len(all_records) - len(unique_records)}")
        logger.info(f"Failed listings: {failed_listings}")
        logger.info(f"Final records: {len(unique_records)}")
        logger.info(f"Log file: {log_file}")
    except WebDriverException as exc:
        logger.exception(f"Browser error: {exc}")
    finally:
        if driver is not None:
            try:
                driver.quit()
            except Exception:
                pass


if __name__ == "__main__":
    main()
