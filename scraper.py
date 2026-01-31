"""
SIPP Web Scraper - Main scraper class with Selenium WebDriver
Handles navigation, tab switching, and data extraction
"""
import time
from typing import List, Optional

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException, 
    NoSuchElementException,
    ElementClickInterceptedException,
    StaleElementReferenceException
)

from models import CaseData, CaseLink, BarangBukti
from parsers import (
    parse_list_page,
    parse_data_umum,
    parse_penuntutan,
    parse_putusan,
    parse_barang_bukti
)
from utils import setup_driver, get_retry_delay


class SIPPScraper:
    """
    Web scraper for SIPP Pengadilan Negeri Yogyakarta
    """
    
    BASE_URL = "https://sipp.pn-yogyakota.go.id"
    LIST_URL = "https://sipp.pn-yogyakota.go.id/list_perkara/page/{page}/dnFqOUNZZFlRTDdiTGlYdGV2WlVRTXNEVjFoSm90dlByanVCMjZ0UVUrWk5Qalg4dkdoWnJnNnhUa2VYVURKYkEvSjIrQS9VMVUraGhZbFJZU3Z2UFE9PQ==/key/col/2"
    
    # Tab names for navigation
    TAB_NAMES = {
        'data_umum': 'Data Umum',
        'penuntutan': 'Penuntutan',
        'putusan': 'Putusan',
        'barang_bukti': 'Barang Bukti'
    }
    
    def __init__(self, headless: bool = False, max_retries: int = 10):
        """
        Initialize the scraper
        
        Args:
            headless: Run browser in headless mode
            max_retries: Maximum retries for resource limit errors
        """
        self.headless = headless
        self.max_retries = max_retries
        self.driver: Optional[webdriver.Chrome] = None
        
    def start(self):
        """Start the WebDriver"""
        print("Starting Chrome WebDriver...")
        self.driver = setup_driver(headless=self.headless)
        print("✓ WebDriver started successfully")
        
    def close(self):
        """Close the WebDriver"""
        if self.driver:
            self.driver.quit()
            print("✓ WebDriver closed")
    
    def is_resource_limit_page(self) -> bool:
        """
        Check if current page shows Resource Limit error
        
        Returns:
            True if resource limit error is detected
        """
        try:
            page_source = self.driver.page_source
            return "Resource Limit Is Reached" in page_source
        except Exception:
            return False
    
    def navigate_with_retry(self, url: str) -> bool:
        """
        Navigate to URL with automatic retry for resource limit errors
        
        Args:
            url: Target URL
        
        Returns:
            True if navigation successful, False otherwise
        """
        for attempt in range(self.max_retries):
            try:
                self.driver.get(url)
                time.sleep(2)  # Initial wait for page load
                
                if not self.is_resource_limit_page():
                    return True  # Success
                
                delay = get_retry_delay(attempt)
                print(f"  ⚠ Resource limit detected. Retry {attempt + 1}/{self.max_retries} in {delay}s...")
                time.sleep(delay)
                self.driver.refresh()
                
            except Exception as e:
                print(f"  ⚠ Navigation error: {e}")
                delay = get_retry_delay(attempt)
                time.sleep(delay)
        
        print(f"  ✗ Failed to load page after {self.max_retries} retries")
        return False
    
    def get_minutasi_cases(self, max_pages: Optional[int] = None, max_cases: Optional[int] = None) -> List[CaseLink]:
        """
        Get all cases with Minutasi status from list pages
        
        Args:
            max_pages: Maximum number of pages to scrape (None for all)
            max_cases: Maximum number of cases to collect (None for all)
        
        Returns:
            List of CaseLink objects
        """
        cases = []
        page = 1
        
        print(f"\n{'='*60}")
        print("COLLECTING MINUTASI CASES FROM LIST PAGES")
        print(f"{'='*60}")
        
        while True:
            if max_pages and page > max_pages:
                print(f"\nReached max pages limit ({max_pages})")
                break
            
            if max_cases and len(cases) >= max_cases:
                print(f"\nReached max cases limit ({max_cases})")
                cases = cases[:max_cases]
                break
            
            url = self.LIST_URL.format(page=page)
            print(f"\n📄 Loading page {page}...")
            
            if not self.navigate_with_retry(url):
                print(f"  ✗ Failed to load page {page}, stopping")
                break
            
            # Parse the page
            html = self.driver.page_source
            page_cases = parse_list_page(html)
            
            if not page_cases:
                print(f"  No more Minutasi cases found on page {page}")
                # Check if there are any rows at all
                if "Tidak ada data" in html or len(self.driver.find_elements(By.TAG_NAME, "tr")) < 3:
                    print("  End of data reached")
                    break
            
            cases.extend(page_cases)
            print(f"  ✓ Found {len(page_cases)} Minutasi cases (Total: {len(cases)})")
            
            # Check for max_cases limit
            if max_cases and len(cases) >= max_cases:
                cases = cases[:max_cases]
                break
            
            page += 1
            time.sleep(2)  # Rate limiting between pages
        
        print(f"\n{'='*60}")
        print(f"TOTAL MINUTASI CASES COLLECTED: {len(cases)}")
        print(f"{'='*60}\n")
        
        return cases
    
    def click_tab(self, tab_name: str) -> bool:
        """
        Click on a specific tab in the detail page
        Based on SIPP structure: ul#usual2 li.tab a
        
        Args:
            tab_name: Name of the tab (e.g., "Penuntutan", "Putusan", "Barang Bukti")
        
        Returns:
            True if tab was clicked successfully
        """
        try:
            # Wait for page to be fully loaded
            time.sleep(0.5)
            
            # Strategy 1: Use exact CSS selector from SIPP structure
            # Tabs are in: ul#usual2 li.tab a or ul.usual li.tab a
            try:
                # Try ul#usual2 first (exact ID)
                tabs = self.driver.find_elements(By.CSS_SELECTOR, "ul#usual2 li.tab a")
                if not tabs:
                    # Fallback to class selector
                    tabs = self.driver.find_elements(By.CSS_SELECTOR, "ul.usual li.tab a")
                
                for tab in tabs:
                    try:
                        tab_text = tab.text.strip()
                        if tab_name.lower() in tab_text.lower():
                            # Scroll into view
                            self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", tab)
                            time.sleep(0.3)
                            
                            # Click using JavaScript for reliability
                            self.driver.execute_script("arguments[0].click();", tab)
                            time.sleep(1)  # Wait for tab content to load
                            return True
                    except StaleElementReferenceException:
                        continue
            except Exception as e:
                pass
            
            # Strategy 2: Find by partial link text
            try:
                tabs = self.driver.find_elements(By.PARTIAL_LINK_TEXT, tab_name)
                for tab in tabs:
                    if tab.is_displayed():
                        self.driver.execute_script("arguments[0].click();", tab)
                        time.sleep(1)
                        return True
            except Exception:
                pass
            
            # Strategy 3: XPath with text content
            try:
                xpath = f"//ul[contains(@class, 'usual')]//li[contains(@class, 'tab')]//a[contains(text(), '{tab_name}')]"
                tab = self.driver.find_element(By.XPATH, xpath)
                self.driver.execute_script("arguments[0].click();", tab)
                time.sleep(1)
                return True
            except NoSuchElementException:
                pass
            
            # Strategy 4: Generic link search
            try:
                all_links = self.driver.find_elements(By.TAG_NAME, "a")
                for link in all_links:
                    try:
                        if tab_name.lower() in link.text.lower() and link.is_displayed():
                            self.driver.execute_script("arguments[0].click();", link)
                            time.sleep(1)
                            return True
                    except:
                        continue
            except Exception:
                pass
            
            print(f"  ⚠ Tab '{tab_name}' not found")
            return False
            
        except Exception as e:
            print(f"  ⚠ Error clicking tab '{tab_name}': {e}")
            return False

    
    def scrape_detail_page(self, case_link: CaseLink) -> Optional[CaseData]:
        """
        Scrape all data from a case detail page
        
        Args:
            case_link: CaseLink object with detail URL
        
        Returns:
            CaseData object with all extracted data, or None if failed
        """
        print(f"\n📋 Scraping: {case_link.nomor_perkara}")
        
        # Ensure URL is absolute
        detail_url = case_link.detail_url
        if not detail_url.startswith('http'):
            detail_url = self.BASE_URL + detail_url
        
        # Navigate to detail page
        if not self.navigate_with_retry(detail_url):
            print(f"  ✗ Failed to load detail page")
            return None
        
        # Use the nomor perkara from list page as fallback
        case_data = CaseData(
            detail_url=detail_url,
            nomor_perkara=case_link.nomor_perkara  # Use from list page
        )
        
        # 1. Parse Data Umum (default active tab)
        print("  → Parsing Data Umum...")
        html = self.driver.page_source
        klasifikasi, nomor = parse_data_umum(html)
        case_data.klasifikasi_perkara = klasifikasi
        # Only override nomor_perkara if we found a valid one
        if nomor and "/" in nomor:  # Valid format like "402/Pid.B/2025/PN Yyk"
            case_data.nomor_perkara = nomor
        print(f"    Klasifikasi: {klasifikasi}")
        print(f"    Nomor: {case_data.nomor_perkara}")
        
        # 2. Click Penuntutan tab and parse
        print("  → Parsing Penuntutan...")
        if self.click_tab("Penuntutan"):
            time.sleep(1)
            html = self.driver.page_source
            tindak_pidana, pasal = parse_penuntutan(html)
            case_data.tindak_pidana = tindak_pidana
            case_data.pasal = pasal
            print(f"    Tindak Pidana: {tindak_pidana}")
            print(f"    Pasal: {pasal}")
        else:
            # Try parsing from current page anyway
            html = self.driver.page_source
            tindak_pidana, pasal = parse_penuntutan(html)
            case_data.tindak_pidana = tindak_pidana
            case_data.pasal = pasal
        
        # 3. Click Putusan tab and parse
        print("  → Parsing Putusan...")
        if self.click_tab("Putusan"):
            time.sleep(1)
            html = self.driver.page_source
            putusan = parse_putusan(html)
            case_data.putusan = putusan
            print(f"    Putusan: {putusan}")
        else:
            html = self.driver.page_source
            putusan = parse_putusan(html)
            case_data.putusan = putusan
        
        # 4. Click Barang Bukti tab and parse
        print("  → Parsing Barang Bukti...")
        if self.click_tab("Barang Bukti"):
            time.sleep(1)
            html = self.driver.page_source
            barang_bukti = parse_barang_bukti(html)
            case_data.barang_bukti = barang_bukti
            print(f"    Barang Bukti: {len(barang_bukti)} items")
            for bb in barang_bukti:
                print(f"      - {bb.jenis}: {bb.uraian_lengkap[:50]}..." if len(bb.uraian_lengkap) > 50 else f"      - {bb.jenis}: {bb.uraian_lengkap}")
        
        print(f"  ✓ Completed scraping: {case_data.nomor_perkara}")
        
        return case_data
    
    def scrape_cases(self, case_links: List[CaseLink], delay: int = 3) -> List[CaseData]:
        """
        Scrape multiple cases
        
        Args:
            case_links: List of CaseLink objects
            delay: Delay between cases in seconds
        
        Returns:
            List of CaseData objects
        """
        results = []
        total = len(case_links)
        
        print(f"\n{'='*60}")
        print(f"SCRAPING {total} CASE DETAILS")
        print(f"{'='*60}")
        
        for i, case_link in enumerate(case_links, 1):
            print(f"\n[{i}/{total}]", end="")
            
            case_data = self.scrape_detail_page(case_link)
            
            if case_data:
                results.append(case_data)
            
            # Rate limiting
            if i < total:
                print(f"  Waiting {delay}s before next case...")
                time.sleep(delay)
        
        print(f"\n{'='*60}")
        print(f"SCRAPING COMPLETED: {len(results)}/{total} cases")
        print(f"{'='*60}\n")
        
        return results
