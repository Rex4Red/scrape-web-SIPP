"""
Data models for SIPP Web Scraping Bot
"""
from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class BarangBukti:
    """Model for evidence item"""
    jenis: str = ""
    uraian_lengkap: str = ""


@dataclass
class CaseData:
    """Model for case data extracted from SIPP"""
    nomor_perkara: str = ""
    klasifikasi_perkara: str = ""
    tindak_pidana: str = ""
    pasal: str = ""
    putusan: str = ""
    barang_bukti: List[BarangBukti] = field(default_factory=list)
    detail_url: str = ""
    
    def to_dict(self) -> dict:
        """Convert to dictionary for export"""
        barang_bukti_str = "; ".join([
            f"{bb.jenis}: {bb.uraian_lengkap}" 
            for bb in self.barang_bukti
        ]) if self.barang_bukti else ""
        
        return {
            "Nomor Perkara": self.nomor_perkara,
            "Klasifikasi Perkara": self.klasifikasi_perkara,
            "Tindak Pidana": self.tindak_pidana,
            "Pasal": self.pasal,
            "Putusan": self.putusan,
            "Barang Bukti": barang_bukti_str,
            "Detail URL": self.detail_url
        }


@dataclass
class CaseLink:
    """Model for case link from list page"""
    nomor_perkara: str
    status_perkara: str
    detail_url: str
