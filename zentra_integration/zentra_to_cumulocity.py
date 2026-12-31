"""
zentra_to_cumulocity.py
=======================
Phase 2 — Integration Script: ZENTRA Cloud -> Cumulocity IoT

Flow:
    1. Loop over the known ZENTRA devices (see KNOWN_DEVICES below)
    2. For each device:
        a. Check if it already exists in Cumulocity (by serial number)
        b. If not, create it
        c. Fetch latest sensor readings from ZENTRA
        d. Push each reading as a Cumulocity measurement

Credentials are read from environment variables — set these
before running (PowerShell example):

    $env:ZENTRA_TOKEN = "your_zentra_token_here"
    $env:C8Y_PASSWORD = "your_cumulocity_password_here"
    python zentra_to_cumulocity.py

NOTE on device discovery:
    ZENTRA API v3/v4 has no endpoint to list devices automatically —
    the only endpoint available is get_readings, which requires a
    serial number you already know. This is confirmed in METER's
    own documentation and release notes; v3 and v4 share identical
    docs, and device discovery is only planned for the newer v5
    platform (ZENTRA Cloud 2.0). Until this account migrates to v5,
    devices are maintained in the KNOWN_DEVICES list below — add a
    line there whenever a new weather station is provisioned.

Author  : Mudhawi Alshiha — Capgemini
Project : Nesma Package — Weather Monitoring
"""

import os
import sys
import time
import requests
from datetime import datetime, timedelta, timezone


# ─────────────────────────────────────────────────────────────
# CONFIGURATION
# ─────────────────────────────────────────────────────────────

# ZENTRA — token is read from environment variable, never hardcoded
ZENTRA_TOKEN = os.environ.get("ZENTRA_TOKEN")
ZENTRA_BASE  = "https://zentracloud.com/api/v4"

# Cumulocity
C8Y_BASE     = "https://aramdigi.eu-latest.cumulocity.com"
C8Y_USER     = "mudhawi.alshiha@capgemini.com"
C8Y_PASSWORD = os.environ.get("C8Y_PASSWORD")


# ─────────────────────────────────────────────────────────────

LOOKBACK_MINUTES = 1440   # How far back to fetch readings (minutes). 
# Delay between ZENTRA API calls (rate limit: 1 call/min)
RATE_LIMIT_DELAY = 65


# ─────────────────────────────────────────────────────────────
# STARTUP CHECKS — fail fast with a clear message if config is missing
# ─────────────────────────────────────────────────────────────

def check_environment():
    missing = []
    if not ZENTRA_TOKEN:
        missing.append("ZENTRA_TOKEN")
    if not C8Y_PASSWORD:
        missing.append("C8Y_PASSWORD")

    if missing:
        print("=" * 60)
        print("  STARTUP ERROR — missing environment variables")
        print("=" * 60)
        for name in missing:
            print(f"  Missing: {name}")
        print()
        print("  Set them in PowerShell before running, e.g.:")
        print('    $env:ZENTRA_TOKEN = "your_zentra_token_here"')
        print('    $env:C8Y_PASSWORD = "your_cumulocity_password_here"')
        print("    python zentra_to_cumulocity.py")
        sys.exit(1)


ZENTRA_HEADERS = {}  # populated after env check in main()
C8Y_AUTH = None       # populated after env check in main()


# ─────────────────────────────────────────────────────────────
# HELPERS — printing
# ─────────────────────────────────────────────────────────────

def section(title):
    print()
    print("=" * 60)
    print(f"  {title}")
    print("=" * 60)

def ok(msg):
    print(f"  [OK]    {msg}")

def info(msg):
    print(f"  [INFO]  {msg}")

def warn(msg):
    print(f"  [WARN]  {msg}")

def err(msg):
    print(f"  [ERROR] {msg}")


# ─────────────────────────────────────────────────────────────
# STEP 0 — KNOWN DEVICES
# ─────────────────────────────────────────────────────────────
# ZENTRA v3/v4 has no API endpoint to list devices automatically
# (confirmed against METER's official documentation). The only
# endpoint available is get_readings, which requires a serial
# number you already know. So this list is maintained manually —
# add a new entry here whenever a new weather station is added
# to the Nesma Partners Sicim organization in ZENTRA Cloud.

KNOWN_DEVICES = [
    {"serial": "A4100990", "name": "KM 620-A4100990",  "site": "Al Lith / 5B"},
    {"serial": "A4100989", "name": "KM-31-A4100989",   "site": "KM-31 / 5A"},
    {"serial": "A4100988", "name": "TCF-A4100988",     "site": "TCF / Laydown"},
]


# ─────────────────────────────────────────────────────────────
# STEP 1 — CUMULOCITY: find or create a device
# ─────────────────────────────────────────────────────────────

def find_device_in_cumulocity(serial):
    """
    Search Cumulocity for a managed object whose name contains
    the device serial number. Returns the object ID if found,
    or None if not found.
    """
    response = requests.get(
        f"{C8Y_BASE}/inventory/managedObjects",
        auth=C8Y_AUTH,
        params={"query": f"name eq '*{serial}*'", "pageSize": 5},
    )
    if response.status_code != 200:
        warn(f"Search failed ({response.status_code}): {response.text[:200]}")
        return None

    items = response.json().get("managedObjects", [])
    if items:
        device_id = items[0]["id"]
        ok(f"Found existing device in Cumulocity: id={device_id}")
        return device_id
    return None


def create_device_in_cumulocity(device):
    """
    Create a new managed object in Cumulocity for a ZENTRA weather station.
    Returns the new object ID.

    Note: Cumulocity sometimes returns an empty body on a successful
    201 Created response, so we don't rely on parsing the POST response.
    Instead, after creating, we look the device up by serial number to
    get its real ID — the same lookup used for existing devices.
    """
    serial = device["serial"]
    payload = {
        "name":              device["name"],
        "type":              "c8y_ZentraWeatherStation",
        "c8y_IsDevice":      {},
        "zentra_serial":     serial,
        "zentra_site":       device["site"],
        "zentra_sensor":     "ATMOS 41W",
        "c8y_Hardware": {
            "serialNumber": serial,
            "model":        "ATMOS 41W",
            "revision":     "1.0",
        },
        "c8y_SupportedMeasurements": [
            "zentra_AirTemperature", "zentra_AtmosphericPressure",
            "zentra_WindSpeed",      "zentra_WindDirection",
            "zentra_GustSpeed",      "zentra_SolarRadiation",
            "zentra_Precipitation",  "zentra_VaporPressure",
            "zentra_VPD",            "zentra_RHSensorTemp",
            "zentra_Battery",
        ],
    }

    response = requests.post(
        f"{C8Y_BASE}/inventory/managedObjects",
        auth=C8Y_AUTH,
        headers={"Content-Type": "application/vnd.com.nsn.cumulocity.managedObject+json"},
        json=payload,
    )

    if response.status_code not in (200, 201):
        err(f"Device creation failed ({response.status_code}): {response.text[:300]}")
        return None

    ok(f"Cumulocity accepted device creation (status {response.status_code})")

    # The response body may be empty even on success — try to parse it,
    # but don't treat a parse failure as an error.
    if response.text.strip():
        try:
            device_id = response.json().get("id")
            if device_id:
                ok(f"Created device in Cumulocity: id={device_id}")
                return device_id
        except Exception:
            pass  # fall through to lookup

    # Body was empty or unusable — look the device up to get its ID.
    info("POST response had no usable body — looking up the new device...")
    time.sleep(2)  # brief pause to let Cumulocity index the new object
    device_id = find_device_in_cumulocity(serial)
    if device_id:
        ok(f"Confirmed device in Cumulocity via lookup: id={device_id}")
        return device_id

    err("Device was created but could not be found via lookup.")
    return None


def get_or_create_device(device):
    """Find an existing device or create it. Returns Cumulocity device ID."""
    info(f"Checking Cumulocity for device: {device['serial']}")
    device_id = find_device_in_cumulocity(device["serial"])
    if device_id:
        return device_id
    info("Not found — creating new device...")
    return create_device_in_cumulocity(device)


# ─────────────────────────────────────────────────────────────
# STEP 2 — ZENTRA: fetch readings for one device
# ─────────────────────────────────────────────────────────────

def fetch_zentra_readings(serial):
    """
    Fetch the last LOOKBACK_MINUTES of readings for one device.
    Returns parsed JSON or None on failure.
    """
    end_dt   = datetime.now(timezone.utc)
    start_dt = end_dt - timedelta(minutes=LOOKBACK_MINUTES)

    params = {
        "device_sn":     serial,
        "start_date":    start_dt.strftime("%Y-%m-%d %H:%M:%S"),
        "end_date":      end_dt.strftime("%Y-%m-%d %H:%M:%S"),
        "output_format": "json",
        "per_page":      100,      # get as many readings as possible
        "page_num":      1,
        "sort_by":       "desc",
    }

    response = requests.get(
        f"{ZENTRA_BASE}/get_readings/",
        headers=ZENTRA_HEADERS,
        params=params,
    )

    info(f"ZENTRA readings status: {response.status_code}")

    if response.status_code == 429:
        warn("Rate limit hit — waiting 65s and retrying...")
        time.sleep(65)
        return fetch_zentra_readings(serial)

    if response.status_code != 200:
        err(f"ZENTRA error: {response.text[:200]}")
        return None

    return response.json()


# ─────────────────────────────────────────────────────────────
# STEP 3 — CUMULOCITY: push one measurement
# ─────────────────────────────────────────────────────────────

# Maps ZENTRA sensor names to clean Cumulocity fragment names
SENSOR_MAP = {
    "Air Temperature":       ("zentra_AirTemperature",       "temperature",  "T"),
    "Atmospheric Pressure":  ("zentra_AtmosphericPressure",  "pressure",     "P"),
    "Wind Speed":            ("zentra_WindSpeed",            "speed",        "v"),
    "Wind Direction":        ("zentra_WindDirection",        "direction",    "deg"),
    "Gust Speed":            ("zentra_GustSpeed",            "speed",        "v"),
    "Solar Radiation":       ("zentra_SolarRadiation",       "radiation",    "W"),
    "Precipitation":         ("zentra_Precipitation",        "precipitation","mm"),
    "Vapor Pressure":        ("zentra_VaporPressure",        "pressure",     "P"),
    "VPD":                   ("zentra_VPD",                  "vpd",          "P"),
    "RH Sensor Temp":        ("zentra_RHSensorTemp",         "temperature",  "T"),
    "Battery Percent":       ("zentra_Battery",              "percent",      "%"),
    "Battery Voltage":       ("zentra_Battery",              "voltage",      "mV"),
    "Max Air Temperature":   ("zentra_AirTemperature",       "max",          "T"),
    "Min Air Temperature":   ("zentra_AirTemperature",       "min",          "T"),
    "Max Precip Rate":       ("zentra_Precipitation",        "maxRate",      "mm/h"),
    "EC":                    ("zentra_EC",                   "ec",           "mS/cm"),
    "Tilt Angle":            ("zentra_TiltAngle",            "angle",        "deg"),
}


def push_measurement(device_id, sensor_name, value, unit, timestamp_str):
    """
    Push a single sensor reading to Cumulocity as a measurement.
    timestamp_str is the datetime string from ZENTRA, e.g.
    "2026-05-30 23:55:00+03:00" (note the space, not "T").
    """
    if sensor_name not in SENSOR_MAP:
        return   # skip unmapped sensors (Drop Counts, Spoon Tips)

    fragment_name, series_name, unit_symbol = SENSOR_MAP[sensor_name]

    # ZENTRA timestamps use a space instead of "T" between date and time,
    # which datetime.fromisoformat() does not accept directly. Replace
    # only the first space (between date and time), not any later ones.
    try:
        ts = datetime.fromisoformat(timestamp_str.replace(" ", "T", 1))
        c8y_time = ts.strftime("%Y-%m-%dT%H:%M:%S.000Z")
    except Exception:
        warn(f"Could not parse timestamp '{timestamp_str}' — using current time instead.")
        c8y_time = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")

    payload = {
        "source": {"id": device_id},
        "time":   c8y_time,
        "type":   fragment_name,
        fragment_name: {
            series_name: {
                "value": value,
                "unit":  unit.strip() if unit else unit_symbol,
            }
        },
    }

    response = requests.post(
        f"{C8Y_BASE}/measurement/measurements",
        auth=C8Y_AUTH,
        headers={"Content-Type": "application/vnd.com.nsn.cumulocity.measurement+json"},
        json=payload,
    )

    if response.status_code not in (200, 201):
        warn(f"Measurement push failed for {sensor_name}: {response.status_code}")
    else:
        ok(f"Pushed: {sensor_name} = {value} {unit.strip() if unit else unit_symbol} @ {c8y_time}")


# ─────────────────────────────────────────────────────────────
# STEP 4 — process one device end-to-end
# ─────────────────────────────────────────────────────────────

def process_device(device):
    serial = device["serial"]
    name   = device["name"]

    section(f"Device: {name} ({serial})")

    # 1. Get or create device in Cumulocity
    device_id = get_or_create_device(device)
    if not device_id:
        err("Could not get/create device — skipping.")
        return 0

    # 2. Wait before hitting ZENTRA (rate limit)
    info(f"Waiting {RATE_LIMIT_DELAY}s before fetching ZENTRA readings...")
    time.sleep(RATE_LIMIT_DELAY)

    # 3. Fetch readings from ZENTRA
    info(f"Fetching last {LOOKBACK_MINUTES} minutes of readings from ZENTRA...")
    data = fetch_zentra_readings(serial)
    if not data:
        err("No data returned from ZENTRA.")
        return 0

    sensor_data = data.get("data", {})
    if not sensor_data:
        warn("ZENTRA returned empty data for this time window.")
        warn(f"Try widening LOOKBACK_MINUTES (currently {LOOKBACK_MINUTES}).")
        return 0

    # 4. Push each sensor reading to Cumulocity
    pushed = 0
    for sensor_name, sensor_list in sensor_data.items():
        if not sensor_list:
            continue
        entry    = sensor_list[0]
        metadata = entry.get("metadata", {})
        readings = entry.get("readings",  [])
        unit     = metadata.get("units", "")

        for reading in readings:
            value     = reading.get("value")
            timestamp = reading.get("datetime")
            err_flag  = reading.get("error_flag", False)

            if value is None or err_flag:
                continue   # skip null or erroneous readings

            push_measurement(device_id, sensor_name, value, unit, timestamp)
            pushed += 1

    info(f"Total measurements pushed for {serial}: {pushed}")
    return pushed


# ─────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────

def main():
    check_environment()

    # Populate auth structures now that we know env vars are present
    global ZENTRA_HEADERS, C8Y_AUTH
    ZENTRA_HEADERS = {
        "Authorization": f"Token {ZENTRA_TOKEN}",
        "Accept":        "application/json",
    }
    C8Y_AUTH = (C8Y_USER, C8Y_PASSWORD)

    section("ZENTRA -> Cumulocity Integration — Phase 2")
    info(f"Lookback     : last {LOOKBACK_MINUTES} minutes")
    info(f"Cumulocity   : {C8Y_BASE}")
    info(f"ZENTRA base  : {ZENTRA_BASE}")

    # Use the maintained known-device list (v4 has no list endpoint)
    devices = KNOWN_DEVICES
    info(f"Using known device list — v4 has no device-listing endpoint")

    info(f"Devices to process : {len(devices)}")

    total_pushed = 0

    for index, device in enumerate(devices):
        pushed = process_device(device)
        total_pushed += pushed

        # Wait between devices (except after the last one)
        if index < len(devices) - 1:
            info(f"Waiting {RATE_LIMIT_DELAY}s before next device...")
            time.sleep(RATE_LIMIT_DELAY)

    section("Run complete")
    info(f"Total measurements pushed to Cumulocity: {total_pushed}")
    input("\nPress Enter to exit...")


if __name__ == "__main__":
    main()