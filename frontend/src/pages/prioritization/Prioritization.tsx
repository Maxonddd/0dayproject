import { Calculator, ListOrdered } from "lucide-react";

import { useCityData } from "../../app/cityData";
import { STAGE_STYLE, titleCase } from "../../app/incidents";
import { useIntegration } from "../../app/useIntegration";
import type { PluginInfo, QueueRow } from "../../app/useIntegration";
import { Badge, Card, Empty, PageTitle } from "../../components/ui";


// Weights mirror backend/recovery_group/recovery_prioritizer.py.
const FACTORS = [
    { name: "Criticality", formula: "3 × criticality (1-5)", why: "More important city services first." },
    { name: "Cascade", formula: "1.5 × number of dependent assets", why: "Recovering it unblocks more of the queue." },
    { name: "Safety risk", formula: "2 × type weight × risk / 100", why: "Water and power (1.0) outrank traffic (0.9), IT and comms (0.7), IoT (0.4), cameras (0.3)." },
    { name: "Waiting time", formula: "up to +1 over 15 minutes", why: "Nothing waits forever behind newer failures." },
    { name: "Backup", formula: "+5 if a backup exists", why: "Failover brings it back fastest." },
];


// Recovery role 1: the dependency-aware recovery order, in its own folder so
// it can be moved elsewhere later without touching the other pages.
export default function Prioritization() {
    const { city } = useCityData();
    const { data, error } = useIntegration<[{ plugins: Record<string, PluginInfo> }, QueueRow[]]>(["status", "recovery-queue?mode=simulation"]);
    const prioritizer = data?.[0].plugins.recovery_prioritizer;
    const queue = data?.[1] ?? [];
    const name = (id: string) => city?.assets.find(a => a.asset_id === id)?.name || id;
    const maxPriority = Math.max(1, ...queue.map(q => q.priority));

    return (
        <>
            <PageTitle title="Prioritization" subtitle="Recovery order from the recovery group's dependency-aware algorithm (role 1)" />
            {error && <div className="mb-4 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-warning">{error}</div>}
            {prioritizer?.error && <div className="mb-4 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-critical">Algorithm failed to load, using the built-in order: {prioritizer.error}</div>}

            <Card title="Recovery order" icon={<ListOrdered size={18} />}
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

            <Card className="mt-5" title="How the score works" icon={<Calculator size={18} />}>
                <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-5">
                    {FACTORS.map(f => (
                        <div key={f.name} className="rounded-xl border border-slate-200 p-4">
                            <p className="font-semibold text-ink">{f.name}</p>
                            <p className="mt-1 font-mono text-xs text-recovery">{f.formula}</p>
                            <p className="mt-2 text-xs text-slate-500">{f.why}</p>
                        </div>
                    ))}
                </div>
                <p className="mt-3 text-xs text-slate-500">An asset that is blocked by a dependency that is still down always comes after that dependency, whatever its score.</p>
            </Card>
        </>
    );
}
