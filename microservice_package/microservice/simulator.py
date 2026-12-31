import requests
import random
import time
from datetime import datetime, timezone

# ============================================================
# CONFIGURATION
# ============================================================

C8Y_BASE_URL  = "https://aramdigi.eu-latest.cumulocity.com"
C8Y_USERNAME  = "mudhawi.alshiha@capgemini.com"
C8Y_PASSWORD  = "your_cumulocity_password"   # replace with real password

SEND_INTERVAL = 5   # seconds between measurement rounds

# Alarm thresholds
ALARM_THRESHOLDS = {
    "Temperature":      {"high": 80.0,  "severity": "MAJOR",    "text": "High temperature detected"},
    "Humidity":         {"high": 85.0,  "severity": "WARNING",  "text": "High humidity detected"},
    "Speed":            {"high": 100.0, "severity": "WARNING",  "text": "Speed limit exceeded"},
    "FuelLevelPercent": {"low":  15.0,  "severity": "MAJOR",    "text": "Low fuel level"},
    "Pressure":         {"high": 8.5,   "severity": "CRITICAL", "text": "High pressure — check immediately"},
    "Vibration":        {"high": 15.0,  "severity": "MAJOR",    "text": "Abnormal vibration detected"},
    "Power":            {"high": 40.0,  "severity": "WARNING",  "text": "High power consumption"},
}

# ============================================================
# DEVICE DEFINITIONS
# All hardware/firmware fields are realistic for each device
# category — matching actual commercial products used in IoT.
# ============================================================

DEVICES = [
    # --------------------------------------------------------
    # TYPE 1: Industrial Temperature & Humidity Sensors
    # Based on: Sensirion SHT85 sensor with Advantech WISE-4012
    # data acquisition module — widely used in factory/warehouse
    # environment monitoring.
    # --------------------------------------------------------
    {
        "name": "TempSensor-A1",
        "type": "c8y_TemperatureSensor",
        "hardware": {
            "serialNumber": "WISE-4012-A1-00421",
            "model":        "Advantech WISE-4012",
            "revision":     "Rev C"
        },
        "firmware": {
            "name":    "WISE-4012-FW",
            "version": "1.6.2",
            "url":     "https://support.advantech.com/firmware/WISE-4012/1.6.2"
        },
        "mobile": {
            "imei":  "352099001761481",
            "iccid": "8944501011922447490"
        },
        "measurements": {
            "c8y_Temperature": {"Temperature":  {"unit": "C", "min": 18.0, "max": 95.0, "start": 22.0, "drift": 0.5}},
            "c8y_Humidity":    {"Humidity":     {"unit": "%", "min": 20.0, "max": 90.0, "start": 55.0, "drift": 1.0}},
            "c8y_Battery":     {"Voltage":      {"unit": "V", "min": 3.0,  "max": 4.2,  "start": 4.1,  "drift": 0.01}}
        }
    },
    {
        "name": "TempSensor-B2",
        "type": "c8y_TemperatureSensor",
        "hardware": {
            "serialNumber": "WISE-4012-B2-00438",
            "model":        "Advantech WISE-4012",
            "revision":     "Rev C"
        },
        "firmware": {
            "name":    "WISE-4012-FW",
            "version": "1.6.2",
            "url":     "https://support.advantech.com/firmware/WISE-4012/1.6.2"
        },
        "mobile": {
            "imei":  "352099001761502",
            "iccid": "8944501011922447512"
        },
        "measurements": {
            "c8y_Temperature": {"Temperature":  {"unit": "C", "min": 18.0, "max": 95.0, "start": 35.0, "drift": 0.8}},
            "c8y_Humidity":    {"Humidity":     {"unit": "%", "min": 20.0, "max": 90.0, "start": 40.0, "drift": 0.5}},
            "c8y_Battery":     {"Voltage":      {"unit": "V", "min": 3.0,  "max": 4.2,  "start": 3.8,  "drift": 0.01}}
        }
    },

    # --------------------------------------------------------
    # TYPE 2: Fleet Vehicle GPS Trackers
    # Based on: Teltonika FMB920 — a widely deployed commercial
    # vehicle GPS tracker with CAN bus integration for fuel and
    # engine data. Used across Saudi Arabia logistics fleets.
    # --------------------------------------------------------
    {
        "name": "Vehicle-Tracker-01",
        "type": "c8y_FleetVehicle",
        "hardware": {
            "serialNumber": "FMB920-01-1001847263",
            "model":        "Teltonika FMB920",
            "revision":     "Hardware Rev 1.1"
        },
        "firmware": {
            "name":    "FMB920.FW",
            "version": "03.27.07.Rev.00",
            "url":     "https://wiki.teltonika-gps.com/view/FMB920_firmware"
        },
        "mobile": {
            "imei":  "864376049477523",
            "iccid": "8966011910100447890"
        },
        "measurements": {
            "c8y_Speed":             {"Speed":            {"unit": "km/h", "min": 0.0,  "max": 120.0, "start": 60.0, "drift": 5.0}},
            "c8y_FuelLevel":         {"FuelLevelPercent": {"unit": "%",    "min": 5.0,  "max": 100.0, "start": 80.0, "drift": 0.2}},
            "c8y_EngineTemperature": {"Temperature":      {"unit": "C",    "min": 60.0, "max": 130.0, "start": 90.0, "drift": 0.3}}
        }
    },
    {
        "name": "Vehicle-Tracker-02",
        "type": "c8y_FleetVehicle",
        "hardware": {
            "serialNumber": "FMB920-02-1001847291",
            "model":        "Teltonika FMB920",
            "revision":     "Hardware Rev 1.1"
        },
        "firmware": {
            "name":    "FMB920.FW",
            "version": "03.27.07.Rev.00",
            "url":     "https://wiki.teltonika-gps.com/view/FMB920_firmware"
        },
        "mobile": {
            "imei":  "864376049477671",
            "iccid": "8966011910100447912"
        },
        "measurements": {
            "c8y_Speed":             {"Speed":            {"unit": "km/h", "min": 0.0,  "max": 120.0, "start": 0.0,  "drift": 8.0}},
            "c8y_FuelLevel":         {"FuelLevelPercent": {"unit": "%",    "min": 5.0,  "max": 100.0, "start": 45.0, "drift": 0.15}},
            "c8y_EngineTemperature": {"Temperature":      {"unit": "C",    "min": 60.0, "max": 130.0, "start": 75.0, "drift": 0.5}}
        }
    },

    # --------------------------------------------------------
    # TYPE 3: Industrial Machine Monitors
    # Based on: Siemens SIMATIC ET 200SP with IO-Link interface
    # — standard industrial equipment monitor used in factories
    # for pressure, vibration and power measurement.
    # --------------------------------------------------------
    {
        "name": "Machine-Press-01",
        "type": "c8y_IndustrialMachine",
        "hardware": {
            "serialNumber": "ET200SP-P01-S78312401",
            "model":        "Siemens SIMATIC ET 200SP",
            "revision":     "6ES7155-6AU00-0CN0"
        },
        "firmware": {
            "name":    "ET200SP-FW",
            "version": "V4.2.1",
            "url":     "https://support.industry.siemens.com/cs/de/en/view/109763890"
        },
        "mobile": {
            "imei":  "300234060166840",
            "iccid": "8931080219002282198"
        },
        "measurements": {
            "c8y_Pressure":         {"Pressure":  {"unit": "bar",  "min": 0.0, "max": 10.0, "start": 5.5, "drift": 0.2}},
            "c8y_Vibration":        {"Vibration": {"unit": "mm/s", "min": 0.0, "max": 20.0, "start": 3.0, "drift": 0.3}},
            "c8y_PowerConsumption": {"Power":     {"unit": "kW",   "min": 0.0, "max": 50.0, "start": 22.0,"drift": 1.0}}
        }
    },
    {
        "name": "Machine-Pump-02",
        "type": "c8y_IndustrialMachine",
        "hardware": {
            "serialNumber": "ET200SP-P02-S78312422",
            "model":        "Siemens SIMATIC ET 200SP",
            "revision":     "6ES7155-6AU00-0CN0"
        },
        "firmware": {
            "name":    "ET200SP-FW",
            "version": "V4.2.1",
            "url":     "https://support.industry.siemens.com/cs/de/en/view/109763890"
        },
        "mobile": {
            "imei":  "300234060166861",
            "iccid": "8931080219002282219"
        },
        "measurements": {
            "c8y_Pressure":         {"Pressure":  {"unit": "bar",  "min": 0.0, "max": 10.0, "start": 2.0, "drift": 0.1}},
            "c8y_Vibration":        {"Vibration": {"unit": "mm/s", "min": 0.0, "max": 20.0, "start": 1.5, "drift": 0.2}},
            "c8y_PowerConsumption": {"Power":     {"unit": "kW",   "min": 0.0, "max": 50.0, "start": 8.0, "drift": 0.5}}
        }
    },
]


# ============================================================
# GET OR CREATE DEVICE (no duplicates)
# ============================================================

def get_or_create_device(device_def):
    auth = (C8Y_USERNAME, C8Y_PASSWORD)
    name = device_def["name"]

    # Search by name first
    resp = requests.get(
        f"{C8Y_BASE_URL}/inventory/managedObjects",
        auth=auth,
        headers={"Accept": "application/json"},
        params={"text": name, "pageSize": 10}
    )
    if resp.status_code == 200:
        for obj in resp.json().get("managedObjects", []):
            if obj.get("name") == name:
                device_id = obj.get("id")
                print(f"    [EXISTS]  {name} — ID: {device_id}")
                return device_id

    # Not found — create with all hardware/firmware info
    body = {
        "name":         name,
        "type":         device_def["type"],
        "c8y_IsDevice": {},
        "c8y_Hardware": {
            "serialNumber": device_def["hardware"]["serialNumber"],
            "model":        device_def["hardware"]["model"],
            "revision":     device_def["hardware"]["revision"]
        },
        "c8y_Firmware": {
            "name":    device_def["firmware"]["name"],
            "version": device_def["firmware"]["version"],
            "url":     device_def["firmware"]["url"]
        },
        "c8y_Mobile": {
            "imei":  device_def["mobile"]["imei"],
            "iccid": device_def["mobile"]["iccid"]
        }
    }

    resp = requests.post(
        f"{C8Y_BASE_URL}/inventory/managedObjects",
        auth=auth,
        json=body,
        headers={
            "Content-Type": "application/vnd.com.nsn.cumulocity.managedObject+json",
            "Accept":       "application/vnd.com.nsn.cumulocity.managedObject+json"
        }
    )
    if resp.status_code == 201:
        device_id = resp.json().get("id")
        print(f"    [CREATED] {name} — ID: {device_id}")
        print(f"              Model: {device_def['hardware']['model']}")
        print(f"              S/N:   {device_def['hardware']['serialNumber']}")
        print(f"              FW:    {device_def['firmware']['version']}")
        print(f"              IMEI:  {device_def['mobile']['imei']}")
        return device_id
    else:
        print(f"    [FAILED]  {name} — {resp.status_code}: {resp.text[:120]}")
        return None


# ============================================================
# SEND MEASUREMENTS
# ============================================================

def next_value(current, config):
    drift   = random.uniform(-config["drift"], config["drift"])
    noise   = random.gauss(0, config["drift"] * 0.2)
    new_val = current + drift + noise
    return round(max(config["min"], min(config["max"], new_val)), 2)


def send_measurements(device_id, device_def, current_values):
    auth = (C8Y_USERNAME, C8Y_PASSWORD)
    now  = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    body = {
        "source": {"id": device_id},
        "time":   now,
        "type":   f"{device_def['type']}_Telemetry"
    }
    updated = {}
    for fragment, series_dict in device_def["measurements"].items():
        body[fragment] = {}
        updated[fragment] = {}
        for series, config in series_dict.items():
            new_val = next_value(current_values[fragment][series], config)
            updated[fragment][series] = new_val
            body[fragment][series]    = {"value": new_val, "unit": config["unit"]}

    resp = requests.post(
        f"{C8Y_BASE_URL}/measurement/measurements",
        auth=auth,
        json=body,
        headers={
            "Content-Type": "application/vnd.com.nsn.cumulocity.measurement+json",
            "Accept":       "application/vnd.com.nsn.cumulocity.measurement+json"
        }
    )
    return resp.status_code == 201, updated


# ============================================================
# ALARMS
# ============================================================

def check_alarms(device_id, series_name, value, active_alarms):
    auth      = (C8Y_USERNAME, C8Y_PASSWORD)
    threshold = ALARM_THRESHOLDS.get(series_name)
    if not threshold:
        return active_alarms

    alarm_type = f"c8y_{series_name}Alarm"
    alarm_key  = f"{device_id}_{alarm_type}"
    triggered  = (
        ("high" in threshold and value > threshold["high"]) or
        ("low"  in threshold and value < threshold["low"])
    )

    if triggered and alarm_key not in active_alarms:
        now  = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
        resp = requests.post(
            f"{C8Y_BASE_URL}/alarm/alarms",
            auth=auth,
            json={
                "source":   {"id": device_id},
                "type":     alarm_type,
                "text":     threshold["text"],
                "severity": threshold["severity"],
                "status":   "ACTIVE",
                "time":     now
            },
            headers={
                "Content-Type": "application/vnd.com.nsn.cumulocity.alarm+json",
                "Accept":       "application/vnd.com.nsn.cumulocity.alarm+json"
            }
        )
        if resp.status_code == 201:
            active_alarms[alarm_key] = resp.json().get("id")
            print(f"    *** ALARM [{threshold['severity']}] {threshold['text']} ({series_name}: {value})")

    elif not triggered and alarm_key in active_alarms:
        alarm_id = active_alarms.pop(alarm_key)
        requests.put(
            f"{C8Y_BASE_URL}/alarm/alarms/{alarm_id}",
            auth=auth,
            json={"status": "CLEARED"},
            headers={
                "Content-Type": "application/vnd.com.nsn.cumulocity.alarm+json",
                "Accept":       "application/vnd.com.nsn.cumulocity.alarm+json"
            }
        )
        print(f"    --- ALARM CLEARED: {series_name} back to normal ({value})")

    return active_alarms


# ============================================================
# MAIN
# ============================================================

def main():
    print("=" * 60)
    print("  Multi-Device IoT Simulator — Cumulocity")
    print("=" * 60)

    # Setup devices
    print(f"\n[1] Setting up {len(DEVICES)} devices...")
    device_ids = {}
    for device_def in DEVICES:
        device_id = get_or_create_device(device_def)
        if device_id:
            device_ids[device_def["name"]] = device_id

    if not device_ids:
        print("\nNo devices available. Check credentials.")
        return

    # Initialise starting values
    current_values = {}
    for device_def in DEVICES:
        name = device_def["name"]
        current_values[name] = {}
        for fragment, series_dict in device_def["measurements"].items():
            current_values[name][fragment] = {}
            for series, config in series_dict.items():
                current_values[name][fragment][series] = config["start"]

    # Stream loop
    active_alarms = {}
    round_num     = 0

    print(f"\n[2] Streaming every {SEND_INTERVAL}s — Ctrl+C to stop\n")

    while True:
        round_num += 1
        print(f"Round {round_num} — {datetime.now().strftime('%H:%M:%S')}")
        print(f"  {'Device':<24} {'Series':<22} {'Value':>10}  Unit")
        print(f"  {'-'*62}")

        for device_def in DEVICES:
            name      = device_def["name"]
            device_id = device_ids.get(name)
            if not device_id:
                continue

            ok, updated = send_measurements(device_id, device_def, current_values[name])
            current_values[name] = updated

            first = True
            for fragment, series_dict in updated.items():
                for series, value in series_dict.items():
                    unit   = device_def["measurements"][fragment][series]["unit"]
                    label  = name if first else ""
                    status = "OK" if ok else "ERR"
                    print(f"  [{status}] {label:<22} {series:<22} {value:>10}  {unit}")
                    first  = False
                    active_alarms = check_alarms(device_id, series, value, active_alarms)

        print()
        time.sleep(SEND_INTERVAL)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nSimulator stopped.")
