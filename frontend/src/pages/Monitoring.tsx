import { useEffect, useState } from "react";
import { Activity, CheckCircle2, HeartPulse, ListOrdered, Plug, XCircle } from "lucide-react";

import { authFetch } from "../auth/auth";
import { useCityData } from "../app/cityData";
import { STAGE_STYLE, titleCase } from "../app/incidents";
import { Badge, Card, Empty, PageTitle } from "../components/ui";
import type { RecoveryStage } from "../recovery/recoveryModel";


interface PluginInfo {
    env_var: string;
    active: string;
    class: string;
    custom: boolean;
    error: string | null;
}

interface QueueRow {
    rank: number;
    asset_id: string;
    priority: number;
    stage: RecoveryStage;
    blocked_by: string[];
    recommendation: string;
    next_step: string;
}

interface HealthRow {
    asset_id: string;
    available: boolean;
    operational_status: string;
    security_status: string;
    checks: Record<string, boolean>;
    notes: string;
}

const SLOT_LABEL: Record<string, string> = {
    asset_source: "City data (asset source)",
    risk_scorer: "Risk assessment",
    recovery_prioritizer: "Recovery prioritization (role 1)",
    health_checker: "Health checks (role 2)",
};


// Monitoring: live output of the group plug-ins served by /integration/*.
export default function Monitoring() {
    const { city } = useCityData();
    const [plugins, setPlugins] = useState<Record<string, PluginInfo> | null>(null);
    const [queue, setQueue] = useState<QueueRow[]>([]);
    const [health, setHealth] = useState<HealthRow[]>([]);
    const [error, setError] = useState("");

    useEffect(() => {
        let active = true;
        let timer: ReturnType<typeof setTimeout>;
        async function load() {
            try {
                const [s, q, h] = await Promise.all([
                    authFetch("/api/integration/status"),
                    authFetch("/api/integration/recovery-queue?mode=simulation"),
                    authFetch("/api/integration/health?mode=simulation"),
                ]);
                if (!s.ok || !q.ok || !h.ok) throw new Error("Integration API unavailable");
                const [sd, qd, hd] = await Promise.all([s.json(), q.json(), h.json()]);
                if (active) {
                    setPlugins(sd.plugins);
                    setQueue(qd);
                    setHealth(hd);
                    setError("");
                }
            } catch (e) {
                if (active) setError((e as Error).message);
            } finally {
                if (active) timer = setTimeout(load, 2000);
            }
        }
        load();
        return () => {
            active = false;
            clearTimeout(timer);
        };
    }, []);

    const name = (id: string) => city?.assets.find(a => a.asset_id === id)?.name || id;
    const maxPriority = Math.max(1, ...queue.map(q => q.priority));
    const checkNames = [...new Set(health.flatMap(h => Object.keys(h.checks)))];
    const prioritizer = plugins?.recovery_prioritizer;

    return (
        <>
            <PageTitle title="Monitoring" subtitle="Live output of the recovery algorithm, health checks and the other groups' plug-ins" />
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
                                <p className="mt-2 font-mono text-[11px] text-slate-400">{p.env_var}</p>
                            </div>
                        ))}
                    </div>
                )}
            </Card>

            <Card className="mt-5" title="Recovery prioritization" icon={<ListOrdered size={18} />}
                right={prioritizer && <span className="text-xs text-slate-400">algorithm: <span className="font-semibold text-ink">{prioritizer.active}</span></span>}>
                {queue.length === 0 ? <Empty text="Nothing to recover. The algorithm ranks assets as soon as something is attacked or down." /> : (
                    <div className="overflow-x-auto">
                        <table className="w-full text-left text-sm">
                            <thead className="border-b border-slate-200 text-xs uppercase tracking-wide text-slate-400">
                                <tr>
                                    <th className="p-2">Rank</th>
                                    <th className="p-2">Asset</th>
                                    <th className="p-2">Stage</th>
                                    <th className="p-2 w-1/4">Priority score</th>
                                    <th className="p-2">Blocked by</th>
                                    <th className="p-2">Recommendation</th>
                                    <th className="p-2">Next step</th>
                                </tr>
                            </thead>
                            <tbody>
                                {queue.map(q => (
                                    <tr key={q.asset_id} className="border-b border-slate-100">
                                        <td className="p-2 text-lg font-bold text-slate-400">{q.rank}</td>
                                        <td className="p-2"><p className="font-semibold text-ink">{name(q.asset_id)}</p><p className="font-mono text-xs text-slate-400">{q.asset_id}</p></td>
                                        <td className="p-2"><Badge className={STAGE_STYLE[q.stage].cls}>{STAGE_STYLE[q.stage].label}</Badge></td>
                                        <td className="p-2">
                                            <div className="flex items-center gap-2">
                                                <div className="h-2 flex-1 overflow-hidden rounded-full bg-slate-200">
                                                    <div className="h-full rounded-full bg-recovery transition-all duration-700" style={{ width: `${(q.priority / maxPriority) * 100}%` }} />
                                                </div>
                                                <span className="w-12 text-right font-mono text-xs font-semibold">{q.priority}</span>
                                            </div>
                                        </td>
                                        <td className="p-2 font-mono text-xs">{q.blocked_by.join(", ") || "—"}</td>
                                        <td className="p-2 text-xs">{titleCase(q.recommendation)}</td>
                                        <td className="p-2 text-xs text-slate-500">{q.next_step}</td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </div>
                )}
            </Card>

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
