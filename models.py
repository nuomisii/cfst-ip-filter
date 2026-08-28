from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass
class IPRecord:
    """Single Cloudflare IP test result."""
    ip: str
    port: int = 443
    region_iata: str = ""         # e.g. LHR, NRT, LAX
    region_country: str = ""      # e.g. GB, JP, US (mapped from IATA)
    latency_ms: float = 0.0
    download_speed_mbps: float = 0.0
    packet_loss_pct: float = 0.0
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())


@dataclass
class ScannerConfig:
    """Parameters for CloudflareSpeedTest.exe."""
    exe_path: str
    output_csv: str = "result.csv"
    ip_file: Optional[str] = None
    thread_count: int = 4
    test_count: int = 400
    result_count: int = 20
    timeout_minutes: int = 10


@dataclass
class FilterCriteria:
    """Filter thresholds. None = skip this filter."""
    country_codes: Optional[list[str]] = None
    max_latency_ms: Optional[float] = None
    min_speed_mbps: Optional[float] = None
    max_packet_loss_pct: Optional[float] = None
    max_results: Optional[int] = 20


@dataclass
class V2RayProfile:
    """Thin wrapper around ProfileItem table row fields we care about."""
    index_id: str
    remarks: str
    address: str
    port: int
    sni: str
    request_host: str
    is_sub: int
    sub_id: Optional[str] = None
    network: str = ""
    stream_security: str = ""
    config_type: int = 5
    core_type: Optional[int] = None


__all__ = ["IPRecord", "ScannerConfig", "FilterCriteria", "V2RayProfile"]
