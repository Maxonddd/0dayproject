import { useEffect, useState } from "react";
import { ArrowRight, PlayCircle, ShieldCheck, X } from "lucide-react";

import { executeRecovery, getExecutionPlan } from "../app/actions";
import type { ExecutionRun, ExecutionStep, RecoveryChecks } from "../app/actions";

import RecoveryExecution from "./RecoveryExecution";
import { Badge } from "./ui";


const CHECKS: { key: keyof RecoveryChecks; label: string }[] = [
    { key: "threat_removed", label: "Threat removed" },
    { key: "integrity_verified", label: "Integrity verified (config / firmware)" },
    { key: "health_check_passed", label: "Health check passed" },
    { key: "approved", label: "Analyst approves restoring service" },
];

export interface ExecutionTarget {
    assetId: string | null;           // null = whole queue in priority order
    label: string;                    // asset name, or "the whole recovery plan"
    order?: { asset_id: string; name: string }[];
}


// Verify once, then run Recovery Execution (5 steps per asset) for one asset
// or for every asset in the recovery queue, in priority order.
export default function ExecutionDialog({ target, onClose, onDone }: {
    target: ExecutionTarget;
    onClose: () => void;
    onDone?: () => void;
}) {
    const [checks, setChecks] = useState<RecoveryChecks>({
        threat_removed: false, integrity_verified: false, health_check_passed: false, approved: false,
    });
    const [preview, setPreview] = useState<ExecutionStep[]>([]);
    const [busy, setBusy] = useState(false);
    const [run, setRun] = useState<ExecutionRun | null>(null);
    const [error, setError] = useState("");
    const all = Object.values(checks).every(Boolean);
    const assetId = target.assetId;

    useEffect(() => {
        if (!assetId) return;
        let active = true;
        getExecutionPlan(assetId).then(steps => { if (active) setPreview(steps); });
        return () => { active = false; };
    }, [assetId]);

    async function execute() {
        setBusy(true);
        setError("");
        try {
            setRun(await executeRecovery(assetId, checks));
            onDone?.();
        } catch (e) {
            setError((e as Error).message);
        }
        setBusy(false);
    }

    const name = (id: string) => target.order?.find(o => o.asset_id === id)?.name || id;

    return (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-navy/50 p-4 backdrop-blur-sm">
            <div className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-2xl bg-card p-6 shadow-2xl">
                <div className="mb-3 flex items-center justify-between">
                    <h3 className="flex items-center gap-2 text-lg font-bold text-ink"><PlayCircle size={20} className="text-recovery" /> Recovery execution</h3>
                    <button onClick={onClose} className="text-slate-400 hover:text-ink"><X size={18} /></button>
                </div>

                {!run && (
                    <>
                        <p className="mb-4 text-sm text-slate-500">
                            {assetId
                                ? <>Restore <span className="font-semibold text-ink">{target.label}</span>. If it is not contained yet, it is contained first.</>
                                : <>Run the <span className="font-semibold text-ink">whole recovery plan</span> in priority order. Each asset is contained if needed, then goes through the 5 execution steps.</>}
                        </p>
                        {!assetId && target.order && target.order.length > 0 && (
                            <ol className="mb-4 flex flex-wrap items-center gap-1.5 text-xs">
                                {target.order.map((o, i) => (
                                    <li key={o.asset_id} className="flex items-center gap-1.5">
                                        {i > 0 && <ArrowRight size={12} className="text-slate-400" />}
                                        <Badge className="bg-blue-50 text-recovery">{i + 1}. {o.name}</Badge>
                                    </li>
                                ))}
                            </ol>
                        )}
                        <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-400">1. Verify</p>
                        <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                            {CHECKS.map(c => (
                                <label key={c.key} className="flex cursor-pointer items-center gap-3 rounded-xl border border-slate-200 p-3 hover:bg-slate-50">
                                    <input type="checkbox" checked={checks[c.key]}
                                        onChange={e => setChecks({ ...checks, [c.key]: e.target.checked })}
                                        className="h-4 w-4 accent-recovery" />
                                    <span className="text-sm text-slate-700">{c.label}</span>
                                </label>
                            ))}
                        </div>
                        {assetId && preview.length > 0 && (
                            <>
                                <p className="mb-2 mt-5 text-xs font-semibold uppercase tracking-wide text-slate-400">2. Recovery execution (runs in this order)</p>
                                <RecoveryExecution steps={preview} running={busy} />
                            </>
                        )}
                    </>
                )}

                {run && (
                    <>
                        <div className="mb-4 flex flex-wrap items-center gap-3 rounded-xl bg-green-50 px-4 py-3 text-sm text-healthy">
                            <ShieldCheck size={18} />
                            <span>City continuity {run.continuity_before}% <ArrowRight size={12} className="inline" /> <span className="font-bold">{run.continuity_after}%</span></span>
                            <span className="text-xs text-slate-500">order by {run.algorithm}</span>
                        </div>
                        <div className="space-y-4">
                            {run.results.map((r, i) => (
                                <div key={r.asset_id} className="rounded-xl border border-slate-200 p-4">
                                    <div className="mb-2 flex flex-wrap items-center gap-2">
                                        <span className="flex h-6 w-6 items-center justify-center rounded-full bg-recovery text-xs font-bold text-white">{i + 1}</span>
                                        <span className="font-semibold text-ink">{r.name || name(r.asset_id)}</span>
                                        <span className="font-mono text-xs text-slate-400">{r.asset_id}</span>
                                        {r.contained_first && <Badge className="bg-orange-50 text-high">contained first</Badge>}
                                        {r.recovered
                                            ? <Badge className="bg-green-50 text-healthy">recovered</Badge>
                                            : r.gated ? <Badge className="bg-amber-50 text-warning">skipped: verify first</Badge>
                                            : <Badge className="bg-red-50 text-critical">{r.reason || "not recovered"}</Badge>}
                                        {r.continuity_after !== undefined && <span className="ml-auto text-xs text-slate-500">continuity {r.continuity_after}%</span>}
                                    </div>
                                    {r.gated
                                        ? <p className="text-sm text-warning">{r.reason}</p>
                                        : <RecoveryExecution steps={r.execution} />}
                                </div>
                            ))}
                        </div>
                        {run.remaining.length > 0 && (
                            <p className="mt-3 text-xs text-warning">Still in the queue: {run.remaining.join(", ")}</p>
                        )}
                    </>
                )}

                {error && <p className="mt-4 rounded-xl bg-red-50 px-3 py-2 text-sm text-critical">{error}</p>}

                <div className="mt-5 flex justify-end gap-2">
                    {run ? (
                        <button onClick={onClose} className="rounded-lg bg-recovery px-4 py-2 text-sm font-semibold text-white">Close</button>
                    ) : (
                        <>
                            <button onClick={onClose} className="rounded-lg border border-slate-200 px-4 py-2 text-sm hover:bg-slate-50">Cancel</button>
                            <button disabled={!all || busy} onClick={execute}
                                className="rounded-lg bg-recovery px-4 py-2 text-sm font-semibold text-white disabled:opacity-40">
                                {busy ? "Executing..." : assetId ? "Execute recovery" : "Execute plan"}
                            </button>
                        </>
                    )}
                </div>
            </div>
        </div>
    );
}
