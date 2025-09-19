import React from "react";

export default function MapView({snapshot}){
  if(!snapshot) return <div>Loading snapshot...</div>;
  const {network,trains} = snapshot;
  return (
    <div>
      <div className="mb-4">
        <strong>Section:</strong> {network.control_section.name} • Stations: {network.stations.length}
      </div>

      <div className="grid grid-cols-2 gap-4">
        <div className="p-3 border rounded">
          <h3 className="font-bold mb-2">Stations</h3>
          <ul className="text-sm">
            {network.stations.map(s=>(
              <li key={s.id} className="py-1">{s.id} • P:{s.platforms}</li>
            ))}
          </ul>
        </div>

        <div className="p-3 border rounded">
          <h3 className="font-bold mb-2">Blocks</h3>
          <ul className="text-sm">
            {network.blocks.map(b=>(
              <li key={b.id} className="py-1">{b.id} • {b.length_km}km • {b.system}</li>
            ))}
          </ul>
        </div>

        <div className="col-span-2 p-3 border rounded">
          <h3 className="font-bold mb-2">Trains</h3>
          <table className="w-full text-sm">
            <thead className="text-left">
              <tr><th>ID</th><th>Type</th><th>Status</th><th>Delay</th></tr>
            </thead>
            <tbody>
              {trains.map(t=>(
                <tr key={t.id} className="border-t">
                  <td className="py-1">{t.id}</td>
                  <td>{t.type}</td>
                  <td>{t.status}</td>
                  <td>{t.delay_minutes}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}