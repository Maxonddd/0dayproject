import { useState } from "react";
import { CheckCircle2, CircleHelp, HardHat, ShieldCheck, ShieldQuestion, ShieldX, XCircle } from "lucide-react";

import { useCan } from "../app/user";
import { decideVerification, minutesAgo, requestFieldCheck, TASK_KIND_TEXT, VERIFICATION_STYLE } from "../app/verification";
import type { FieldTask, Verification } from "../app/verification";
import { Badge, Card } from "./ui";


const ICON = {
    CONFIRMED: ShieldCheck,
    NEEDS_VERIFICATION: ShieldQuestion,
    LIKELY_FALSE_POSITIVE: ShieldX,
    FALSE_POSITIVE: ShieldX,
};


// "Is it real?": the false-alarm gate for one incident. Shows the evidence
// checks, the score, what the field technician found, and lets the SOC
// confirm it / flag it as a false alarm / send a field check.
export default function VerificationCard({ verification, tasks, primaryAsset, onChanged }: {
    verification: Verification;
    tasks: FieldTask[];
    primaryAsset: string;
    onChanged: (notice: { ok: boolean; text: string }) => void;
}) {
    const can = useCan();
    const [busy, setBusy] = useState(false);
    const [note, setNote] = useState("");
    const v = verification;
    const style = VERIFICATION_STYLE[v.status];
    const Icon = ICON[v.status];
    const mine = tasks.filter(t => t.incident_id === v.incident_id);
    const openCheck = mine.find(t => t.kind === "VERIFY_ON_SITE" && (t.status === "NEW" || t.status === "ACKNOWLEDGED"));
    const final = v.status === "FALSE_POSITIVE";

    async function run(what: () => Promise<unknown>, ok: string) {
        setBusy(true);
        try {
            await what();
            onChanged({ ok: true, text: ok });
            setNote("");
        } catch (error) {
            onChanged({ ok: false, text: (error as Error).message });
        } finally {
            setBusy(false);
        }
    }

    return (
        <Card title="Is it real? Verify before acting" icon={<Icon size={20} className={style.badge.split(" ")[1]} />}
            right={<Badge className={style.badge}>{v.status_text}</Badge>}>
            <div className="grid gap-5 lg:grid-cols-[1fr_1.2fr]">
                <div>
                    <div className="mb-1 flex items-end justify-between">
                        <span className="text-sm text-slate-500">Evidence score</span>
                        <span className="text-2xl font-black text-ink">{v.score}<span className="text-sm font-medium text-slate-400">/100</span></span>
                    </div>
                    <div className="relative mb-3 h-3 overflow-hidden rounded-full bg-slate-200">
                        <div className={`h-full rounded-full ${v.status === "CONFIRMED" ? "bg-critical" : v.status === "NEEDS_VERIFICATION" ? "bg-warning" : "bg-slate-400"}`}
                            style={{ width: `${v.score}%` }} />
                        <div className="absolute top-0 h-full w-0.5 bg-ink/60" style={{ left: `${v.confirm_at}%` }} title="Confirmed from here" />
                    </div>
                    <p className="text-sm text-ink"><span className="font-semibold">Why: </span>{v.why}</p>
                    <p className={`mt-2 rounded-xl px-3 py-2 text-sm font-medium ${v.can_act ? "bg-red-50 text-critical" : "bg-amber-50 text-warning"}`}>
                        {v.can_act ? "Isolation allowed. " : "Isolation is blocked until the incident is confirmed. "}
                        {v.next_step}
                    </p>

                    {mine.length > 0 && (
                        <div className="mt-3 space-y-1.5">
                            {mine.map(t => (
                                <div key={t.task_id} className="flex items-center gap-2 rounded-lg border border-slate-200 px-3 py-1.5 text-xs">
                                    <HardHat size={14} className="shrink-0 text-recovery" />
                                    <span className="font-semibold text-ink">{TASK_KIND_TEXT[t.kind]}</span>
                                    <span className="truncate text-slate-500">{t.asset_name}</span>
                                    <span className="ml-auto whitespace-nowrap text-slate-500">
                                        {t.status === "DONE"
                                            ? (t.result === "ISSUE_FOUND" ? "problem found" : "all clear") + ` · ${t.completed_by}`
                                            : t.status === "ACKNOWLEDGED" ? `on the way · ${t.acknowledged_by}`
                                                : t.status === "NEW" ? `sent ${minutesAgo(t.created_at)}` : "cancelled"}
                                    </span>
                                </div>
                            ))}
                        </div>
                    )}

                    {!final && (can("incident:verify") || can("tasks:assign")) && (
                        <div className="mt-4 space-y-2">
                            <input value={note} onChange={e => setNote(e.target.value)} placeholder="Note (optional): what did you check?"
                                className="w-full rounded-lg border border-slate-300 bg-card px-3 py-2 text-sm text-ink" />
                            <div className="flex flex-wrap gap-2">
                                {can("incident:verify") && v.status !== "CONFIRMED" && (
                                    <button disabled={busy} onClick={() => run(() => decideVerification(v.incident_id, "CONFIRMED", note), "Incident confirmed: isolation is now allowed.")}
                                        className="rounded-lg bg-critical px-3 py-2 text-sm font-semibold text-white hover:opacity-90 disabled:opacity-50">
                                        Confirm it is real
                                    </button>
                                )}
                                {can("incident:verify") && v.status !== "LIKELY_FALSE_POSITIVE" && (
                                    <button disabled={busy} onClick={() => run(() => decideVerification(v.incident_id, "LIKELY_FALSE_POSITIVE", note), "Flagged as a likely false alarm: nothing will be isolated.")}
                                        className="rounded-lg border border-slate-300 bg-card px-3 py-2 text-sm font-semibold text-slate-600 hover:bg-slate-50 disabled:opacity-50">
                                        Flag as false alarm
                                    </button>
                                )}
                                {can("tasks:assign") && !openCheck && (
                                    <button disabled={busy} onClick={() => run(() => requestFieldCheck(v.incident_id, primaryAsset, note || "Requested by the SOC"), "Field check sent to the technician.")}
                                        className="flex items-center gap-1.5 rounded-lg border border-recovery px-3 py-2 text-sm font-semibold text-recovery hover:bg-blue-50 disabled:opacity-50">
                                        <HardHat size={15} /> Send field check
                                    </button>
                                )}
                            </div>
                        </div>
                    )}
                </div>

                <ul className="space-y-1.5">
                    {v.checks.map(c => {
                        const CIcon = c.passed === true ? CheckCircle2 : c.passed === false ? XCircle : CircleHelp;
                        return (
                            <li key={c.key} className="flex items-start gap-2 rounded-lg px-2 py-1.5 text-sm hover:bg-slate-50">
                                <CIcon size={16} className={`mt-0.5 shrink-0 ${c.passed === true ? "text-critical" : c.passed === false ? "text-healthy" : "text-slate-300"}`} />
                                <div className="min-w-0 flex-1">
                                    <p className="font-medium text-ink">{c.label}</p>
                                    <p className="text-xs text-slate-500">{c.detail}</p>
                                </div>
                                {c.points !== 0 && (
                                    <span className={`shrink-0 text-xs font-bold ${c.points > 0 ? "text-critical" : "text-healthy"}`}>
                                        {c.points > 0 ? "+" : ""}{c.points}
                                    </span>
                                )}
                            </li>
                        );
                    })}
                </ul>
            </div>
        </Card>
    );
}
