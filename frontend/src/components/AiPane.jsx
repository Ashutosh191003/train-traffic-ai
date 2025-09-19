// frontend/src/components/AiPane.jsx
import React, { useState } from "react";
import api from "../api";

export default function AiPane({ snapshot, onStateUpdate }) {
  const [loading, setLoading] = useState(false);
  const [suggestions, setSuggestions] = useState(null);
  const [preview, setPreview] = useState(null);
  const [previewFor, setPreviewFor] = useState(null);
  const [error, setError] = useState(null);

  async function getSuggestions() {
    if (!snapshot) {
      alert("No snapshot loaded");
      return;
    }
    setLoading(true);
    setError(null);
    setSuggestions(null);
    setPreview(null);
    setPreviewFor(null);
    try {
      const res = await api.suggest({
        state: snapshot,
        instruction: "Conservatively reduce delays and avoid block conflicts.",
      });
      setSuggestions(res.suggestions || []);
    } catch (e) {
      console.error(e);
      setError(e.message || String(e));
      alert("Suggest failed: " + (e.message || e));
    } finally {
      setLoading(false);
    }
  }

  async function doPreview(action, sugId) {
    setPreview(null);
    setPreviewFor(null);
    setError(null);
    try {
      const res = await api.preview(action);
      setPreview(res.preview);
      setPreviewFor(sugId || action.type);
    } catch (e) {
      console.error(e);
      setError(e.message || String(e));
      alert("Preview failed: " + (e.message || e));
    }
  }

  async function doApply(action, sugId) {
    if (!preview || previewFor !== (sugId || action.type)) {
      alert("Preview required for this action before apply.");
      return;
    }
    const approver = prompt("Enter approver name (will be logged):");
    if (!approver) return;
    const payload = { ...action, approved: true, approved_by: approver };
    setLoading(true);
    try {
      const res = await api.apply(payload);
      if (res.ok) {
        alert("Action applied");
        if (res.state && onStateUpdate) onStateUpdate(res.state);
        // clear suggestions/preview so user refreshes flow
        setSuggestions(null);
        setPreview(null);
        setPreviewFor(null);
      } else {
        alert("Apply failed");
      }
    } catch (e) {
      console.error(e);
      alert("Apply failed: " + (e.message || e));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div>
      <h2 className="font-bold">AI Pane</h2>

      <div className="mt-3">
        <button
          className="px-3 py-1 bg-indigo-600 text-white rounded"
          onClick={getSuggestions}
          disabled={loading}
        >
          {loading ? "Thinking..." : "Give me suggestions"}
        </button>
      </div>

      <div className="mt-4">
        <h4 className="font-semibold">Suggestions</h4>
        {error && <div className="text-red-600 text-sm my-2">{error}</div>}
        {!suggestions && (
          <div className="text-sm text-gray-500 mt-2">No suggestions yet.</div>
        )}
        {suggestions &&
          suggestions.map((s) => (
            <div key={s.id} className="border p-2 my-2 rounded bg-gray-50">
              <div className="text-sm">
                <strong>Reason:</strong> {s.reason || s._reason || "—"}
              </div>
              <div className="text-xs mt-1">
                <code className="break-all">{JSON.stringify(s.action)}</code>
              </div>

              <div className="mt-2">
                <button
                  className="px-2 py-1 bg-gray-200 rounded mr-2 text-sm"
                  onClick={() => doPreview(s.action, s.id)}
                >
                  Preview
                </button>
                <button
                  className="px-2 py-1 bg-green-600 text-white rounded text-sm"
                  onClick={() => doApply(s.action, s.id)}
                  disabled={!s._valid || !preview || previewFor !== s.id}
                >
                  Apply
                </button>
              </div>

              <div className="text-xs text-gray-500 mt-1">
                Valid: {String(!!s._valid)} • {s._reason || ""}
                {!s._valid && s._reason && (
                  <span className="ml-2 text-red-500">({s._reason})</span>
                )}
              </div>
            </div>
          ))}
      </div>

      <div className="mt-4">
        <h4 className="font-semibold">Preview</h4>
        {!preview && <div className="text-sm text-gray-500">No preview</div>}
        {preview && (
          <div className="text-sm">
            <div className="mb-2">Trains after preview:</div>
            <ul className="text-xs space-y-1">
              {preview.trains.map((t) => (
                <li key={t.id}>
                  <strong>{t.id}</strong> — {t.status} — delay {t.delay_minutes}
                </li>
              ))}
            </ul>
            <div className="mt-2 text-xs text-gray-600">
              Preview generated at: {preview.generated_at}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}