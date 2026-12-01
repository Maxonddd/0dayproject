import { useState } from "react";
import { CheckCircle2, ShieldOff, X } from "lucide-react";

import { closeIncident } from "../app/actions";
import type { ActionResult } from "../app/actions";
import type { IncidentView } from "../app/incidents";


const REASONS = [
    {
        key: "RESOLVED" as const,
        label: "Handled",
        icon: CheckCircle2,
        text: "The incident was dealt with. Close it and mark every system in it as recovered and back online.",
    },
    {
        key: "FALSE_POSITIVE" as const,
        label: "False positive",
        icon: ShieldOff,
        text: "Raised by mistake. Close it and return every system in it to normal.",
    },
];


// Close an incident by hand: handled already, or a false alarm.
export default function CloseIncidentDialog({ incident, onClose, onDone }: {
    incident: IncidentView;
    onClose: () => void;
    onDone: (result: ActionResult) => void;
}) {
    const [reason, setReason] = useState<"RESOLVED" | "FALSE_POSITIVE">("RESOLVED");
    const [note, setNote] = useState("");
    const [busy, setBusy] = useState(false);

    async function submit() {
        setBusy(true);
        const result = await closeIncident(incident.incident.incident_id, reason, note.trim());
        setBusy(false);
        onDone(result);
        if (result.ok) onClose();
    }

    return (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-navy/50 p-4 backdrop-blur-sm">
            <div className="w-full max-w-lg rounded-2xl bg-card p-6 shadow-2xl">
                <div className="mb-3 flex items-center justify-between">
                    <h3 className="text-lg font-bold text-ink">Close incident</h3>
                    <button onClick={onClose} className="text-slate-400 hover:text-ink"><X size={18} /></button>
                </div>
                <p className="mb-4 text-sm text-slate-500">
                    <span className="font-semibold text-ink">{incident.code}</span> · {incident.title}
                </p>
                <p className="mb-3 rounded-xl bg-blue-50 px-3 py-2 text-xs text-recovery">
                    Systems in this incident: {incident.incident.impact.observed_assets.join(", ")}. All of them are restored on close (risk 0, isolation lifted, back online).
                </p>
                <div className="space-y-2">
                    {REASONS.map(r => (
                        <label key={r.key} className={`flex cursor-pointer items-start gap-3 rounded-xl border p-3 ${
                            reason === r.key ? "border-recovery bg-blue-50" : "border-slate-200 hover:bg-slate-50"}`}>
                            <input type="radio" name="reason" checked={reason === r.key} onChange={() => setReason(r.key)}
                                className="mt-1 h-4 w-4 accent-recovery" />
                            <div>
                                <p className="flex items-center gap-1.5 text-sm font-semibold text-ink"><r.icon size={15} /> {r.label}</p>
                                <p className="text-xs text-slate-500">{r.text}</p>
                            </div>
                        </label>
                    ))}
                </div>
                <label className="mt-4 block text-xs font-semibold uppercase tracking-wide text-slate-400">Note (optional)</label>
                <textarea value={note} onChange={e => setNote(e.target.value)} rows={2} maxLength={300}
                    placeholder={reason === "FALSE_POSITIVE" ? "e.g. scheduled camera maintenance" : "e.g. handled by the on-site team"}
                    className="mt-1 w-full rounded-xl border border-slate-200 bg-card p-3 text-sm text-ink placeholder:text-slate-400 focus:border-recovery focus:outline-none" />
                <div className="mt-5 flex justify-end gap-2">
                    <button onClick={onClose} className="rounded-lg border border-slate-200 px-4 py-2 text-sm hover:bg-slate-50">Cancel</button>
                    <button disabled={busy} onClick={submit}
                        className="rounded-lg bg-recovery px-4 py-2 text-sm font-semibold text-white disabled:opacity-40">
                        {busy ? "Closing..." : "Close incident"}
                    </button>
                </div>
            </div>
        </div>
    );
}
