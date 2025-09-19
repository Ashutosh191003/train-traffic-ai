import os
import json
import logging
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from snapshot import load_real_snapshot, get_snapshot
from prompting import build_prompt, call_model
from safety_v2 import validate_action

# Configure logging
logging.basicConfig(
    filename="audit.log",
    level=logging.INFO,
    format="%(message)s"
)

app = FastAPI()

# State
_state = {
    "snapshot": None
}


class SuggestionRequest(BaseModel):
    instruction: str


class SuggestionResponse(BaseModel):
    ok: bool
    suggestions: list
    invalid: list
    compacted: bool
    trains_used: int


@app.post("/api/load-real-snapshot")
def api_load_real_snapshot():
    try:
        snapshot = load_real_snapshot()
        _state["snapshot"] = snapshot
        logging.info(json.dumps({
            "type": "load_real_snapshot",
            "stations_csv": "stations.csv",
            "trains_csv": "trains.csv",
            "stations": len(snapshot["network"]["stations"]),
            "trains": len(snapshot["trains"])
        }))
        return {"ok": True, "snapshot": {"stations": len(snapshot["network"]["stations"]), "trains": len(snapshot["trains"])}}
    except Exception as e:
        logging.error(json.dumps({"type": "snapshot_error", "error": str(e)}))
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/snapshot")
def api_snapshot():
    if _state["snapshot"] is None:
        raise HTTPException(status_code=404, detail="no snapshot loaded")
    return _state["snapshot"]


@app.post("/api/suggest", response_model=SuggestionResponse)
def api_suggest(req: SuggestionRequest):
    if _state["snapshot"] is None:
        raise HTTPException(status_code=404, detail="no snapshot loaded")

    try:
        logging.info(json.dumps({"type": "suggest_request", "instruction": req.instruction}))

        prompt, compacted, trains_used = build_prompt(
            _state["snapshot"], req.instruction
        )

        raw_response = call_model(prompt)
        logging.info(json.dumps({"type": "model_raw", "raw": raw_response}))

        try:
            suggestions = json.loads(raw_response).get("suggestions", [])
        except Exception:
            suggestions = []

        valid, invalid = [], []
        for sug in suggestions:
            if validate_action(sug):
                valid.append(sug)
            else:
                invalid.append(sug)

        logging.info(json.dumps({
            "type": "model_parsed",
            "count": len(valid)
        }))

        return SuggestionResponse(
            ok=True,
            suggestions=valid,
            invalid=invalid,
            compacted=compacted,
            trains_used=trains_used
        )
    except Exception as e:
        logging.error(json.dumps({"type": "suggest_error", "error": str(e)}))
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)