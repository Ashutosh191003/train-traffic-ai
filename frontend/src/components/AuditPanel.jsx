import React, {useEffect, useState} from "react";
import api from "../api";

export default function AuditPanel(){
  const [entries, setEntries] = useState([]);
  const [loading, setLoading] = useState(false);

  async function load(){
    setLoading(true);
    try{
      const r = await api.req ? await api.req("/api/audit") : await fetch("/api/audit").then(x=>x.json());
      // if using api.js, call api.audit() — add below if you prefer
      // const r = await api.audit();
      setEntries(r.entries || []);
    }catch(e){
      console.error("audit load failed", e);
      setEntries([{raw: "failed to load audit"}]);
    }
    setLoading(false);
  }

  useEffect(()=>{ load(); }, []);

  return (
    <div className="mt-4">
      <h4 className="font-semibold">Audit Log</h4>
      <button className="px-2 py-1 bg-gray-200 rounded text-sm mt-2" onClick={load} disabled={loading}>
        {loading ? "Loading…" : "Refresh"}
      </button>
      <div className="mt-2 text-xs max-h-60 overflow-auto bg-white p-2 border rounded">
        {entries.length===0 && <div className="text-gray-500">No entries</div>}
        {entries.map((e,i)=>(
          <div key={i} className="mb-1">
            <div className="text-[11px] text-gray-600">{e.ts || ""} {e.type || ""}</div>
            <pre className="text-[12px] whitespace-pre-wrap">{e.raw ? e.raw : JSON.stringify(e)}</pre>
          </div>
        ))}
      </div>
    </div>
  );
}