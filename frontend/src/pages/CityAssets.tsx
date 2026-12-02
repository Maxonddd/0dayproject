import { useState } from "react";
import { Map as MapIcon, Server } from "lucide-react";

import { useCityData } from "../app/cityData";
import { serviceLabel, STAGE_STYLE } from "../app/incidents";
import AssetDetailPanel from "../components/AssetDetailPanel";
import RecoveryCityMap from "../components/RecoveryCityMap";
import { Badge, Card, PageTitle } from "../components/ui";
import { assetPlace, dependentsOf, isAvailable, stageOf } from "../recovery/recoveryModel";


export default function CityAssets() {
    const { city } = useCityData();
    const [selected, setSelected] = useState<string | null>(null);
    if (!city) return null;
    const index = new Map(city.assets.map(a => [a.asset_id, a]));

    return (
        <>
            <PageTitle title="City Assets" subtitle={`${city.assets.length} monitored systems across ${new Set(city.assets.map(a => a.asset_type)).size} services`} />
            <Card title="City Assets" icon={<MapIcon size={18} />} right={<span className="text-xs text-slate-400">click a system to see everything about it</span>}>
                <RecoveryCityMap assets={city.assets} selected={selected} onSelect={setSelected} />
            </Card>
            <Card className="mt-5" title="All systems" icon={<Server size={18} />}>
                <div className="overflow-x-auto">
                    <table className="w-full text-left text-sm">
                        <thead className="border-b border-slate-200 text-xs uppercase tracking-wide text-slate-400">
                            <tr>
                                <th className="p-2">System</th>
                                <th className="p-2">Service</th>
                                <th className="p-2">Location</th>
                                <th className="p-2">Status</th>
                                <th className="p-2">Available</th>
                                <th className="p-2">Risk</th>
                                <th className="p-2">Criticality</th>
                                <th className="p-2">Depends on</th>
                                <th className="p-2">Dependents</th>
                                <th className="p-2">Backup</th>
                            </tr>
                        </thead>
                        <tbody>
                            {city.assets.map(a => {
                                const st = STAGE_STYLE[stageOf(a)];
                                const up = isAvailable(a.asset_id, index);
                                return (
                                    <tr key={a.asset_id} onClick={() => setSelected(a.asset_id)}
                                        className={`cursor-pointer border-b border-slate-100 hover:bg-slate-50 ${selected === a.asset_id ? "bg-blue-50" : ""}`}>
                                        <td className="p-2"><p className="font-semibold text-ink">{a.name}</p><p className="font-mono text-xs text-slate-400">{a.asset_id}</p></td>
                                        <td className="p-2">{serviceLabel(a.asset_type)}</td>
                                        <td className="p-2 text-xs text-slate-500">{assetPlace(a.asset_id)}</td>
                                        <td className="p-2"><Badge className={st.cls}>{st.label}</Badge></td>
                                        <td className="p-2"><span className={`font-semibold ${up ? "text-healthy" : "text-critical"}`}>{up ? "Yes" : "No"}</span></td>
                                        <td className="p-2 font-semibold">{a.risk_score}</td>
                                        <td className="p-2">{a.criticality}/5</td>
                                        <td className="p-2 font-mono text-xs">{a.dependencies.join(", ") || "—"}</td>
                                        <td className="p-2 text-xs">{dependentsOf(a.asset_id, city.assets).length}</td>
                                        <td className="p-2 text-xs">{a.backup_active ? <span className="font-semibold text-recovery">Active</span> : a.backup_available ? "Available" : "—"}</td>
                                    </tr>
                                );
                            })}
                        </tbody>
                    </table>
                </div>
            </Card>

            {selected && (
                <AssetDetailPanel
                    city={city}
                    assetId={selected}
                    onSelect={setSelected}
                    onClose={() => setSelected(null)}
                />
            )}
        </>
    );
}
