"""
Utility functions for SIPP Web Scraping Bot
"""
import os
import json
import time
from typing import List
from datetime import datetime

import pandas as pd
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager

from models import CaseData


def setup_driver(headless: bool = True) -> webdriver.Chrome:
    """
    Setup Chrome WebDriver with appropriate options
    
    Args:
        headless: Run browser in headless mode (no GUI)
    
    Returns:
        Configured Chrome WebDriver instance
    """
    options = Options()
    
    if headless:
        options.add_argument("--headless=new")
    
    # Common options for stability
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--window-size=1920,1080")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
    
    # Disable automation flags
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option("useAutomationExtension", False)
    
    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=options)
    
    # Set implicit wait
    driver.implicitly_wait(10)
    
    return driver


def get_retry_delay(attempt: int, max_delay: int = 60) -> int:
    """
    Calculate exponential backoff delay
    
    Args:
        attempt: Current attempt number (0-indexed)
        max_delay: Maximum delay in seconds
    
    Returns:
        Delay in seconds
    """
    delay = min(2 ** attempt, max_delay)
    return delay


def export_to_excel(data: List[CaseData], filename: str) -> str:
    """
    Export case data to Excel file
    
    Args:
        data: List of CaseData objects
        filename: Output filename (without extension)
    
    Returns:
        Full path to created file
    """
    # Ensure output directory exists
    output_dir = os.path.dirname(filename) if os.path.dirname(filename) else "output"
    os.makedirs(output_dir, exist_ok=True)
    
    # Convert to list of dicts
    rows = [case.to_dict() for case in data]
    
    # Create DataFrame and save
    df = pd.DataFrame(rows)
    
    # Add .xlsx extension if not present
    if not filename.endswith('.xlsx'):
        filename = f"{filename}.xlsx"
    
    filepath = os.path.join(output_dir, os.path.basename(filename)) if not os.path.dirname(filename) else filename
    df.to_excel(filepath, index=False, engine='openpyxl')
    
    print(f"✓ Data exported to: {filepath}")
    return filepath


def export_to_csv(data: List[CaseData], filename: str) -> str:
    """
    Export case data to CSV file
    
    Args:
        data: List of CaseData objects
        filename: Output filename (without extension)
    
    Returns:
        Full path to created file
    """
    # Ensure output directory exists
    output_dir = os.path.dirname(filename) if os.path.dirname(filename) else "output"
    os.makedirs(output_dir, exist_ok=True)
    
    # Convert to list of dicts
    rows = [case.to_dict() for case in data]
    
    # Create DataFrame and save
    df = pd.DataFrame(rows)
    
    # Add .csv extension if not present
    if not filename.endswith('.csv'):
        filename = f"{filename}.csv"
    
    filepath = os.path.join(output_dir, os.path.basename(filename)) if not os.path.dirname(filename) else filename
    df.to_csv(filepath, index=False, encoding='utf-8-sig')
    
    print(f"✓ Data exported to: {filepath}")
    return filepath


def save_checkpoint(data: List[CaseData], filename: str = "checkpoint.json") -> str:
    """
    Save checkpoint for resume support
    
    Args:
        data: List of CaseData objects
        filename: Checkpoint filename
    
    Returns:
        Full path to checkpoint file
    """
    output_dir = "output"
    os.makedirs(output_dir, exist_ok=True)
    
    filepath = os.path.join(output_dir, filename)
    
    # Convert to serializable format
    checkpoint = {
        "timestamp": datetime.now().isoformat(),
        "count": len(data),
        "data": [case.to_dict() for case in data]
    }
    
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(checkpoint, f, ensure_ascii=False, indent=2)
    
    print(f"✓ Checkpoint saved: {filepath} ({len(data)} records)")
    return filepath


def load_checkpoint(filename: str = "checkpoint.json") -> List[dict]:
    """
    Load checkpoint data
    
    Args:
        filename: Checkpoint filename
    
    Returns:
        List of case data dicts
    """
    filepath = os.path.join("output", filename)
    
    if not os.path.exists(filepath):
        return []
    
    with open(filepath, 'r', encoding='utf-8') as f:
        checkpoint = json.load(f)
    
    print(f"✓ Checkpoint loaded: {checkpoint['count']} records from {checkpoint['timestamp']}")
    return checkpoint.get("data", [])
