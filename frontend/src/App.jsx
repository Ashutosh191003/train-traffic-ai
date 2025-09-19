import React, { useEffect, useState } from "react";
import api from "./api";
import AiPane from "./components/AiPane";
import MapView from "./components/MapView";
import AuditPanel from "./components/AuditPanel";

export default function App() {
  const [snap, setSnap] = useState(null);
  const [loading, setLoading] = useState(false);

  async function loadSnapshot() {
    setLoading(true);
    try {
      const s = await api.snapshot();
      setSnap(s);
    } catch (err) {
      console.error("loadSnapshot failed", err);
      alert("Failed to load snapshot: " + (err.message || err));
      setSnap(null);
    } finally {
      setLoading(false);
    }
  }

  async function newScenario() {
    setLoading(true);
    try {
      // generate a fresh synthetic scenario. adjust numbers if needed.
      await api.generate({ n_stations: 6, n_trains: 10 });
      await loadSnapshot();
    } catch (err) {
      console.error("newScenario failed", err);
      alert("Failed to create new scenario: " + (err.message || err));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadSnapshot();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <div className="h-screen flex bg-gray-100 text-gray-900">
      <div className="w-3/4 p-4 overflow-auto">
        <div className="flex items-center justify-between mb-4">
          <h1 className="text-2xl font-bold">Train Traffic AI — Demo</h1>
          <div>
            <button
              className="px-3 py-1 bg-gray-800 text-white rounded mr-2"
              onClick={loadSnapshot}
              disabled={loading}
            >
              {loading ? "Loading..." : "Refresh"}
            </button>
            <button
              className="px-3 py-1 bg-blue-600 text-white rounded"
              onClick={newScenario}
              disabled={loading}
            >
              New Scenario
            </button>
          </div>
        </div>

        <div className="p-2">
          <MapView snapshot={snap} />
        </div>
      </div>

      <div className="w-1/4 border-l p-4 overflow-auto bg-white">
        <AiPane snapshot={snap} onStateUpdate={setSnap} />
        <AuditPanel />
      </div>
    </div>
  );
}