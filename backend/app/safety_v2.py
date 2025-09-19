# safety_v2.py
"""
Validation layer for AI-generated train traffic management suggestions.
This ensures safety and enforces Indian Railways priority rules before actions
are applied to the live simulation/network state.
"""

from typing import Dict, Any, List
from prompting import get_priority_for_train_type

# Allowed action types
ALLOWED_ACTIONS = {"hold_train", "release_train", "speed_adjust", "reroute"}


def validate_action(action: Dict[str, Any], state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Validate a proposed action against safety rules and Indian Railways priorities.

    Returns:
        {
          "ok": bool,
          "reason": str
        }
    """
    # ---------------- Basic structure checks ----------------
    if not action or "type" not in action or "train_id" not in action:
        return {"ok": False, "reason": "missing_required_fields"}

    atype = str(action.get("type", "")).lower()
    if atype not in ALLOWED_ACTIONS:
        return {"ok": False, "reason": f"unsupported_action_type:{atype}"}

    train_id = action.get("train_id")
    trains = state.get("trains", [])
    target = next((t for t in trains if t.get("id") == train_id), None)
    if not target:
        return {"ok": False, "reason": f"train_not_found:{train_id}"}

    # ---------------- Priority rules ----------------
    target_priority = get_priority_for_train_type(target.get("type"))

    # Rule: cannot delay higher-priority trains
    if atype == "hold_train":
        minutes = int(action.get("minutes", 0))
        if minutes <= 0 or minutes > 120:
            return {"ok": False, "reason": "invalid_hold_duration"}

        # Check for potential conflicts with higher-priority trains
        for other in trains:
            if other.get("id") == train_id:
                continue
            other_priority = get_priority_for_train_type(other.get("type"))

            if other_priority > target_priority:
                # If another higher-priority train shares destination or route, block
                if (
                    other.get("origin") == target.get("origin")
                    or other.get("destination") == target.get("destination")
                ):
                    return {
                        "ok": False,
                        "reason": "would_cause_higher_priority_conflict",
                    }

    # Rule: release_train must target a train that is currently HELD
    if atype == "release_train":
        if target.get("status") != "HELD":
            return {"ok": False, "reason": "cannot_release_non_held_train"}

    # Rule: speed_adjust must be within reasonable bounds
    if atype == "speed_adjust":
        speed = float(action.get("speed_kmph", 0))
        if speed < 10 or speed > 160:
            return {"ok": False, "reason": "invalid_speed_adjust"}

    # Rule: reroute must use known stations
    if atype == "reroute":
        via = action.get("via", [])
        if not isinstance(via, list):
            return {"ok": False, "reason": "reroute_via_not_list"}
        valid_station_ids = {s.get("id") for s in state.get("network", {}).get("stations", [])}
        for stn in via:
            if stn not in valid_station_ids:
                return {"ok": False, "reason": f"reroute_invalid_station:{stn}"}

    # If no problems found
    return {"ok": True, "reason": "ok"}


def validate_suggestions(suggestions: List[Dict[str, Any]], state: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Validate a list of suggestions, attach _valid and _reason fields.
    """
    validated = []
    for s in suggestions:
        action = s.get("action", {})
        result = validate_action(action, state)
        s["_valid"] = result["ok"]
        s["_reason"] = result["reason"]
        validated.append(s)
    return validated