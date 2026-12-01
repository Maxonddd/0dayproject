import { Activity, CheckCircle2, HeartPulse, Plug, XCircle } from "lucide-react";

import { hrefFor, useCityData } from "../app/cityData";
import { titleCase } from "../app/incidents";
import { useIntegration } from "../app/useIntegration";
import type { HealthRow, PluginInfo, QueueRow } from "../app/useIntegration";
import RecoveryOrderTable from "../components/RecoveryOrderTable";
import { Badge, Card, Empty, PageTitle } from "../components/ui";


const SLOT_LABEL: Record<string, string> = {
    asset_source: "City data (asset source)",
    risk_scorer: "Risk assessment",
    recovery_prioritizer: "Recovery prioritization (role 1)",
    health_checker: "Health checks (role 2)",
};


// Monitoring: which group plug-ins are active, and live health checks (role 2).
export default function Monitoring() {
    const { city } = useCityData();
    const { data, error } = useIntegration<[{ plugins: Record<string, PluginInfo> }, HealthRow[], QueueRow[]]>(["status", "health?mode=simulation", "recovery-queue?mode=simulation"]);
    const plugins = data?.[0].plugins ?? null;
    const health = data?.[1] ?? [];
    const queue = data?.[2] ?? [];

    const name = (id: string) => city?.assets.find(a => a.asset_id === id)?.name || id;
    const checkNames = [...new Set(health.flatMap(h => Object.keys(h.checks)))];

    return (
        <>
            <PageTitle title="Monitoring" subtitle="Live output of the group plug-ins: recovery order, health checks and what is connected" />
            {error && <div className="mb-4 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-warning">{error}</div>}

            <Card title="Active plug-ins" icon={<Plug size={18} />}>
                {!plugins ? <Empty text="Loading..." /> : (
                    <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-4">
                        {Object.entries(plugins).map(([slot, p]) => (
                            <div key={slot} className="rounded-xl border border-slate-200 p-4">
                                <p className="text-xs uppercase tracking-wide text-slate-400">{SLOT_LABEL[slot] || slot}</p>
                                <p className="mt-1 break-all font-semibold text-ink">{p.active}</p>
                                <div className="mt-2 flex flex-wrap gap-1.5">
                                    {p.error
                                        ? <Badge className="bg-red-50 text-critical">load error</Badge>
                                        : p.custom
                                            ? <Badge className="bg-green-50 text-healthy">group plug-in</Badge>
                                            : <Badge className="bg-slate-100 text-slate-600">built-in default</Badge>}
                                </div>
                                {p.error && <p className="mt-2 text-xs text-critical">{p.error}</p>}
                                {slot === "recovery_prioritizer" && <a href={hrefFor({ page: "prioritization" })} className="mt-2 inline-block text-xs font-semibold text-recovery hover:underline">Open Prioritization →</a>}
                                <p className="mt-2 font-mono text-[11px] text-slate-400">{p.env_var}</p>
                            </div>
                        ))}
                    </div>
                )}
            </Card>

            <RecoveryOrderTable className="mt-5" title="Recovery prioritization" queue={queue} prioritizer={plugins?.recovery_prioritizer} />

            <Card className="mt-5" title="Health checks" icon={<HeartPulse size={18} />}
                right={plugins && <span className="text-xs text-slate-400">checker: <span className="font-semibold text-ink">{plugins.health_checker.active}</span></span>}>
                {health.length === 0 ? <Empty text="No health data yet." /> : (
                    <div className="overflow-x-auto">
                        <table className="w-full text-left text-sm">
                            <thead className="border-b border-slate-200 text-xs uppercase tracking-wide text-slate-400">
                                <tr>
                                    <th className="p-2">Asset</th>
                                    <th className="p-2">Available</th>
                                    <th className="p-2">Status</th>
                                    {checkNames.map(c => <th key={c} className="p-2 text-center">{titleCase(c)}</th>)}
                                    <th className="p-2">Notes</th>
                                </tr>
                            </thead>
                            <tbody>
                                {health.map(h => (
                                    <tr key={h.asset_id} className="border-b border-slate-100">
                                        <td className="p-2"><p className="font-semibold text-ink">{name(h.asset_id)}</p><p className="font-mono text-xs text-slate-400">{h.asset_id}</p></td>
                                        <td className="p-2">
                                            {h.available
                                                ? <span className="flex items-center gap-1 font-semibold text-healthy"><Activity size={14} /> Up</span>
                                                : <span className="flex items-center gap-1 font-semibold text-critical"><Activity size={14} /> Down</span>}
                                        </td>
                                        <td className="p-2 text-xs text-slate-500">{titleCase(h.operational_status)} · {titleCase(h.security_status)}</td>
                                        {checkNames.map(c => (
                                            <td key={c} className="p-2 text-center">
                                                {h.checks[c] === undefined ? "—" : h.checks[c]
                                                    ? <CheckCircle2 size={16} className="inline text-healthy" />
                                                    : <XCircle size={16} className="inline text-critical" />}
                                            </td>
                                        ))}
                                        <td className="p-2 text-xs text-slate-500">{h.notes || "—"}</td>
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
