# synthetic.py
# Phase1 synthetic network + train generator.
# Uses operational rules from the uploaded doc for realistic constraints. :contentReference[oaicite:1]{index=1}

import random
import datetime
import uuid
from typing import Dict, List

TRAIN_TYPES = ["VANDE_BHARAT","RAJDHANI","MAIL_EXPRESS","PASSENGER","FREIGHT"]
PRIORITY = {"VANDE_BHARAT":5,"RAJDHANI":4,"MAIL_EXPRESS":3,"PASSENGER":2,"FREIGHT":1}
LINE_SPEED = {"A":160,"B":130,"C":100,"D":90,"E":75}

def mk_station(name: str, group: str="B") -> Dict:
    return {
        "id": name,
        "name": name,
        "group": group,
        "has_loop": True,
        "electrified": True,
        "platforms": random.choice([1,2,3])
    }

def mk_block(from_id: str, to_id: str, length_km: int, system: str="ABS") -> Dict:
    return {
        "id": f"BLK_{from_id}_{to_id}",
        "from": from_id,
        "to": to_id,
        "length_km": length_km,
        "system": system  # "ABS" or "Automatic"
    }

def mk_train(train_id: str, train_type: str, origin: str, destination: str, sched_dep: datetime.datetime) -> Dict:
    return {
        "id": train_id,
        "type": train_type,
        "priority": PRIORITY.get(train_type,1),
        "origin": origin,
        "destination": destination,
        "sched_dep": sched_dep.isoformat(),
        "status": "SCHEDULED",
        "position": {"block": None, "km_into_block": 0.0},
        "speed_kmph": 0.0,
        "delay_minutes": 0
    }

def generate_network(num_stations: int = 6, single_line: bool=False) -> Dict:
    # stations in linear order to simplify map view
    names = [f"STN{n}" for n in range(1, num_stations+1)]
    stations = [mk_station(n) for n in names]
    blocks = []
    for i in range(len(stations)-1):
        length = random.randint(6,18)
        system = "Automatic" if random.random() < 0.35 else "ABS"
        blocks.append(mk_block(stations[i]["id"], stations[i+1]["id"], length, system))
    control_section = {
        "id": "CTRL_1",
        "name": "Sample Section",
        "stations": [s["id"] for s in stations],
        "blocks": [b["id"] for b in blocks],
        "single_line": single_line
    }
    return {"stations": stations, "blocks": blocks, "control_section": control_section}

def generate_trains(network: Dict, num_trains: int = 8, start_time: datetime.datetime = None) -> List[Dict]:
    if start_time is None:
        start_time = datetime.datetime.utcnow().replace(second=0, microsecond=0)
    station_ids = [s["id"] for s in network["stations"]]
    trains = []
    for _ in range(num_trains):
        ttype = random.choices(TRAIN_TYPES, weights=[1,1,2,3,4])[0]
        o, d = random.sample(station_ids, 2)
        sched = start_time + datetime.timedelta(minutes=random.randint(0, 240))
        tid = f"T{random.randint(1000,9999)}"
        trains.append(mk_train(tid, ttype, o, d, sched))
    return trains

def synthetic_snapshot(num_stations: int = 6, num_trains: int = 10, single_line: bool=False) -> Dict:
    network = generate_network(num_stations=num_stations, single_line=single_line)
    trains = generate_trains(network, num_trains=num_trains)
    snapshot = {
        "generated_at": datetime.datetime.utcnow().isoformat(),
        "network": network,
        "trains": trains
    }
    return snapshot

if __name__ == "__main__":
    import json
    snap = synthetic_snapshot()
    print(json.dumps(snap, indent=2))