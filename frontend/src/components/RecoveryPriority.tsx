import { useState } from "react";
import { Lock, X } from "lucide-react";

import { containAsset, recoverAsset } from "../app/actions";
import type { ActionResult, RecoveryChecks } from "../app/actions";
import type { QueueItem } from "../recovery/recoveryModel";

import { Badge, Empty } from "./ui";
import { STAGE_STYLE } from "../app/incidents";



const CHECKS: { key: keyof RecoveryChecks; label: string }[] = [
    { key: "threat_removed", label: "Threat removed from the asset" },
    { key: "integrity_verified", label: "Integrity verified (config / firmware)" },
    { key: "health_check_passed", label: "Health check passed" },
    { key: "approved", label: "Analyst approves restoring service" },
];


export default function RecoveryPriority({ items, onResult, highlight, limit }: {
    items: QueueItem[];
    onResult: (result: ActionResult) => void;
    highlight?: string | null;
    limit?: number;
}) {
    const [busy, setBusy] = useState<string | null>(null);
    const [recovering, setRecovering] = useState<QueueItem | null>(null);

    if (!items.length) return <Empty text="All city services are healthy. Nothing to recover." />;

    const shown = limit ? items.slice(0, limit) : items;

    async function contain(item: QueueItem) {
        setBusy(item.asset.asset_id);
        onResult(await containAsset(item.asset.asset_id, item.asset.name));
        setBusy(null);
    }

    async function recover(item: QueueItem, checks: RecoveryChecks) {
        setBusy(item.asset.asset_id);
        const result = await recoverAsset(item.asset.asset_id, item.asset.name, checks);
        onResult(result);
        setBusy(null);
        setRecovering(null);
    }

    return (
        <>
            <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                    <thead className="border-b border-slate-200 text-xs uppercase tracking-wide text-slate-400">
                        <tr>
                            <th className="p-2">#</th>
                            <th className="p-2">Asset</th>
                            <th className="p-2">Status</th>
                            <th className="p-2">Criticality</th>
                            <th className="p-2">Impact</th>
                            <th className="p-2">Next step</th>
                            <th className="p-2 text-right">Action</th>
                        </tr>
                    </thead>
                    <tbody>
                        {shown.map((item, i) => (
                            <tr key={item.asset.asset_id}
                                className={`border-b border-slate-100 align-middle ${highlight === item.asset.asset_id ? "bg-blue-50" : ""}`}>
                                <td className="p-2 text-lg font-bold text-slate-300">{i + 1}</td>
                                <td className="p-2">
                                    <p className="font-semibold text-navy">{item.asset.name}</p>
                                    <p className="font-mono text-xs text-slate-400">{item.asset.asset_id} · risk {item.asset.risk_score}</p>
                                </td>
                                <td className="p-2">
                                    <Badge className={STAGE_STYLE[item.stage].cls}>{STAGE_STYLE[item.stage].label}</Badge>
                                    {item.asset.backup_active && <Badge className="ml-1 bg-blue-50 text-recovery">backup</Badge>}
                                </td>
                                <td className="p-2">
                                    <div className="flex gap-1" title={`Criticality ${item.asset.criticality}/5`}>
                                        {[1, 2, 3, 4, 5].map(n => (
                                            <span key={n} className={`h-2 w-2 rounded-full ${n <= item.asset.criticality ? "bg-high" : "bg-slate-200"}`} />
                                        ))}
                                    </div>
                                </td>
                                <td className="p-2 text-xs text-slate-500">
                                    {item.dependents.length ? `${item.dependents.length} dependent${item.dependents.length > 1 ? "s" : ""}` : "no dependents"}
                                </td>
                                <td className="p-2 text-xs text-slate-600">
                                    {item.blockedBy.length > 0 && <Lock size={12} className="mr-1 inline text-slate-400" />}
                                    {item.nextStep}
                                </td>
                                <td className="p-2">
                                    <div className="flex justify-end gap-2">
                                        {item.canContain && (
                                            <button disabled={busy !== null} onClick={() => contain(item)}
                                                className="rounded-lg bg-high px-3 py-1.5 text-xs font-semibold text-white hover:opacity-90 disabled:opacity-40">
                                                {busy === item.asset.asset_id ? "..." : "Contain"}
                                            </button>
                                        )}
                                        {item.canRecover && (
                                            <button disabled={busy !== null || item.blockedBy.length > 0} onClick={() => setRecovering(item)}
                                                className="rounded-lg bg-recovery px-3 py-1.5 text-xs font-semibold text-white hover:opacity-90 disabled:opacity-40">
                                                Recover
                                            </button>
                                        )}
                                    </div>
                                </td>
                            </tr>
                        ))}
                    </tbody>
                </table>
            </div>

            {recovering && (
                <RecoveryDialog item={recovering} busy={busy !== null}
                    onCancel={() => setRecovering(null)}
                    onConfirm={checks => recover(recovering, checks)} />
            )}
        </>
    );
}


function RecoveryDialog({ item, busy, onCancel, onConfirm }: {
    item: QueueItem;
    busy: boolean;
    onCancel: () => void;
    onConfirm: (checks: RecoveryChecks) => void;
}) {
    const [checks, setChecks] = useState<RecoveryChecks>({
        threat_removed: false, integrity_verified: false, health_check_passed: false, approved: false,
    });
    const all = Object.values(checks).every(Boolean);

    return (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-navy/50 p-4 backdrop-blur-sm">
            <div className="w-full max-w-md rounded-2xl bg-card p-6 shadow-2xl">
                <div className="mb-3 flex items-center justify-between">
                    <h3 className="text-lg font-bold text-navy">Verified recovery</h3>
                    <button onClick={onCancel} className="text-slate-400 hover:text-navy"><X size={18} /></button>
                </div>
                <p className="mb-4 text-sm text-slate-500">
                    Restore <span className="font-semibold text-navy">{item.asset.name}</span> ({item.asset.asset_id}) to normal operation.
                    All checks are required.
                </p>
                <div className="space-y-2">
                    {CHECKS.map(c => (
                        <label key={c.key} className="flex cursor-pointer items-center gap-3 rounded-xl border border-slate-200 p-3 hover:bg-slate-50">
                            <input type="checkbox" checked={checks[c.key]}
                                onChange={e => setChecks({ ...checks, [c.key]: e.target.checked })}
                                className="h-4 w-4 accent-recovery" />
                            <span className="text-sm text-slate-700">{c.label}</span>
                        </label>
                    ))}
                </div>
                <div className="mt-5 flex justify-end gap-2">
                    <button onClick={onCancel} className="rounded-lg border border-slate-200 px-4 py-2 text-sm hover:bg-slate-50">Cancel</button>
                    <button disabled={!all || busy} onClick={() => onConfirm(checks)}
                        className="rounded-lg bg-recovery px-4 py-2 text-sm font-semibold text-white disabled:opacity-40">
                        {busy ? "Restoring..." : "Restore service"}
                    </button>
                </div>
            </div>
        </div>
    );
}
