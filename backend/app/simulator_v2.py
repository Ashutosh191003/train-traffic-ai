# simulator_v2.py
# Phase2 simulator: apply action and return mutated state. Provide a non-mutating preview helper.

from typing import Dict, Any
import copy

def apply_action(state: Dict, action: Dict) -> Dict:
    """
    Mutates state in-place (server uses this only after validation and approval).
    """
    for t in state.get("trains", []):
        if t.get("id") == action.get("train_id"):
            typ = action.get("type")
            if typ == "hold_train":
                t["status"] = "HELD"
                t["delay_minutes"] = t.get("delay_minutes", 0) + int(action.get("minutes", 0))
            elif typ == "release_train":
                t["status"] = "RUNNING"
            elif typ == "reroute":
                t["status"] = "REROUTED"
                # Phase2: store via as blocks or stations
                t["reroute_via"] = action.get("via", [])
            return state
    return state

def preview_action(state: Dict, action: Dict) -> Dict:
    """
    Return a new snapshot with action applied, without mutating original.
    """
    cloned = copy.deepcopy(state)
    return apply_action(cloned, action)