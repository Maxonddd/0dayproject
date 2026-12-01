import { useState } from "react";

import { useCityData } from "../app/cityData";
import { SEVERITY_BADGE, titleCase } from "../app/incidents";
import { Badge, Card, Empty, PageTitle } from "../components/ui";
import { SEVERITY_ORDER } from "../recovery/recoveryModel";
import type { Severity } from "../recovery/recoveryModel";


export default function Alerts() {
    const { alerts } = useCityData();
    const [filter, setFilter] = useState<Severity | "ALL">("ALL");
    const [onlyOpen, setOnlyOpen] = useState(false);

    const shown = alerts.filter(a => (filter === "ALL" || a.severity === filter) && (!onlyOpen || a.open));
    const count = (s: Severity) => alerts.filter(a => a.severity === s).length;

    return (
        <>
            <PageTitle title="Alerts" subtitle="Every detection with risk 30 or higher, newest first" />
            <div className="mb-4 flex flex-wrap items-center gap-2">
                {(["ALL", ...SEVERITY_ORDER] as const).map(s => (
                    <button key={s} onClick={() => setFilter(s)}
                        className={`rounded-full px-3 py-1.5 text-sm font-medium transition ${
                            filter === s ? "bg-navy text-white" : "bg-card text-slate-600 ring-1 ring-slate-200 hover:bg-slate-50"
                        }`}>
                        {s === "ALL" ? `All (${alerts.length})` : `${titleCase(s)} (${count(s)})`}
                    </button>
                ))}
                <label className="ml-auto flex items-center gap-2 text-sm text-slate-600">
                    <input type="checkbox" checked={onlyOpen} onChange={e => setOnlyOpen(e.target.checked)} className="accent-recovery" />
                    Only open incidents
                </label>
            </div>
            <Card>
                {shown.length === 0 ? <Empty text="No alerts." /> : (
                    <div className="overflow-x-auto">
                        <table className="w-full text-left text-sm">
                            <thead className="border-b border-slate-200 text-xs uppercase tracking-wide text-slate-400">
                                <tr>
                                    <th className="p-2">Time</th>
                                    <th className="p-2">Severity</th>
                                    <th className="p-2">Alert</th>
                                    <th className="p-2">System</th>
                                    <th className="p-2">Source IP</th>
                                    <th className="p-2">Risk</th>
                                    <th className="p-2">Incident</th>
                                </tr>
                            </thead>
                            <tbody>
                                {shown.map(a => (
                                    <tr key={a.event_id} className="border-b border-slate-100 hover:bg-slate-50">
                                        <td className="p-2 font-mono text-xs text-slate-500">{new Date(a.timestamp).toLocaleTimeString()}</td>
                                        <td className="p-2"><Badge className={SEVERITY_BADGE[a.severity]}>{a.severity}</Badge></td>
                                        <td className="p-2 font-medium text-navy">{titleCase(a.event_type)}</td>
                                        <td className="p-2">{a.assetName} <span className="font-mono text-xs text-slate-400">{a.asset_id}</span></td>
                                        <td className="p-2 font-mono text-xs">{a.source_ip || "—"}</td>
                                        <td className="p-2 font-semibold">{a.risk_score}</td>
                                        <td className="p-2">
                                            {a.incident_id
                                                ? <a href={`#/incident/${a.incident_id}`} className="font-medium text-recovery hover:underline">{a.incidentCode}</a>
                                                : "—"}
                                            {!a.open && <span className="ml-1 text-xs text-healthy">closed</span>}
                                        </td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </div>
                )}
            </Card>
        </>
    );
}
