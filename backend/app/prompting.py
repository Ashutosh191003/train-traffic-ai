"""
prompting.py

Loads OpenRouter API key from backend/app/.env (via python-dotenv) or environment,
and provides helper functions to build prompts and call the model.

Requirements:
    pip install python-dotenv requests

Usage:
    from prompting import build_prompt, call_model, get_priority_for_train_type, get_priority_for_train

This file implements:
- dotenv-based API key loading (no need to set env vars each session)
- a small OpenRouter client wrapper (call_model)
- prompt-builder with simple compaction (so huge snapshots don't exceed model context)
- convenience priority lookup helpers for safety/logic modules
"""

from pathlib import Path
from dotenv import load_dotenv
import os
import json
import logging
import requests
from typing import Dict, Any, List, Optional

# -------------------------
# load .env from this folder
# -------------------------
BASE_DIR = Path(__file__).resolve().parent
ENV_PATH = BASE_DIR / ".env"
if ENV_PATH.exists():
    load_dotenv(dotenv_path=ENV_PATH)

OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY", "").strip()
OPENROUTER_MODEL = os.environ.get("OPENROUTER_MODEL", "openai/gpt-oss-20b:free")
OPENROUTER_URL = os.environ.get(
    "OPENROUTER_URL",
    "https://openrouter.ai/api/v1/chat/completions"
)

if not OPENROUTER_API_KEY:
    raise RuntimeError(
        "Missing OPENROUTER_API_KEY. Create backend/app/.env with OPENROUTER_API_KEY=sk-..."
    )

# logger
logger = logging.getLogger("prompting")
if not logger.handlers:
    h = logging.StreamHandler()
    h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(h)
logger.setLevel(logging.INFO)


# -------------------------
# Model calling helper
# -------------------------
def call_model(
    system: Optional[str],
    user: str,
    model: str = OPENROUTER_MODEL,
    max_tokens: int = 1024,
    temperature: float = 0.0,
    timeout: int = 60,
) -> Dict[str, Any]:
    """
    Call OpenRouter chat completions endpoint with simple chat messages format.
    Returns the parsed JSON response from the API.

    Raises requests.HTTPError on HTTP-level failures.
    """
    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
    }

    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": user})

    payload = {
        "model": model,
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": temperature,
        # provider-specific extras can be added here
    }

    logger.debug("Calling model: %s messages_len=%d", model, len(messages))
    resp = requests.post(OPENROUTER_URL, headers=headers, json=payload, timeout=timeout)

    try:
        resp.raise_for_status()
    except requests.HTTPError as e:
        # bubble up with context
        logger.error("Model call failed: %s - %s", resp.status_code, resp.text)
        raise

    # return parsed JSON
    return resp.json()


# -------------------------
# Prompt builder & compaction
# -------------------------
def compact_state_for_prompt(state: Dict[str, Any], max_chars: int = 120000) -> Dict[str, Any]:
    """
    Attempt to reduce state size to fit into model context.
    Strategy (simple, deterministic):
      - keep full network metadata (stations/blocks/control_section)
      - if trains list is large, select a subset:
          * highest-priority trains first
          * then nearest scheduled departures (by sched_dep if present)
      - return compacted state and metadata describing compaction
    """
    try:
        network = state.get("network", {})
        trains = list(state.get("trains", []) or [])
    except Exception:
        # fallback: return original
        return state

    # quick heuristic sort: priority desc, then scheduled time (if present) asc
    def train_sort_key(t):
        pr = t.get("priority", 0) or 0
        sched = t.get("sched_dep") or ""
        return (-int(pr), sched)

    trains_sorted = sorted(trains, key=train_sort_key)

    # keep increasing count until approx size < max_chars
    compacted = None
    for n in (10, 25, 50, 100, 200, 500, 1000):
        candidate = {
            "generated_at": state.get("generated_at"),
            "network": network,
            "trains": trains_sorted[:n],
        }
        s = json.dumps(candidate, default=str)
        if len(s) <= max_chars:
            compacted = candidate
            break

    if compacted is None:
        # fallback: aggressive compaction - only top 100 trains
        compacted = {
            "generated_at": state.get("generated_at"),
            "network": network,
            "trains": trains_sorted[:100],
        }

    return compacted


def build_prompt(
    instruction: str,
    state: Optional[Dict[str, Any]] = None,
    compact: bool = True,
    extra: Optional[Dict[str, Any]] = None,
) -> Dict[str, str]:
    """
    Build a system + user prompt for the model.

    Returns dict with 'system' and 'user' keys.
    - system: high-level rules / style (English)
    - user: concrete instruction + serialized (possibly compacted) state

    Ensures the model is asked to reply in clear human-readable English.
    """

    system_parts = [
        "You are an expert train traffic manager assistant for Indian Railways.",
        "Always follow official priority order for trains (higher-priority trains must not be delayed in favor of lower-priority ones).",
        "When offering suggestions, prefer the minimal intervention that resolves conflicts.",
        "Explain recommendations in plain, polite English suitable for a human traffic controller.",
        "If you output actions also provide a short rationale for each action.",
        "Do NOT produce raw JSON as the only output; provide clear human-readable text. If including machine-readable suggestions, mark them separately.",
    ]
    if extra and extra.get("priority_table_text"):
        system_parts.append(extra["priority_table_text"])

    system = "\n".join(system_parts)

    user_parts = [f"Instruction: {instruction.strip()}"]

    if state:
        if compact:
            state_to_send = compact_state_for_prompt(state)
            user_parts.append("STATE (compacted):")
        else:
            state_to_send = state
            user_parts.append("STATE:")

        # serialize state in readable JSON block
        try:
            state_json = json.dumps(state_to_send, indent=2, default=str)
        except Exception:
            state_json = str(state_to_send)
        user_parts.append(state_json)
    else:
        user_parts.append("No snapshot/state was provided.")

    # Ask for two-part answer: human explanation, then a short JSON summary if needed
    user_parts.append(
        "\nPlease provide:\n1) A concise, plain-English recommendation describing what to do and why.\n"
        "2) Then (optionally) a short machine-readable JSON block labeled 'SUGGESTIONS' listing suggested actions "
        "(action type, train_id, minutes, via) — but only if the human explanation is clear.\n"
        "Keep the human explanation first and prominent."
    )

    user = "\n\n".join(user_parts)
    return {"system": system, "user": user}


# -------------------------
# Priority helpers
# -------------------------
# Base priority mapping (higher number => higher priority)
# This table can be extended; keep it comprehensive for Indian Railways types.
_DEFAULT_PRIORITY_TABLE = {
    "VANDE_BHARAT": 10,
    "RAJDHANI": 9,
    "SHATABDI": 9,
    "DURONTO": 8,
    "MAIL_EXPRESS": 7,
    "PASSENGER": 5,
    "FREIGHT": 1,
    "MEMU": 4,
    "DEMU": 4,
    "SUPERFAST": 8,
    "PASSENGER_SPECIAL": 4,
    # add more as needed
}


def get_priority_for_train_type(train_type: str) -> int:
    """
    Return numeric priority for a train type string. Unknown types get low default.
    """
    if not train_type:
        return 0
    t = str(train_type).upper().replace(" ", "_")
    return _DEFAULT_PRIORITY_TABLE.get(t, 2)


def get_priority_for_train(train: Dict[str, Any]) -> int:
    """
    Return priority for a train record. Uses 'priority' field if present, else uses train_type mapping.
    """
    if not isinstance(train, dict):
        return 0
    if "priority" in train and train["priority"] is not None:
        try:
            return int(train["priority"])
        except Exception:
            pass
    return get_priority_for_train_type(train.get("type") or train.get("train_type") or "")


# -------------------------
# Convenience: high-level suggest wrapper
# -------------------------
def suggest_with_model(
    instruction: str,
    state: Optional[Dict[str, Any]] = None,
    compact: bool = True,
    model: Optional[str] = None,
    max_tokens: int = 1024,
) -> Dict[str, Any]:
    """
    Build prompt and call model. Returns dict with:
      - 'resp' raw API response
      - 'system' and 'user' prompt strings
      - 'model_text' extracted text/content from the model if possible
    """
    model_to_use = model or OPENROUTER_MODEL
    p = build_prompt(instruction, state=state, compact=compact)
    try:
        api_resp = call_model(system=p["system"], user=p["user"], model=model_to_use, max_tokens=max_tokens)
    except Exception as e:
        logger.exception("Model call failed")
        raise

    # attempt to extract assistant message content (OpenRouter -> choices[0].message.content)
    model_text = None
    try:
        choices = api_resp.get("choices") or []
        if choices:
            # different providers may have slightly different shapes
            message = choices[0].get("message") or {}
            model_text = message.get("content") or choices[0].get("text") or None
    except Exception:
        model_text = None

    return {"resp": api_resp, "system": p["system"], "user": p["user"], "model_text": model_text}


# -------------------------
# If run directly, show env status
# -------------------------
if __name__ == "__main__":
    print("prompting.py self-check")
    print("OPENROUTER_URL:", OPENROUTER_URL)
    print("OPENROUTER_MODEL:", OPENROUTER_MODEL)
    print("API key present:", bool(OPENROUTER_API_KEY))