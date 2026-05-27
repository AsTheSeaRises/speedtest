#!/usr/bin/env python3
"""
Network Speed Test Script
=========================
Measures download speed, upload speed, latency, and jitter.
Uses speedtest-cli if available, falls back to pure requests-based approach.

Usage:
    python speedtest.py
"""

import sys
import time
import statistics
import os

try:
    import requests
except ImportError:
    print("[ERROR] 'requests' library is required.")
    print("  Install with: pip install requests")
    sys.exit(1)


# ---------------------------------------------------------------------------
# Latency & Jitter
# ---------------------------------------------------------------------------

def measure_latency(host="1.1.1.1", count=7, timeout=5):
    """
    Measure latency and jitter using HTTP HEAD requests to a well-known host.

    Returns:
        (avg_latency_ms, jitter_ms) or (None, None) on failure.
    """
    latencies = []
    url = f"http://{host}/"

    for i in range(count):
        try:
            start = time.perf_counter()
            requests.head(url, timeout=timeout, allow_redirects=False)
            elapsed_ms = (time.perf_counter() - start) * 1000
            latencies.append(elapsed_ms)
        except requests.RequestException:
            continue
        time.sleep(0.15)

    if not latencies:
        return None, None

    avg_latency = statistics.mean(latencies)
    jitter = statistics.stdev(latencies) if len(latencies) > 1 else 0.0
    return avg_latency, jitter


# ---------------------------------------------------------------------------
# Download Speed
# ---------------------------------------------------------------------------

def measure_download_speed(size_mb=25, timeout=30):
    """
    Measure download speed by fetching a file of known size.

    Returns:
        (speed_mbps, total_bytes, elapsed_seconds) or (None, 0, 0) on failure.
    """
    test_urls = [
        f"https://speed.cloudflare.com/__down?bytes={size_mb * 1_000_000}",
        "https://proof.ovh.net/files/1Mb.dat",
        "http://speedtest.ftp.otenet.gr/files/test1Mb.db",
    ]

    for test_url in test_urls:
        try:
            start = time.perf_counter()
            response = requests.get(test_url, stream=True, timeout=timeout)
            response.raise_for_status()

            total_bytes = 0
            for chunk in response.iter_content(chunk_size=65536):
                if chunk:
                    total_bytes += len(chunk)

            elapsed = time.perf_counter() - start

            if elapsed > 0 and total_bytes > 0:
                speed_mbps = (total_bytes * 8) / (elapsed * 1_000_000)
                return speed_mbps, total_bytes, elapsed
        except requests.RequestException:
            continue

    return None, 0, 0


# ---------------------------------------------------------------------------
# Upload Speed
# ---------------------------------------------------------------------------

def measure_upload_speed(size_mb=10, timeout=30):
    """
    Measure upload speed by POST-ing random data to a test endpoint.

    Returns:
        (speed_mbps, total_bytes, elapsed_seconds) or (None, 0, 0) on failure.
    """
    test_urls = [
        "https://speed.cloudflare.com/__up",
        "https://httpbin.org/post",
        "https://postman-echo.com/post",
    ]

    data = os.urandom(size_mb * 1_000_000)

    for test_url in test_urls:
        try:
            start = time.perf_counter()
            response = requests.post(
                test_url,
                data=data,
                timeout=timeout,
                headers={"Content-Type": "application/octet-stream"},
            )
            elapsed = time.perf_counter() - start

            if response.status_code in (200, 201, 204) and elapsed > 0:
                speed_mbps = (len(data) * 8) / (elapsed * 1_000_000)
                return speed_mbps, len(data), elapsed
        except requests.RequestException:
            continue

    return None, 0, 0


# ---------------------------------------------------------------------------
# speedtest-cli backend (optional)
# ---------------------------------------------------------------------------

def try_speedtest_cli():
    """
    Attempt to use the speedtest-cli Python library for more accurate results.

    Returns:
        dict with results or None if speedtest-cli is not available.
    """
    try:
        import speedtest  # pip install speedtest-cli

        st = speedtest.Speedtest()
        st.get_best_server()

        download_bps = st.download()
        upload_bps = st.upload()
        ping_ms = st.results.ping

        server_name = st.results.server.get("sponsor", "Unknown")
        server_host = st.results.server.get("host", "")

        return {
            "download_mbps": download_bps / 1_000_000,
            "upload_mbps": upload_bps / 1_000_000,
            "latency_ms": ping_ms,
            "jitter_ms": None,  # speedtest-cli doesn't provide jitter
            "method": "speedtest-cli",
            "server": f"{server_name} ({server_host})",
        }
    except ImportError:
        return None
    except Exception as exc:
        print(f"  [speedtest-cli error: {exc}]")
        return None


# ---------------------------------------------------------------------------
# Requests-based backend
# ---------------------------------------------------------------------------

def run_requests_speedtest():
    """
    Run a full speed test using HTTP requests to public endpoints.

    Returns:
        dict with results.
    """
    # --- Latency ---
    print("  [1/3] Measuring latency ...", end=" ", flush=True)
    latency, jitter = measure_latency(count=7)
    if latency is not None:
        print(f"{latency:.1f} ms  (jitter: {jitter:.1f} ms)")
    else:
        print("FAILED")

    # --- Download ---
    print("  [2/3] Measuring download (25 MB) ...", end=" ", flush=True)
    dl_speed, dl_bytes, dl_time = measure_download_speed(size_mb=25)
    if dl_speed is not None:
        print(f"{dl_speed:.2f} Mbps  ({dl_bytes / 1_000_000:.1f} MB in {dl_time:.2f}s)")
    else:
        print("FAILED")

    # --- Upload ---
    print("  [3/3] Measuring upload (10 MB) ...", end=" ", flush=True)
    ul_speed, ul_bytes, ul_time = measure_upload_speed(size_mb=10)
    if ul_speed is not None:
        print(f"{ul_speed:.2f} Mbps  ({ul_bytes / 1_000_000:.1f} MB in {ul_time:.2f}s)")
    else:
        print("FAILED")

    return {
        "download_mbps": dl_speed,
        "upload_mbps": ul_speed,
        "latency_ms": latency,
        "jitter_ms": jitter,
        "method": "requests (HTTP-based)",
        "server": "Cloudflare / OVH / httpbin",
    }


# ---------------------------------------------------------------------------
# Formatting helpers
# ---------------------------------------------------------------------------

def format_speed(mbps):
    """Return a human-readable speed string."""
    if mbps is None:
        return "N/A"
    if mbps >= 1000:
        return f"{mbps / 1000:.2f} Gbps"
    return f"{mbps:.2f} Mbps"


def classify_speed(mbps):
    """Return a qualitative rating for download speed."""
    if mbps is None:
        return "Unknown"
    if mbps >= 100:
        return "Excellent"
    if mbps >= 25:
        return "Good"
    if mbps >= 10:
        return "Fair"
    if mbps >= 3:
        return "Poor"
    return "Very Poor"


def print_results(results):
    """Pretty-print the speed test results to the terminal."""
    print()
    print("=" * 52)
    print("           NETWORK SPEED TEST RESULTS")
    print("=" * 52)
    print(f"  Method ........ {results['method']}")
    print(f"  Server ........ {results['server']}")
    print("-" * 52)
    print(f"  Download ...... {format_speed(results['download_mbps'])}")
    print(f"  Upload ........ {format_speed(results['upload_mbps'])}")

    lat = results["latency_ms"]
    jit = results["jitter_ms"]
    print(f"  Latency ....... {lat:.1f} ms" if lat is not None else "  Latency ....... N/A")
    print(f"  Jitter ........ {jit:.1f} ms" if jit is not None else "  Jitter ........ N/A")

    rating = classify_speed(results["download_mbps"])
    print("-" * 52)
    print(f"  Rating ........ {rating}")
    print("=" * 52)
    print()


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    """Entry point: run the speed test and display results."""
    print()
    print("=" * 52)
    print("           NETWORK SPEED TEST")
    print("=" * 52)
    print()

    # Prefer speedtest-cli when available for best accuracy
    print("  Checking for speedtest-cli ...", end=" ", flush=True)
    results = try_speedtest_cli()

    if results is not None:
        print("found!")
        print()
        print_results(results)
    else:
        print("not installed, falling back to HTTP method.")
        print()
        results = run_requests_speedtest()
        print_results(results)

    return results


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n  [INFO] Speed test cancelled by user.")
        sys.exit(130)
    except Exception as exc:
        print(f"\n  [ERROR] Unexpected error: {exc}")
        sys.exit(1)
