"""IP filtering + IATA-to-country mapping + result save/load."""
import json
from .models import IPRecord, FilterCriteria

# IATA airport codes -> ISO country codes (major Cloudflare PoPs)
IATA_COUNTRY = {
    # Europe
    "LHR": "GB", "LGW": "GB", "MAN": "GB",
    "CDG": "FR", "MRS": "FR",
    "FRA": "DE", "MUC": "DE", "DUS": "DE",
    "AMS": "NL",
    "MXP": "IT", "FCO": "IT",
    "MAD": "ES", "BCN": "ES",
    "ARN": "SE", "CPH": "DK", "ZRH": "CH",
    "VIE": "AT", "WAW": "PL", "DUB": "IE",
    "HEL": "FI", "OSL": "NO",
    # Americas
    "LAX": "US", "SFO": "US", "ORD": "US", "DFW": "US",
    "JFK": "US", "EWR": "US", "IAD": "US", "ATL": "US",
    "MIA": "US", "SEA": "US", "DEN": "US", "PHX": "US",
    "MSP": "US", "DTW": "US", "BOS": "US", "HNL": "US",
    "YUL": "CA", "YYZ": "CA", "YVR": "CA",
    "GRU": "BR", "GIG": "BR", "EZE": "AR", "SCL": "CL",
    "BOG": "CO", "LIM": "PE", "MEX": "MX",
    # Asia
    "NRT": "JP", "HND": "JP", "KIX": "JP", "NGO": "JP",
    "ICN": "KR", "GMP": "KR",
    "SIN": "SG",
    "HKG": "HK",
    "TPE": "TW",
    "PVG": "CN", "CAN": "CN", "HGH": "CN", "NGB": "CN",
    "BOM": "IN", "DEL": "IN", "MAA": "IN", "BLR": "IN",
    "BKK": "TH", "KUL": "MY", "CGK": "ID",
    "MNL": "PH", "SGN": "VN",
    "DXB": "AE",
    # Oceania
    "SYD": "AU", "MEL": "AU", "BNE": "AU", "PER": "AU",
    "AKL": "NZ",
    # More Europe
    "BRU": "BE", "LIS": "PT", "IST": "TR",
    "DME": "RU", "SVO": "RU",
    "PRG": "CZ", "BUD": "HU", "ATH": "GR", "OTP": "RO",
    # More Americas
    "PDX": "US", "STL": "US", "CLE": "US",
    "YOW": "CA", "YEG": "CA", "YYC": "CA",
    # More Asia / Middle East
    "MFM": "MO",
    "PEK": "CN", "SHA": "CN", "SZX": "CN", "CTU": "CN",
    "CKG": "CN", "XIY": "CN", "WUH": "CN", "XMN": "CN",
    "KMG": "CN", "TNA": "CN", "DLC": "CN", "CGO": "CN",
    "CTS": "JP", "FUK": "JP", "OKA": "JP",
    "PUS": "KR", "CJU": "KR",
    "KHH": "TW",
    "HYD": "IN", "CCU": "IN", "AMD": "IN",
    "CNX": "TH", "HKT": "TH",
    "DAD": "VN", "HAN": "VN",
    "DPS": "ID", "SUB": "ID",
    "PEN": "MY", "CEB": "PH",
    "TLV": "IL", "DOH": "QA", "AUH": "AE",
    # Direct country codes (cfst.exe fallback)
    "CN": "CN",
}


def enrich_region(records: list[IPRecord]) -> list[IPRecord]:
    """Fill region_country by looking up region_iata in IATA_COUNTRY."""
    for r in records:
        r.region_country = IATA_COUNTRY.get(r.region_iata, r.region_iata)
    return records


def apply_all_filters(records: list[IPRecord],
                      criteria: FilterCriteria) -> list[IPRecord]:
    """Apply all filters in one pass. O(n), single result list."""
    codes = ({c.upper() for c in criteria.country_codes}
             if criteria.country_codes else None)
    ml = criteria.max_latency_ms
    ms = criteria.min_speed_mbps
    mp = criteria.max_packet_loss_pct

    if not codes and ml is None and ms is None and mp is None:
        if criteria.max_results and len(records) > criteria.max_results:
            return records[:criteria.max_results]
        return records

    result = []
    for r in records:
        if codes is not None:
            rc = r.region_country.upper()
            if rc not in codes and r.region_iata.upper() not in codes:
                continue
        if ml is not None and r.latency_ms > ml:
            continue
        if ms is not None and r.download_speed_mbps < ms:
            continue
        if mp is not None and r.packet_loss_pct > mp:
            continue
        result.append(r)

    if criteria.max_results and len(result) > criteria.max_results:
        result = result[:criteria.max_results]
    return result


def save_results(records: list[IPRecord], path: str) -> None:
    """Save filtered results as JSON."""
    data = [{"ip": r.ip, "port": r.port, "region": r.region_country,
             "region_iata": r.region_iata,
             "latency_ms": r.latency_ms,
             "download_speed_mbps": r.download_speed_mbps,
             "packet_loss_pct": r.packet_loss_pct,
             "timestamp": r.timestamp} for r in records]
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"[Filter] Saved {len(records)} records -> {path}")


def load_results(path: str) -> list[IPRecord]:
    """Load filtered results from JSON."""
    with open(path, encoding="utf-8") as f:
        return [IPRecord(**d) for d in json.load(f)]


def translate_to_iata(codes: list[str]) -> list[str]:
    """Translate 2-letter country codes to IATA airport codes for -cfcolo.

    Accepts both 2-letter country codes and 3-letter IATA codes.
    3-letter codes are passed through as-is.
    Returns deduplicated list of IATA codes.
    """
    if not codes:
        return []

    # Reverse mapping: country_code -> [IATA codes]
    # Skip self-mapping entries like "CN": "CN"
    country_to_iata: dict[str, list[str]] = {}
    for iata, country in IATA_COUNTRY.items():
        if len(iata) == 3 and len(country) == 2 and iata != country:
            country_to_iata.setdefault(country, []).append(iata)

    result: list[str] = []
    seen: set[str] = set()
    for code in codes:
        code = code.strip().upper()
        if not code:
            continue
        if len(code) == 2 and code in country_to_iata:
            for iata in country_to_iata[code]:
                if iata not in seen:
                    result.append(iata)
                    seen.add(iata)
        elif len(code) == 3:
            if code not in seen:
                result.append(code)
                seen.add(code)
    return result


__all__ = [
    "IPRecord", "FilterCriteria", "IATA_COUNTRY",
    "enrich_region", "apply_all_filters",
    "save_results", "load_results", "translate_to_iata",
]
