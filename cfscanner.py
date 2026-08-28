"""CloudflareSpeedTest wrapper: run exe + parse CSV."""
import subprocess
import csv
from .models import IPRecord, ScannerConfig
import re

IP_LINE = re.compile(r"^\s*(\d+\.\d+\.\d+\.\d+)\s+")

EXPECTED_CSV_HEADER = {"IP 地址", "已发送", "已接收",
                       "丢包率", "平均延迟", "下载速度(MB/s)", "地区码"}


def run_cf_speedtest(config: ScannerConfig) -> subprocess.CompletedProcess:
    """Run cfst.exe, print command, wait for completion, return result."""
    cmd = [config.exe_path, "-o", config.output_csv,
           "-n", str(config.test_count),
           "-t", str(config.thread_count),
           "-p", str(config.result_count)]
    if config.ip_file:
        cmd.extend(["-f", config.ip_file])
    print(f"[CF] {' '.join(cmd)}")
    return subprocess.run(cmd, capture_output=True, text=True,
                          timeout=config.timeout_minutes * 60)


def parse_cf_csv(path: str, limit: int = 100) -> list[IPRecord]:
    """Parse CloudflareSpeedTest CSV into IPRecord list.
    Only reads first `limit` data rows (default 10) for performance.
    Raises ValueError with 3 raw sample lines if header column names differ."""
    records: list[IPRecord] = []
    with open(path, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        header_set = set(reader.fieldnames or [])
        if not EXPECTED_CSV_HEADER.issubset(header_set):
            f.seek(0)
            lines = [next(f) for _ in range(3)]
            raise ValueError(
                f"CSV header mismatch.\nExpected: {EXPECTED_CSV_HEADER}\n"
                f"Got: {header_set}\nSample lines:\n{''.join(lines)}"
            )
        for i, row in enumerate(reader):
            if i >= limit:
                break
            records.append(IPRecord(
                ip=row["IP 地址"],
                latency_ms=float(row["平均延迟"]),
                download_speed_mbps=float(row["下载速度(MB/s)"]),
                packet_loss_pct=float(row["丢包率"]),
                region_iata=row["地区码"],
            ))
    return records



def parse_cf_httping_stdout(stdout: str) -> list[IPRecord]:
    """Parse CFST stdout output from -httping mode.

    Supports two output formats (auto-detected by column count):

    cfst.exe >= v2.3.5 (7 columns):
      IP          sent  recv  loss%  latency  speed   colo
      1.1.1.1     4     4     0.00   10.00    25.50   HKG

    cfst.exe < v2.3.5 (5-6 columns, legacy):
      IP          latency  sent  recv  loss%  [colo]
      1.1.1.1     10.00    3     3     0.00   [HKG]
    """
    records: list[IPRecord] = []
    for line in stdout.splitlines():
        line = line.strip()
        m = IP_LINE.match(line)
        if not m:
            continue
        parts = line.split()
        try:
            ip = m.group(1)
            n = len(parts)
            if n >= 7:
                # v2.3.5+ format: parts = [IP, sent, recv, loss%, latency, speed, colo]
                latency = float(parts[4])
                speed = float(parts[5])
                loss_str = parts[3].rstrip("%")
                loss_pct = float(loss_str) if loss_str else 0.0
                colo = parts[6]
            elif n >= 5:
                # Legacy format: parts = [IP, latency, sent, recv, loss%, (colo)]
                latency = float(parts[1])
                speed = 0.0
                loss_str = parts[4].rstrip("%") if n >= 5 else "0"
                loss_pct = float(loss_str) if loss_str else 0.0
                colo = parts[5] if n >= 6 else ""
            else:
                continue
            records.append(IPRecord(
                ip=ip,
                latency_ms=latency,
                download_speed_mbps=speed,
                packet_loss_pct=loss_pct,
                region_iata=colo,
            ))
        except (ValueError, IndexError):
            continue
    return records