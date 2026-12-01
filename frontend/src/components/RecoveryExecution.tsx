import { CheckCircle2, Circle, Loader2, MinusCircle } from "lucide-react";

import type { ExecutionStep } from "../app/actions";


// Recovery Execution: restore from backup, lift isolation, return to
// operation, fail back to primary, update status. One row per step.
export default function RecoveryExecution({ steps, running = false }: { steps: ExecutionStep[]; running?: boolean }) {
    if (!steps.length) return null;
    return (
        <ol className="space-y-1.5">
            {steps.map(s => {
                const icon = s.status === "done"
                    ? <CheckCircle2 size={18} className="text-healthy" />
                    : s.status === "skipped"
                        ? <MinusCircle size={18} className="text-slate-400" />
                        : running
                            ? <Loader2 size={18} className="animate-spin text-recovery" />
                            : <Circle size={18} className="text-recovery" />;
                return (
                    <li key={s.key} className={`flex items-start gap-3 rounded-xl border p-3 ${
                        s.status === "skipped" ? "border-slate-100 opacity-60" : "border-slate-200"}`}>
                        <span className="mt-0.5 shrink-0">{icon}</span>
                        <div className="min-w-0 flex-1">
                            <p className="text-sm font-semibold text-ink">
                                {s.step}. {s.label}
                                {s.status === "skipped" && <span className="ml-2 text-xs font-normal text-slate-400">not needed</span>}
                                {s.status === "done" && <span className="ml-2 text-xs font-normal text-healthy">done</span>}
                            </p>
                            <p className="text-xs text-slate-500">{s.detail}</p>
                        </div>
                    </li>
                );
            })}
        </ol>
    );
}
