# backend/app/load_real_snapshot.py
"""
Convert station + train CSVs into the simulator snapshot format.

Expect input CSVs in ./data:
 - stations.csv columns: code,id,name,lat,lon,platforms (id or code is required)
 - trains.csv columns: train_id,train_number,train_name,train_type,origin,destination,departure_time (ISO or HH:MM),arrival_time (optional),stops_json(optional)

stops_json (optional) can be a JSON list of objects [{"station":"STN1","arr":"HH:MM","dep":"HH:MM","km":12}, ...]
If stops_json present loader will use that for route and blocks.

This loader is conservative: it produces a small contiguous network for demo use.
"""

import os
import csv
import json
from typing import List, Dict, Any
from datetime import datetime, timedelta

HERE = os.path.dirname(__file__)
DATA_DIR = os.path.join(HERE, "data")
DEFAULT_STATIONS_CSV = os.path.join(DATA_DIR, "stations.csv")
DEFAULT_TRAINS_CSV = os.path.join(DATA_DIR, "trains.csv")

# Map many possible real train type strings into our category keys used by prompting.py
TYPE_MAP = {
    "VANDE_BHARAT": "VANDE_BHARAT",
    "VANDEBHARAT": "VANDE_BHARAT",
    "RAJDHANI": "RAJDHANI",
    "SHATABDI": "SHATABDI",
    "DURONTO": "DURONTO",
    "TEJAS": "TEJAS",
    "HUMSAFAR": "HUMSAFAR",
    "SUVIDHA": "SUVIDHA",
    "AC_EXPRESS": "AC_EXPRESS",
    "MAIL": "MAIL_EXPRESS",
    "MAIL_EXPRESS": "MAIL_EXPRESS",
    "SUPERFAST": "SUPERFAST",
    "EXPRESS": "EXPRESS",
    "PASSENGER": "PASSENGER",
    "FREIGHT": "FREIGHT",
}

def _normalize_type(s: str) -> str:
    if not s:
        return "DEFAULT"
    k = s.strip().upper().replace(" ", "_").replace("-", "_")
    return TYPE_MAP.get(k, TYPE_MAP.get(k.split("_")[0], "DEFAULT"))

def read_stations(path: str = None) -> List[Dict[str, Any]]:
    p = path or DEFAULT_STATIONS_CSV
    if not os.path.exists(p):
        raise FileNotFoundError(f"stations csv not found at {p}")
    out = []
    with open(p, newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            sid = row.get("code") or row.get("id") or row.get("station_code") or row.get("station")
            name = row.get("name") or row.get("station_name") or sid
            electrified = row.get("electrified", "").strip().lower() in ("yes", "true", "1", "y")
            try:
                platforms = int(row.get("platforms") or row.get("platform_count") or 1)
            except Exception:
                platforms = 1
            out.append({
                "id": sid,
                "name": name,
                "group": "B",
                "has_loop": True,
                "electrified": electrified,
                "platforms": platforms
            })
    return out

def read_trains(path: str = None, stations: List[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    p = path or DEFAULT_TRAINS_CSV
    if not os.path.exists(p):
        raise FileNotFoundError(f"trains csv not found at {p}")
    station_ids = {s["id"] for s in (stations or [])}
    out = []
    with open(p, newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            tid = row.get("train_id") or row.get("train_number") or row.get("number") or row.get("id")
            tname = row.get("train_name") or row.get("name") or tid
            raw_type = row.get("train_type") or row.get("type") or row.get("category") or ""
            ttype = _normalize_type(raw_type)
            origin = row.get("origin") or row.get("src") or row.get("from")
            dest = row.get("destination") or row.get("dest") or row.get("to")
            sched_dep = row.get("departure_time") or row.get("sched_dep") or row.get("sched")
            # normalize schedule to ISO-like timestamp by picking today plus HH:MM
            if sched_dep:
                try:
                    hhmm = sched_dep.strip()
                    if len(hhmm) <= 5:
                        today = datetime.utcnow().date()
                        dt = datetime.strptime(hhmm, "%H:%M")
                        sched_iso = datetime.combine(today, dt.time()).isoformat()
                    else:
                        # try ISO parse
                        sched_iso = datetime.fromisoformat(hhmm).isoformat()
                except Exception:
                    sched_iso = datetime.utcnow().isoformat()
            else:
                sched_iso = datetime.utcnow().isoformat()
            # attempt to parse optional stops_json
            stops = None
            if row.get("stops_json"):
                try:
                    stops = json.loads(row.get("stops_json"))
                except Exception:
                    stops = None
            # if origin/dest missing, attempt to take from stops
            if not origin and stops and len(stops) >= 1:
                origin = stops[0].get("station") or origin
            if not dest and stops and len(stops) >= 1:
                dest = stops[-1].get("station") or dest

            # fallback to first station id if unknown
            if origin not in station_ids and station_ids:
                origin = next(iter(station_ids))
            if dest not in station_ids and station_ids:
                dest = next(iter(station_ids))

            # priority numeric left blank; the system will compute via prompting.get_priority_for_train
            out.append({
                "id": str(tid),
                "type": ttype,
                "priority": None,
                "origin": origin,
                "destination": dest,
                "sched_dep": sched_iso,
                "status": "SCHEDULED",
                "position": {"block": None, "km_into_block": 0.0},
                "speed_kmph": 0.0,
                "delay_minutes": 0
            })
    return out

def build_blocks_from_stations(stations: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Create sequential blocks connecting stations in given order.
    This is a simple contiguous network suitable for demoing traffic control.
    """
    blocks = []
    for i in range(len(stations) - 1):
        a = stations[i]["id"]
        b = stations[i + 1]["id"]
        blocks.append({
            "id": f"BLK_{a}_{b}",
            "from": a,
            "to": b,
            "length_km": 10 + (i % 5) * 3,  # varied length for realism
            "system": "ABS" if i % 2 == 0 else "Automatic"
        })
    return blocks

def make_control_section(stations, blocks, single_line=False):
    return {
        "id": "CTRL_REAL",
        "name": "Imported Real Section",
        "stations": [s["id"] for s in stations],
        "blocks": [b["id"] for b in blocks],
        "single_line": single_line
    }

def build_snapshot(stations_csv: str = None, trains_csv: str = None, single_line: bool = False):
    stations = read_stations(stations_csv)
    trains = read_trains(trains_csv, stations)
    blocks = build_blocks_from_stations(stations)
    control = make_control_section(stations, blocks, single_line=single_line)
    snapshot = {
        "generated_at": datetime.utcnow().isoformat(),
        "network": {
            "stations": stations,
            "blocks": blocks,
            "control_section": control
        },
        "trains": trains
    }
    return snapshot

# CLI helper
if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Load station and train CSVs and print snapshot JSON")
    parser.add_argument("--stations", default=DEFAULT_STATIONS_CSV)
    parser.add_argument("--trains", default=DEFAULT_TRAINS_CSV)
    parser.add_argument("--out", default=os.path.join(DATA_DIR, "snapshot.json"))
    args = parser.parse_args()
    snap = build_snapshot(args.stations, args.trains)
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(snap, f, indent=2, ensure_ascii=False)
    print("Wrote snapshot to", args.out)