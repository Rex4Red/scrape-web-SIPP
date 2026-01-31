"""
HTML Parsers for SIPP Web Scraping Bot
Uses BeautifulSoup to extract data from HTML content
"""
import re
from typing import List, Optional, Tuple
from bs4 import BeautifulSoup

from models import CaseLink, BarangBukti


def parse_list_page(html: str) -> List[CaseLink]:
    """
    Parse the list page and extract case links with Minutasi status
    
    Args:
        html: HTML content of the list page
    
    Returns:
        List of CaseLink objects for cases with Minutasi status
    """
    soup = BeautifulSoup(html, 'lxml')
    cases = []
    
    # Find the table with case data
    table = soup.find('table')
    if not table:
        print("Warning: No table found on list page")
        return cases
    
    # Find all rows
    rows = table.find_all('tr')
    
    for row in rows:
        cells = row.find_all('td')
        if len(cells) < 7:  # Skip header or invalid rows
            continue
        
        try:
            # Based on the screenshot, columns are:
            # 0: No, 1: Nomor Perkara, 2: Tanggal Register, 3: Klasifikasi Perkara
            # 4: Para Pihak, 5: Status Perkara, 6: Lama Proses, 7: Link
            
            nomor_perkara = cells[1].get_text(strip=True) if len(cells) > 1 else ""
            status_perkara = cells[5].get_text(strip=True) if len(cells) > 5 else ""
            
            # Check if status is Minutasi
            if "Minutasi" in status_perkara:
                # Find the detail link
                link_cell = cells[-1] if cells else None
                detail_link = None
                
                if link_cell:
                    link_tag = link_cell.find('a', href=True)
                    if link_tag:
                        detail_link = link_tag['href']
                
                if detail_link:
                    cases.append(CaseLink(
                        nomor_perkara=nomor_perkara,
                        status_perkara=status_perkara,
                        detail_url=detail_link
                    ))
                    print(f"  Found Minutasi case: {nomor_perkara}")
        
        except Exception as e:
            print(f"  Warning: Error parsing row: {e}")
            continue
    
    return cases


def parse_data_umum(html: str) -> Tuple[str, str]:
    """
    Parse Data Umum tab to extract klasifikasi perkara and nomor perkara
    
    Args:
        html: HTML content of the detail page (Data Umum tab)
    
    Returns:
        Tuple of (klasifikasi_perkara, nomor_perkara)
    """
    soup = BeautifulSoup(html, 'lxml')
    
    klasifikasi_perkara = ""
    nomor_perkara = ""
    
    # Method 1: Look for table rows with specific labels
    all_text = soup.get_text()
    
    # Find Klasifikasi Perkara
    rows = soup.find_all('tr')
    for row in rows:
        row_text = row.get_text(separator='|').strip()
        
        # Look for klasifikasi
        if 'Klasifikasi Perkara' in row_text:
            cells = row.find_all('td')
            if len(cells) >= 2:
                klasifikasi_perkara = cells[1].get_text(strip=True)
            elif len(cells) == 1:
                # Label and value might be in same cell
                text = cells[0].get_text(strip=True)
                if 'Klasifikasi Perkara' in text:
                    klasifikasi_perkara = text.replace('Klasifikasi Perkara', '').strip()
        
        # Look for nomor perkara
        if 'Nomor Perkara' in row_text and '/' in row_text:
            cells = row.find_all('td')
            if len(cells) >= 2:
                potential_nomor = cells[1].get_text(strip=True)
                # Valid nomor perkara format: XXX/Pid.X/YYYY/PN XXX
                if '/' in potential_nomor and 'Pid' in potential_nomor:
                    nomor_perkara = potential_nomor
    
    # Method 2: Alternative - look for specific pattern in all text
    if not klasifikasi_perkara:
        # Try to find in text after "Klasifikasi Perkara"
        match = re.search(r'Klasifikasi\s+Perkara\s*[:\s]*([^\n\r]+)', all_text, re.IGNORECASE)
        if match:
            klasifikasi_perkara = match.group(1).strip()
    
    if not nomor_perkara:
        # Try to find pattern like 402/Pid.B/2025/PN Yyk
        match = re.search(r'(\d+/Pid\.[A-Za-z]+/\d+/[A-Za-z\s]+)', all_text)
        if match:
            nomor_perkara = match.group(1).strip()
    
    return klasifikasi_perkara, nomor_perkara


def parse_penuntutan(html: str) -> Tuple[str, str]:
    """
    Parse Penuntutan tab to extract tindak pidana and pasal
    
    Args:
        html: HTML content of the Penuntutan tab
    
    Returns:
        Tuple of (tindak_pidana, pasal)
    """
    soup = BeautifulSoup(html, 'lxml')
    
    tindak_pidana = ""
    pasal = ""
    
    # Get all text content
    text_content = soup.get_text(separator=' ')
    
    # Clean up text
    text_content = re.sub(r'\s+', ' ', text_content)
    
    # Pattern 1: Look for text after "melakukan tindak pidana" in quotes
    patterns_tindak = [
        r'melakukan\s+tindak(?:an)?\s+pidana\s*["\u201c\u201d]([^"\u201c\u201d]+)["\u201c\u201d]',
        r'melakukan\s+tindak(?:an)?\s+pidana\s*"([^"]+)"',
        r'bersalah\s+melakukan\s+tindak(?:an)?\s+pidana\s*["\u201c\u201d]?([^"\u201c\u201d,\.]+)',
        r'tindak\s+pidana\s*["\u201c\u201d]([^"\u201c\u201d]+)["\u201c\u201d]',
        r'melakukan\s+tindak\s+pidana\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)',
    ]
    
    for pattern in patterns_tindak:
        match = re.search(pattern, text_content, re.IGNORECASE)
        if match:
            tindak_pidana = match.group(1).strip().strip('"\'""')
            # Clean up
            tindak_pidana = re.sub(r'^[^a-zA-Z]+', '', tindak_pidana)
            tindak_pidana = re.sub(r'\s+', ' ', tindak_pidana)
            if len(tindak_pidana) > 3:  # Valid if reasonably long
                break
    
    # Pattern for Pasal - improved to capture full text
    # Examples: "Pasal 363 ayat (1) KUHP", "Pasal 351 ayat (1) KUHPidana" 
    pasal_patterns = [
        # Full pattern with ayat, jo, and law reference
        r'[Pp]asal\s+(\d+[A-Za-z]?\s*(?:ayat\s*\([^)]+\))?\s*(?:(?:jo\.?|juncto)\s+[Pp]asal\s+\d+[A-Za-z]?\s*(?:ayat\s*\([^)]+\))?\s*)*(?:KUH[Pp](?:idana)?|UU\s+[^,;\.]{0,50})?)',
        # Pattern with just number and ayat
        r'[Pp]asal\s+(\d+[A-Za-z]?\s+ayat\s*\([^)]+\)\s*(?:KUH[Pp](?:idana)?)?)',
        # Pattern with number and KUHP
        r'[Pp]asal\s+(\d+[A-Za-z]?\s+KUH[Pp](?:idana)?)',
        # Melanggar pattern
        r'melanggar\s+[Pp]asal\s+(\d+[^,;\.]{0,80})',
    ]
    
    for pattern in pasal_patterns:
        match = re.search(pattern, text_content)
        if match:
            pasal = match.group(1).strip()
            # Clean up multiple spaces
            pasal = re.sub(r'\s+', ' ', pasal)
            # If we got a good result with KUHP or ayat, use it
            if 'kuhp' in pasal.lower() or 'ayat' in pasal.lower() or 'uu' in pasal.lower():
                break
    
    # Fallback: Look for pasal in structured table format
    if not pasal or (pasal.isdigit() and len(pasal) <= 3):
        rows = soup.find_all('tr')
        for row in rows:
            cells = row.find_all('td')
            if len(cells) >= 2:
                label = cells[0].get_text(strip=True).lower()
                if 'pasal' in label:
                    value = cells[1].get_text(strip=True)
                    if value and len(value) > len(pasal):
                        pasal = value
                        break
            
            row_text = row.get_text(separator=' ', strip=True)
            if 'Pasal' in row_text:
                match = re.search(r'Pasal\s+(\d+[A-Za-z]?\s*(?:ayat\s*\([^)]+\))?\s*(?:KUH[Pp](?:idana)?)?)', row_text)
                if match:
                    candidate = match.group(1).strip()
                    if len(candidate) > len(pasal):
                        pasal = candidate
    
    # Final cleanup - add KUHP if only number and looks like KUHP article
    if pasal and re.match(r'^\d+$', pasal):
        common_kuhp = ['351', '352', '353', '354', '355', '362', '363', '364', '365', 
                       '338', '340', '285', '286', '287', '372', '378', '406', '170',
                       '84', '112', '114', '127', '378', '480', '506']
        if pasal in common_kuhp:
            pasal = f"{pasal} KUHP"
    
    return tindak_pidana, pasal


def parse_putusan(html: str) -> str:
    """
    Parse Putusan tab to extract the verdict
    
    Args:
        html: HTML content of the Putusan tab
    
    Returns:
        Putusan string (e.g., "Pidana Penjara Waktu Tertentu (1 Tahun 6 Bulan)")
    """
    soup = BeautifulSoup(html, 'lxml')
    
    putusan = ""
    
    # Method 1: Look for table with "Putusan" column header (Status Putusan table)
    tables = soup.find_all('table')
    
    for table in tables:
        # Check headers
        headers = table.find_all('th')
        header_texts = [h.get_text(strip=True).lower() for h in headers]
        
        # Look for "putusan" column - but not "tanggal putusan"
        putusan_idx = -1
        for i, h in enumerate(header_texts):
            # Must be exactly "putusan" column, not tanggal/status
            if h == 'putusan' or (h.endswith('putusan') and 'tanggal' not in h and 'status' not in h):
                putusan_idx = i
                break
        
        if putusan_idx >= 0:
            # Get data from rows
            rows = table.find_all('tr')
            for row in rows[1:]:  # Skip header row
                cells = row.find_all('td')
                if len(cells) > putusan_idx:
                    cell_text = cells[putusan_idx].get_text(strip=True)
                    # Check if it looks like a valid putusan
                    if cell_text and ('pidana' in cell_text.lower() or 'penjara' in cell_text.lower() or 
                                      'tahun' in cell_text.lower() or 'bulan' in cell_text.lower()):
                        putusan = cell_text
                        break
            if putusan:
                break
    
    # Method 2: Look for specific "Pidana Penjara Waktu Tertentu" pattern
    if not putusan:
        text_content = soup.get_text(separator=' ')
        text_content = re.sub(r'\s+', ' ', text_content)
        
        patterns = [
            # Pattern: Pidana Penjara Waktu Tertentu (X Tahun Y Bulan)
            r'(Pidana\s+Penjara\s+Waktu\s+Tertentu\s*[\(\[]?[^\)\]]*[\)\]]?)',
            # Pattern with duration in parens
            r'(Pidana\s+Penjara[^\(]*\([^\)]*(?:Tahun|Bulan)[^\)]*\))',
            # General pidana penjara with duration
            r'(Pidana\s+Penjara\s+selama\s+[^,\.;]+(?:tahun|bulan)[^,\.;]*)',
            r'([Pp]idana\s+[Pp]enjara[^,\.;]*(?:\d+|satu|dua|tiga|empat|lima|enam|tujuh|delapan|sembilan|sepuluh)[^,\.;]*(?:[Tt]ahun|[Bb]ulan)[^,\.;]*)',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text_content, re.IGNORECASE)
            if match:
                putusan = match.group(1).strip()
                # Clean up
                putusan = re.sub(r'\s+', ' ', putusan)
                if len(putusan) > 150:
                    putusan = putusan[:150] + "..."
                break
    
    # Method 3: Look in Amar Putusan section
    if not putusan:
        amar_section = soup.find(string=re.compile(r'Amar\s+Putusan', re.I))
        if amar_section:
            parent = amar_section.find_parent(['tr', 'div', 'td'])
            if parent:
                text = parent.get_text(separator=' ')
                match = re.search(r'[Pp]idana\s+[Pp]enjara[^,\.;]*(?:\d+[^,\.;]*(?:[Tt]ahun|[Bb]ulan))', text)
                if match:
                    putusan = match.group(0).strip()
    
    return putusan


def parse_barang_bukti(html: str) -> List[BarangBukti]:
    """
    Parse Barang Bukti tab to extract evidence items
    
    Based on SIPP HTML structure:
    - Tab content is in <div id="tabs18">
    - Table has id="tableDetilPerkara"
    - Evidence items are listed in numbered format: "1. [item] 2. [item] ..."
    
    Args:
        html: HTML content of the Barang Bukti tab
    
    Returns:
        List of BarangBukti objects
    """
    soup = BeautifulSoup(html, 'lxml')
    
    barang_bukti_list = []
    
    # Method 1: Look for tabs18 div (Barang Bukti tab content)
    tabs18 = soup.find('div', id='tabs18')
    if tabs18:
        # Find the table inside tabs18
        table = tabs18.find('table', id='tableDetilPerkara')
        if not table:
            table = tabs18.find('table')
        
        if table:
            rows = table.find_all('tr')
            for row in rows:
                cells = row.find_all('td')
                if len(cells) >= 2:
                    # Check for evidence list - look for cell with numbered items
                    for cell in cells:
                        cell_text = cell.get_text(strip=True)
                        # Check if this cell contains numbered barang bukti list
                        # Format: "1. ... 2. ... 3. ..."
                        if re.search(r'^\s*1\.\s*\d+\s*\([^)]+\)', cell_text) or \
                           re.search(r'1\.\s+\d+\s+\([satu|dua|tiga|empat|lima]', cell_text, re.I):
                            # Parse numbered items
                            items = parse_numbered_barang_bukti(cell_text)
                            barang_bukti_list.extend(items)
                            break
    
    # Method 2: Look for any table with tableDetilPerkara id
    if not barang_bukti_list:
        table = soup.find('table', id='tableDetilPerkara')
        if table:
            # Get all text from table and look for numbered pattern
            text = table.get_text(separator=' ')
            items = parse_numbered_barang_bukti(text)
            barang_bukti_list.extend(items)
    
    # Method 3: Look in general content for numbered barang bukti
    if not barang_bukti_list:
        # Get all text and look for numbered barang bukti pattern
        all_text = soup.get_text(separator=' ')
        # Clean up whitespace
        all_text = re.sub(r'\s+', ' ', all_text)
        items = parse_numbered_barang_bukti(all_text)
        barang_bukti_list.extend(items)
    
    return barang_bukti_list


def parse_numbered_barang_bukti(text: str) -> List[BarangBukti]:
    """
    Parse numbered barang bukti items from text
    
    Format examples:
    - "1. 1 (satu) Unit Handphone... 2. 1 (satu) Buah Jaket..."
    - "1. Pisau 2. Uang tunai..."
    
    Args:
        text: Text containing numbered items
    
    Returns:
        List of BarangBukti objects
    """
    items = []
    
    # Clean up text
    text = re.sub(r'\s+', ' ', text.strip())
    
    # Pattern to split by numbered items: "1. ... 2. ... 3. ..."
    # Match number followed by period and space
    pattern = r'(\d+)\.\s+'
    
    # Find all numbered positions
    matches = list(re.finditer(pattern, text))
    
    if not matches:
        return items
    
    # Extract each item between numbers
    for i, match in enumerate(matches):
        start = match.end()
        # End is either next number or end of string
        if i + 1 < len(matches):
            end = matches[i + 1].start()
        else:
            end = len(text)
        
        item_text = text[start:end].strip()
        
        # Skip if too short or looks like non-evidence content
        if len(item_text) < 3:
            continue
        
        # Skip date-like or administrative content
        skip_keywords = ['tanggal', 'pendaftaran', 'pelimpahan', 'klasifikasi', 
                        'penuntut', 'terdakwa', 'penasihat', 'dakwaan']
        if any(kw in item_text.lower()[:50] for kw in skip_keywords):
            continue
        
        # Parse the item - try to extract count and type
        # Pattern: "1 (satu) Unit Handphone..." or "1 (satu) Buah Jaket..."
        item_match = re.match(r'^(\d+)\s*\(([^)]+)\)\s*(unit|buah|lembar|bilah|potong|helai|set|pasang|batang|butir|bungkus|pak|botol|kantong|paket)?\s*(.+)', 
                             item_text, re.IGNORECASE)
        
        if item_match:
            count = item_match.group(1)
            count_word = item_match.group(2)
            unit = item_match.group(3) or ""
            description = item_match.group(4).strip()
            
            # Create jenis from count and unit
            jenis = f"{count} ({count_word}) {unit}".strip()
            
            items.append(BarangBukti(
                jenis=jenis,
                uraian_lengkap=description
            ))
        else:
            # Simple format - just use the text as description
            items.append(BarangBukti(
                jenis=f"Item {match.group(1)}",
                uraian_lengkap=item_text[:200] if len(item_text) > 200 else item_text
            ))
    
    return items
