"""
zentra_explore.py
=================
Phase 1 — Exploration Script: ZENTRA Cloud API

Purpose:
    Verify authentication, then pull the latest sensor readings
    from all discovered devices in the Nesma Partners account.

Platform : ZENTRA Cloud v1.0  (zentracloud.com)
API      : v4  (https://zentracloud.com/api/v4/)
Auth     : Authorization: Token <token>

Devices found in ZENTRA Cloud UI (Organization: Nesma Partners Sicim):
    - A4100990  |  KM 620-A4100990  |  Site: Al Lith / 5B
    - A4100989  |  KM-31-A4100989   |  Site: KM-31 / 5A
    - A4100988  |  TCF-A4100988     |  Site: TCF / Laydown

Flow:
    1. Verify authentication
    2. Fetch last 30 days of readings for each device
       (with 65-second delay between calls to respect rate limit)
    3. Print a full summary of all sensor types and latest values

Author  : Mudhawi Alshiha — Capgemini
Project : Nesma Package — Weather Monitoring (ZENTRA -> Cumulocity)
"""

import json
import time
import requests
from datetime import datetime, timedelta, timezone


# ──────────────────────────────────────────────────────────────────
# CONFIGURATION — only edit this section if something changes
# ──────────────────────────────────────────────────────────────────

# Get this from: zentracloud.com -> API (left sidebar) -> Keys tab
API_TOKEN = "583a85d2761ca1f5739db28115454bb664eb5d85"

BASE_URL  = "https://zentracloud.com/api/v4"

# Devices discovered from the ZENTRA Cloud UI
DEVICES = [
    {"serial": "A4100990", "name": "KM 620-A4100990", "site": "Al Lith / 5B"},
    {"serial": "A4100989", "name": "KM-31-A4100989",  "site": "KM-31 / 5A"},
    {"serial": "A4100988", "name": "TCF-A4100988",    "site": "TCF / Laydown"},
]

# How far back to look for data (days)
# Widened to 30 days because devices may not upload every day
LOOKBACK_DAYS = 30

# Delay between API calls to respect the 1 call/minute rate limit
RATE_LIMIT_DELAY_SECONDS = 65

# Standard headers for every request
HEADERS = {
    "Authorization" : f"Token {API_TOKEN}",
    "Accept"        : "application/json",
}


# ──────────────────────────────────────────────────────────────────
# HELPER FUNCTIONS
# ──────────────────────────────────────────────────────────────────

def print_section(title):
    """Print a clearly visible section divider."""
    print()
    print("=" * 60)
    print(f"  {title}")
    print("=" * 60)


def fetch_readings(serial, start_dt, end_dt):
    """
    Fetch sensor readings for one device over a given time window.
    Returns the parsed JSON response, or None on failure.
    """
    params = {
        "device_sn"     : serial,
        "start_date"    : start_dt.strftime("%Y-%m-%d %H:%M:%S"),
        "end_date"      : end_dt.strftime("%Y-%m-%d %H:%M:%S"),
        "output_format" : "json",
        "per_page"      : 10,
        "page_num"      : 1,
        "sort_by"       : "desc",
    }

    response = requests.get(
        f"{BASE_URL}/get_readings/",
        headers=HEADERS,
        params=params,
    )

    print(f"  Status code : {response.status_code}")

    if response.status_code == 401:
        print("  ERROR — Token is invalid or expired.")
        print("  Go to: zentracloud.com -> API -> Keys -> Copy token")
        return None

    if response.status_code == 429:
        print("  ERROR — Rate limit hit. Waiting 65 seconds...")
        time.sleep(65)
        return fetch_readings(serial, start_dt, end_dt)   # retry once

    if response.status_code != 200:
        print(f"  ERROR — {response.text[:300]}")
        return None

    return response.json()


def summarise_readings(readings):
    """
    Print a human-readable summary of all sensor types
    and the latest value for each.
    """
    if not isinstance(readings, dict):
        print("  Unexpected response format.")
        return

    data = readings.get("data", {})

    if not data:
        print("  No data returned for this time window.")
        print("  The device may not have uploaded recently.")
        return

    print()
    print("  Sensor summary:")
    for sensor_name, sensor_data in data.items():
        if not isinstance(sensor_data, list) or not sensor_data:
            continue

        entry        = sensor_data[0]
        metadata     = entry.get("metadata", {})
        reading_list = entry.get("readings", [])
        latest       = reading_list[0] if reading_list else {}

        print(f"    Sensor      : {sensor_name}")
        print(f"    Device SN   : {metadata.get('device_sn', 'n/a')}")
        print(f"    Sensor name : {metadata.get('sensor_name', 'n/a')}")
        print(f"    Units       : {metadata.get('units', 'unknown')}")
        print(f"    Latest value: {latest.get('value')}")
        print(f"    Latest time : {latest.get('datetime', 'n/a')}")
        print(f"    Error flag  : {latest.get('error_flag', False)}")
        print()


# ──────────────────────────────────────────────────────────────────
# STEP 1 — VERIFY AUTHENTICATION
# ──────────────────────────────────────────────────────────────────

print_section("STEP 1 — Verifying authentication")

auth_test = requests.get(
    f"{BASE_URL}/get_readings/",
    headers=HEADERS,
    params={
        "device_sn"     : DEVICES[0]["serial"],
        "start_date"    : "2026-06-01 00:00:00",
        "end_date"      : "2026-06-01 01:00:00",
        "output_format" : "json",
        "per_page"      : 1,
        "page_num"      : 1,
    }
)

print(f"  Status code : {auth_test.status_code}")

if auth_test.status_code == 401:
    print("  FAILED — Token is invalid.")
    print("  Go to: zentracloud.com -> API -> Keys -> Copy token")
    exit()

print("  Authentication OK — token is valid.")
print(f"  Waiting {RATE_LIMIT_DELAY_SECONDS}s before next call (rate limit)...")
time.sleep(RATE_LIMIT_DELAY_SECONDS)


# ──────────────────────────────────────────────────────────────────
# STEP 2 — FETCH READINGS FOR ALL DEVICES
# ──────────────────────────────────────────────────────────────────

print_section("STEP 2 — Fetching readings for all devices")

end_dt   = datetime.now(timezone.utc)
start_dt = end_dt - timedelta(days=LOOKBACK_DAYS)

print(f"  Time window : {start_dt.strftime('%Y-%m-%d')}  -->  "
      f"{end_dt.strftime('%Y-%m-%d')}  ({LOOKBACK_DAYS} days)")
print(f"  Rate limit  : {RATE_LIMIT_DELAY_SECONDS}s delay between devices")

all_results = {}

for index, device in enumerate(DEVICES):
    serial = device["serial"]
    name   = device["name"]
    site   = device["site"]

    print()
    print(f"  [{index + 1}/{len(DEVICES)}] Device : {name}")
    print(f"              Serial : {serial}")
    print(f"              Site   : {site}")

    readings = fetch_readings(serial, start_dt, end_dt)

    if readings:
        all_results[serial] = readings
        print()
        print("  Raw preview (first 800 chars):")
        print(json.dumps(readings, indent=2)[:800])
        summarise_readings(readings)

    # Wait between devices to respect rate limit
    # (skip the wait after the last device)
    if index < len(DEVICES) - 1:
        print(f"  Waiting {RATE_LIMIT_DELAY_SECONDS}s before next device...")
        time.sleep(RATE_LIMIT_DELAY_SECONDS)


# ──────────────────────────────────────────────────────────────────
# STEP 3 — OVERALL SUMMARY
# ──────────────────────────────────────────────────────────────────

print_section("STEP 3 — Overall summary")

print(f"  Devices queried   : {len(DEVICES)}")
print(f"  Devices with data : {len(all_results)}")
print()

for device in DEVICES:
    serial  = device["serial"]
    has_data = serial in all_results and bool(
        all_results[serial].get("data", {})
    )
    status = "OK — data received" if has_data else "No data / error"
    print(f"  {serial}  |  {device['name']:<25}  |  {status}")

print()
print("=" * 60)
print("  Exploration complete.")
print("  Next step: build the full integration script")
print("             (ZENTRA -> parse -> push to Cumulocity)")
print("=" * 60)

input("\nPress Enter to exit...")