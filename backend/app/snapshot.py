"""
snapshot.py

Functions:
- load_real_snapshot() -> reads data/stations.csv and data/trains.csv and returns a snapshot dict
- get_snapshot() -> returns last-loaded snapshot (or None)
- _parse_time_to_iso(time_str) -> helper to produce an ISO datetime string for schedule fields
"""

import os
import csv
import json
from datetime import datetime, date, time

# module-level cached snapshot
_snapshot = None

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
STATIONS_CSV = os.path.join(DATA_DIR, "stations.csv")
TRAINS_CSV = os.path.join(DATA_DIR, "trains.csv")


def _safe_int(x, default=0):
    try:
        return int(x)
    except Exception:
        return default


def _safe_bool(x):
    if x is None:
        return False
    s = str(x).strip().lower()
    return s in ("1", "true", "yes", "y")


def _parse_time_to_iso(time_str):
    """
    Convert a HH:MM:SS (or HH:MM) into an ISO datetime string on today's date.
    If parsing fails, return None.
    """
    if not time_str:
        return None
    time_str = time_str.strip()
    fmts = ["%H:%M:%S", "%H:%M"]
    for fmt in fmts:
        try:
            t = datetime.strptime(time_str, fmt).time()
            # Use today's date for schedule representation
            dt = datetime.combine(date.today(), t)
            return dt.isoformat()
        except Exception:
            continue
    return None


def _train_type_priority(train_type):
    """
    Simple default priority mapping (can be replaced by prompting logic).
    Higher number => higher priority.
    """
    if not train_type:
        return 1
    tt = str(train_type).upper()
    # Expand as needed
    mapping = {
        "VANDE_BHARAT": 6,
        "VANDE BHARAT": 6,
        "RAJDHANI": 5,
        "SHATABDI": 5,
        "MAIL_EXPRESS": 4,
        "SUPERFAST": 4,
        "EXPRESS": 3,
        "PASSENGER": 2,
        "DEMU": 2,
        "MEMU": 2,
        "FREIGHT": 1,
        "SLOW": 1,
    }
    for k, v in mapping.items():
        if k in tt:
            return v
    # fallback numeric mapping for some common labels
    try:
        return int(tt)
    except Exception:
        return 1


def load_real_snapshot(limit_trains=None):
    """
    Read stations.csv and trains.csv and build a snapshot dict.
    Returns snapshot and also stores it in module-level _snapshot.
    """
    global _snapshot

    # 1) Load stations
    stations = []
    if not os.path.exists(STATIONS_CSV):
        raise FileNotFoundError(f"stations file not found: {STATIONS_CSV}")

    with open(STATIONS_CSV, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            code = (row.get("code") or row.get("station") or row.get("id") or "").strip()
            if not code:
                continue
            name = (row.get("name") or "").strip() or code
            try:
                platforms = _safe_int(row.get("platforms", 1), 1)
            except Exception:
                platforms = 1
            electrified = _safe_bool(row.get("electrified", row.get("electrified?", "yes")))
            lat = row.get("lat") or row.get("latitude") or None
            lon = row.get("lon") or row.get("longitude") or None
            stations.append({
                "id": code,
                "name": name,
                "group": "B",           # placeholder
                "has_loop": True,       # placeholder
                "electrified": electrified,
                "platforms": platforms,
                "lat": lat,
                "lon": lon
            })

    # 2) Build blocks and control_section (simple sequential blocks)
    blocks = []
    for i in range(len(stations) - 1):
        a = stations[i]["id"]
        b = stations[i + 1]["id"]
        blk = {
            "id": f"BLK_{a}_{b}",
            "from": a,
            "to": b,
            # approximate length placeholder
            "length_km": 10 + (i % 10),
            "system": "ABS" if (i % 2 == 0) else "Automatic"
        }
        blocks.append(blk)

    control_section = {
        "id": "CTRL_1",
        "name": "Real Snapshot Section",
        "stations": [s["id"] for s in stations],
        "blocks": [b["id"] for b in blocks],
        "single_line": False
    }

    network = {
        "stations": stations,
        "blocks": blocks,
        "control_section": control_section
    }

    # 3) Load trains
    trains = []
    if not os.path.exists(TRAINS_CSV):
        raise FileNotFoundError(f"trains file not found: {TRAINS_CSV}")

    with open(TRAINS_CSV, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for i, row in enumerate(reader):
            if limit_trains and i >= limit_trains:
                break
            train_id = (row.get("train_id") or row.get("train_number") or "").strip()
            if not train_id:
                # create an ID if none present
                train_id = f"T{i+1:04d}"
            train_number = row.get("train_number") or ""
            train_name = row.get("train_name") or row.get("train") or ""
            train_type = (row.get("train_type") or row.get("type") or "").strip().upper()
            origin = (row.get("origin") or row.get("from") or "").strip()
            destination = (row.get("destination") or row.get("to") or "").strip()
            departure_time = row.get("departure_time") or row.get("departure") or ""
            arrival_time = row.get("arrival_time") or row.get("arrival") or ""
            sched_dep_iso = _parse_time_to_iso(departure_time) or None
            sched_arr_iso = _parse_time_to_iso(arrival_time) or None

            # attempt to parse stops_json if present
            stops = None
            sj = row.get("stops_json") or row.get("stops") or ""
            if sj:
                try:
                    stops = json.loads(sj)
                except Exception:
                    stops = None

            trains.append({
                "id": str(train_id),
                "train_number": str(train_number),
                "type": train_type if train_type else "FREIGHT",
                "name": train_name,
                "priority": _train_type_priority(train_type),
                "origin": origin,
                "destination": destination,
                "sched_dep": sched_dep_iso,
                "sched_arr": sched_arr_iso,
                "status": "SCHEDULED",
                "position": {"block": None, "km_into_block": 0.0},
                "speed_kmph": 0.0,
                "delay_minutes": 0,
                "stops": stops
            })

    snapshot = {
        "generated_at": datetime.utcnow().isoformat(),
        "network": network,
        "trains": trains
    }

    _snapshot = snapshot
    return snapshot


def get_snapshot():
    """
    Return the cached snapshot (or None).
    """
    return _snapshot