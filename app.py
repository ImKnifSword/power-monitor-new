import os
import re
import sys
import time
import threading
from datetime import datetime, timezone
from flask import Flask, jsonify, render_template

# ---------------------------------------------------------------------------
# Configuration & Defaults
# ---------------------------------------------------------------------------
PM_HOST = os.environ.get("PM_HOST", "0.0.0.0")
try:
    PM_PORT = int(os.environ.get("PM_PORT", "5000"))
except ValueError:
    PM_PORT = 5000

try:
    PM_UPDATE_MS = int(os.environ.get("PM_UPDATE_MS", "1000"))
except ValueError:
    PM_UPDATE_MS = 1000

try:
    PM_HISTORY = int(os.environ.get("PM_HISTORY", "60"))
except ValueError:
    PM_HISTORY = 60

PM_DISABLE_RA0 = os.environ.get("PM_DISABLE_RA0", "").lower() in ("1", "true", "yes")

RAPL_BASE = "/sys/class/powercap/intel-rapl"

# ---------------------------------------------------------------------------
# Startup Validations
# ---------------------------------------------------------------------------
if not os.path.exists(RAPL_BASE):
    print("=======================================================================", file=sys.stderr)
    print("ERROR: Intel RAPL interface not found at /sys/class/powercap/intel-rapl.", file=sys.stderr)
    print("This system does not support Intel RAPL or is running an incompatible OS/kernel.", file=sys.stderr)
    print("Execution terminated.", file=sys.stderr)
    print("=======================================================================", file=sys.stderr)
    sys.exit(1)

# ---------------------------------------------------------------------------
# Flask App Initialization
# ---------------------------------------------------------------------------
app = Flask(__name__)
start_time = time.time()

# Global state
history = []
history_lock = threading.Lock()
sensor_status = {
    "available": True,
    "disabled_by_config": PM_DISABLE_RA0,
    "error_message": None,
    "detected_domains": []
}

# ---------------------------------------------------------------------------
# RAPL Discovery & Reader
# ---------------------------------------------------------------------------
def discover_rapl_domains():
    """
    Dynamically scans /sys/class/powercap/intel-rapl to discover all package and subdomain sensors.
    """
    domains = {}
    try:
        entries = sorted(os.listdir(RAPL_BASE))
    except Exception as e:
        sensor_status["available"] = False
        sensor_status["error_message"] = f"Failed to list RAPL directory: {str(e)}"
        return domains

    for entry in entries:
        # Match package domains: intel-rapl:X
        if re.match(r"^intel-rapl:\d+$", entry):
            if entry == "intel-rapl:0" and PM_DISABLE_RA0:
                continue

            entry_dir = os.path.join(RAPL_BASE, entry)
            if not os.path.isdir(entry_dir):
                continue

            # Read name of domain
            name_file = os.path.join(entry_dir, "name")
            domain_name = entry
            if os.path.exists(name_file):
                try:
                    with open(name_file, "r") as f:
                        domain_name = f.read().strip()
                except Exception:
                    pass

            energy_file = os.path.join(entry_dir, "energy_uj")
            if os.path.exists(energy_file):
                # Verify readability
                try:
                    with open(energy_file, "r") as f:
                        f.read(1)
                    
                    # Read max range if available
                    max_range_file = os.path.join(entry_dir, "max_energy_range_uj")
                    max_range = None
                    if os.path.exists(max_range_file):
                        try:
                            with open(max_range_file, "r") as f:
                                max_range = int(f.read().strip())
                        except Exception:
                            pass

                    domains[entry] = {
                        "name": domain_name,
                        "path": energy_file,
                        "max_range": max_range,
                        "type": "package"
                    }
                except Exception as e:
                    print(f"Warning: Domain {entry} energy file is unreadable: {e}", file=sys.stderr)

            # Discover subdomains: intel-rapl:X:Y (e.g. core, dram, uncore)
            try:
                sub_entries = sorted(os.listdir(entry_dir))
            except Exception:
                sub_entries = []

            for sub_entry in sub_entries:
                if re.match(r"^intel-rapl:\d+:\d+$", sub_entry):
                    sub_dir = os.path.join(entry_dir, sub_entry)
                    if not os.path.isdir(sub_dir):
                        continue

                    sub_name_file = os.path.join(sub_dir, "name")
                    sub_name = sub_entry
                    if os.path.exists(sub_name_file):
                        try:
                            with open(sub_name_file, "r") as f:
                                sub_name = f.read().strip()
                        except Exception:
                            pass

                    sub_energy_file = os.path.join(sub_dir, "energy_uj")
                    if os.path.exists(sub_energy_file):
                        try:
                            with open(sub_energy_file, "r") as f:
                                f.read(1)

                            sub_max_range_file = os.path.join(sub_dir, "max_energy_range_uj")
                            sub_max_range = None
                            if os.path.exists(sub_max_range_file):
                                try:
                                    with open(sub_max_range_file, "r") as f:
                                        sub_max_range = int(f.read().strip())
                                except Exception:
                                    pass

                            domains[sub_entry] = {
                                "name": f"{domain_name} ({sub_name})",
                                "path": sub_energy_file,
                                "max_range": sub_max_range,
                                "type": "subdomain"
                            }
                        except Exception:
                            pass

    return domains


# Discover domains at startup
discovered_domains = discover_rapl_domains()
sensor_status["detected_domains"] = [d["name"] for d in discovered_domains.values()]

if not discovered_domains:
    print("=======================================================================", file=sys.stderr)
    print("ERROR: No readable Intel RAPL energy sensors found.", file=sys.stderr)
    print("Verify that you have read permission for files under /sys/class/powercap/intel-rapl.", file=sys.stderr)
    if PM_DISABLE_RA0:
        print("Note: PM_DISABLE_RA0 is enabled and might have disabled the primary domain.", file=sys.stderr)
    print("Execution terminated.", file=sys.stderr)
    print("=======================================================================", file=sys.stderr)
    sys.exit(1)


# ---------------------------------------------------------------------------
# Background Polling Thread
# ---------------------------------------------------------------------------
def sampler_loop():
    """
    Background worker that samples energy counters and computes power consumption.
    """
    global history, sensor_status
    prev_readings = {}  # domain_id -> (energy_uj, timestamp)
    
    interval_s = PM_UPDATE_MS / 1000.0

    # Initial priming read
    for domain_id, info in discovered_domains.items():
        try:
            with open(info["path"], "r") as f:
                val = int(f.read().strip())
                prev_readings[domain_id] = (val, time.time())
        except Exception:
            pass

    time.sleep(interval_s)

    while True:
        loop_start = time.time()
        power_readings = {}
        has_error = False
        last_error_msg = None

        for domain_id, info in discovered_domains.items():
            try:
                with open(info["path"], "r") as f:
                    energy_uj = int(f.read().strip())
            except Exception as e:
                has_error = True
                last_error_msg = str(e)
                continue

            now = time.time()
            if domain_id in prev_readings:
                prev_val, prev_time = prev_readings[domain_id]
                dt = now - prev_time
                if dt > 0:
                    delta = energy_uj - prev_val
                    if delta < 0:  # Overflow check
                        if info["max_range"]:
                            delta += info["max_range"]
                        else:
                            delta = None  # Skip if we cannot correct overflow

                    if delta is not None and delta >= 0:
                        # Convert microjoules to Joules, and divide by dt to get Watts
                        watts = (delta / 1_000_000.0) / dt
                        power_readings[info["name"]] = round(watts, 2)

            prev_readings[domain_id] = (energy_uj, now)

        # Update sensor health status
        if has_error:
            sensor_status["available"] = False
            sensor_status["error_message"] = last_error_msg
        else:
            sensor_status["available"] = True
            sensor_status["error_message"] = None

        # Compute total package consumption (sum of domains of type "package")
        total_package_w = 0.0
        package_count = 0
        for domain_id, info in discovered_domains.items():
            if info["type"] == "package" and info["name"] in power_readings:
                total_package_w += power_readings[info["name"]]
                package_count += 1

        if power_readings:
            with history_lock:
                entry = {
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "domains": power_readings,
                    "total_package_w": round(total_package_w, 2)
                }
                history.append(entry)
                if len(history) > PM_HISTORY:
                    history.pop(0)

        # Precise sleep matching interval_s
        elapsed = time.time() - loop_start
        sleep_time = max(0.01, interval_s - elapsed)
        time.sleep(sleep_time)


# Start the background thread
sampler_thread = threading.Thread(target=sampler_loop, daemon=True)
sampler_thread.start()

# ---------------------------------------------------------------------------
# HTTP Endpoints
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    return render_template("index.html")


@app.route("/metrics.json")
def metrics():
    with history_lock:
        history_snapshot = list(history)

    uptime = time.time() - start_time
    latest_readings = history_snapshot[-1]["domains"] if history_snapshot else {}
    current_power = history_snapshot[-1]["total_package_w"] if history_snapshot else 0.0

    return jsonify({
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "uptime_seconds": round(uptime, 1),
        "config": {
            "host": PM_HOST,
            "port": PM_PORT,
            "update_interval_ms": PM_UPDATE_MS,
            "history_limit": PM_HISTORY,
            "disable_ra0": PM_DISABLE_RA0
        },
        "sensor_status": sensor_status,
        "current_power_w": current_power,
        "latest_readings": latest_readings,
        "history": history_snapshot
    })

# ---------------------------------------------------------------------------
# Run Application
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    print(f"Starting power-monitor-new on {PM_HOST}:{PM_PORT}...")
    print(f"Update interval: {PM_UPDATE_MS}ms, History limit: {PM_HISTORY} samples.")
    app.run(host=PM_HOST, port=PM_PORT, debug=False)
