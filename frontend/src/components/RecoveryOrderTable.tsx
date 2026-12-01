import { ListOrdered } from "lucide-react";

import { useCityData } from "../app/cityData";
import { STAGE_STYLE, titleCase } from "../app/incidents";
import type { PluginInfo, QueueRow } from "../app/useIntegration";

import { Badge, Card, Empty } from "./ui";


// Live recovery order from the role-1 algorithm (Prioritization and Monitoring).
export default function RecoveryOrderTable({ queue, prioritizer, title = "Recovery order", className = "", onExecute, actions }: {
    queue: QueueRow[];
    onExecute?: (row: QueueRow, name: string) => void;
    actions?: React.ReactNode;
    prioritizer?: PluginInfo;
    title?: string;
    className?: string;
}) {
    const { city } = useCityData();
    const name = (id: string) => city?.assets.find(a => a.asset_id === id)?.name || id;
    const maxPriority = Math.max(1, ...queue.map(q => q.priority));

    return (
            <Card className={className} title={title} icon={<ListOrdered size={18} />}
                right={<div className="flex flex-wrap items-center gap-3">{prioritizer && <span className="text-xs text-slate-400">algorithm: <span className="font-semibold text-ink">{prioritizer.active}</span></span>}{actions}</div>}>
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
                                    {onExecute && <th className="p-2 text-right">Action</th>}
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
                                        {onExecute && (
                                            <td className="p-2 text-right">
                                                <button disabled={q.blocked_by.length > 0} onClick={() => onExecute(q, name(q.asset_id))}
                                                    title={q.blocked_by.length ? `Wait for ${q.blocked_by.join(", ")}` : "Contain if needed, then run the 5 recovery steps"}
                                                    className="rounded-lg bg-recovery px-3 py-1.5 text-xs font-semibold text-white disabled:opacity-40">Execute</button>
                                            </td>
                                        )}
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </div>
                )}
            </Card>
    );
}
