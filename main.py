"""
SIPP Web Scraping Bot - Main Entry Point
Scrapes case data from SIPP Pengadilan Negeri Yogyakarta

Usage:
    python main.py [--max-cases N] [--headless]
"""
import argparse
import time
from datetime import datetime

from scraper import SIPPScraper
from utils import export_to_excel, export_to_csv, save_checkpoint


def main():
    """Main entry point for the scraper"""
    
    # Parse command line arguments
    parser = argparse.ArgumentParser(
        description="SIPP Web Scraping Bot - Scrapes Minutasi cases from PN Yogyakarta"
    )
    parser.add_argument(
        "--max-cases", 
        type=int, 
        default=None,
        help="Maximum number of cases to scrape (default: all)"
    )
    parser.add_argument(
        "--max-pages",
        type=int,
        default=None,
        help="Maximum number of list pages to scan (default: all)"
    )
    parser.add_argument(
        "--headless",
        action="store_true",
        help="Run browser in headless mode (no GUI)"
    )
    parser.add_argument(
        "--delay",
        type=int,
        default=3,
        help="Delay between scraping each case in seconds (default: 3)"
    )
    parser.add_argument(
        "--output",
        type=str,
        default=None,
        help="Output filename (without extension)"
    )
    
    args = parser.parse_args()
    
    # Generate output filename with timestamp
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_filename = args.output or f"sipp_minutasi_{timestamp}"
    
    print("""
╔══════════════════════════════════════════════════════════════╗
║     SIPP Web Scraping Bot - Pengadilan Negeri Yogyakarta     ║
║                    Scraping Minutasi Cases                    ║
╚══════════════════════════════════════════════════════════════╝
    """)
    
    print(f"Configuration:")
    print(f"  • Max cases: {args.max_cases or 'All'}")
    print(f"  • Max pages: {args.max_pages or 'All'}")
    print(f"  • Headless mode: {args.headless}")
    print(f"  • Delay: {args.delay}s")
    print(f"  • Output: {output_filename}")
    print()
    
    # Initialize scraper
    scraper = SIPPScraper(headless=args.headless)
    
    try:
        # Start browser
        scraper.start()
        
        # Step 1: Collect Minutasi cases from list pages
        case_links = scraper.get_minutasi_cases(
            max_pages=args.max_pages,
            max_cases=args.max_cases
        )
        
        if not case_links:
            print("No Minutasi cases found!")
            return
        
        # Step 2: Scrape detail pages
        results = scraper.scrape_cases(case_links, delay=args.delay)
        
        if not results:
            print("No data was scraped!")
            return
        
        # Step 3: Export results
        print("\n📁 Exporting results...")
        
        # Save to Excel
        excel_path = export_to_excel(results, f"output/{output_filename}")
        
        # Save to CSV as backup
        csv_path = export_to_csv(results, f"output/{output_filename}")
        
        # Save checkpoint
        save_checkpoint(results, f"{output_filename}_checkpoint.json")
        
        # Summary
        print(f"""
╔══════════════════════════════════════════════════════════════╗
║                      SCRAPING COMPLETED!                      ║
╠══════════════════════════════════════════════════════════════╣
║  Total cases scraped: {len(results):>4}                                   ║
║  Excel file: {excel_path:<45} ║
║  CSV file: {csv_path:<47} ║
╚══════════════════════════════════════════════════════════════╝
        """)
        
    except KeyboardInterrupt:
        print("\n\n⚠ Scraping interrupted by user!")
        
    except Exception as e:
        print(f"\n\n✗ Error: {e}")
        raise
        
    finally:
        # Always close browser
        scraper.close()


if __name__ == "__main__":
    main()
