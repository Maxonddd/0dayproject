import { CheckCircle2, Circle, CircleDot, MinusCircle, RotateCw } from "lucide-react";

import type { FieldTask, Verification } from "../app/verification";
import type { CityIncident } from "../recovery/recoveryModel";


type StepState = "done" | "now" | "todo" | "skipped";

interface LoopStep {
    key: string;
    label: string;
    who: string;
    state: StepState;
    detail: string;
}


// The command & control loop for one incident: who does what, and where the
// incident is right now. Sense -> verify -> decide -> act -> confirm in the
// field -> monitor, and back to sensing.
function buildLoop(incident: CityIncident, verification?: Verification, tasks: FieldTask[] = []): LoopStep[] {
    const mine = tasks.filter(t => t.incident_id === incident.incident_id);
    const status = incident.status ?? "";
    const closed = status === "RESOLVED" || status === "FALSE_POSITIVE";
    const falseAlarm = status === "FALSE_POSITIVE" || verification?.status === "FALSE_POSITIVE"
        || verification?.status === "LIKELY_FALSE_POSITIVE";
    const confirmed = verification?.status === "CONFIRMED";
    const progress = incident.response_progress;
    const acted = !!progress && (progress.contained_assets.length > 0 || progress.recovered_assets.length > 0);
    const fieldVerify = mine.filter(t => t.kind === "VERIFY_ON_SITE");
    const fieldConfirm = mine.filter(t => t.kind === "CONFIRM_RESTORED");
    const fieldOpen = mine.filter(t => t.status === "NEW" || t.status === "ACKNOWLEDGED");
    const confirmedInField = fieldConfirm.length > 0 && fieldConfirm.every(t => t.status === "DONE" || t.status === "CANCELLED");

    const steps: LoopStep[] = [
        {
            key: "sense", label: "Sense", who: "Sensors, logs, ML",
            state: "done", detail: `${incident.event_count} event(s) correlated`,
        },
        {
            key: "verify", label: "Verify", who: "SOC operator + field",
            state: confirmed || falseAlarm ? "done" : "now",
            detail: verification
                ? `${verification.status_text}${fieldVerify.some(t => t.status !== "DONE" && t.status !== "CANCELLED") ? " · technician checking" : ""}`
                : "Checking the evidence",
        },
        {
            key: "decide", label: "Decide", who: "SOC commander",
            state: falseAlarm ? (closed ? "done" : "now") : !confirmed ? "todo" : acted || closed ? "done" : "now",
            detail: falseAlarm ? "Do not isolate: false alarm" : confirmed ? (acted ? "Isolate and restore in priority order" : "Approve isolation") : "Waits for verification",
        },
        {
            key: "act", label: "Act", who: "SOC commander",
            state: falseAlarm ? "skipped" : !confirmed ? "todo" : (progress && progress.unresolved_assets.length === 0) || closed ? "done" : acted ? "now" : "todo",
            detail: falseAlarm ? "Nothing isolated"
                : progress ? `${progress.contained_assets.length} isolated · ${progress.recovered_assets.length}/${progress.total_assets} restored` : "",
        },
        {
            key: "field", label: "Confirm in field", who: "Field technician",
            state: falseAlarm ? (fieldVerify.some(t => t.status === "DONE") ? "done" : "skipped")
                : confirmedInField ? "done" : fieldOpen.length ? "now" : closed ? "skipped" : "todo",
            detail: fieldOpen.length ? `${fieldOpen.length} open field task(s)` : confirmedInField ? "Service confirmed on site" : "",
        },
        {
            key: "monitor", label: "Monitor & close", who: "SOC",
            state: closed ? "done" : "todo",
            detail: closed ? (status === "FALSE_POSITIVE" ? "Closed as false alarm" : "Resolved, watching for relapse") : "",
        },
    ];
    // only one "now": the first one
    let seen = false;
    for (const s of steps) {
        if (s.state === "now") {
            if (seen) s.state = "todo";
            seen = true;
        }
    }
    return steps;
}


const ICON: Record<StepState, typeof Circle> = { done: CheckCircle2, now: CircleDot, todo: Circle, skipped: MinusCircle };
const COLOR: Record<StepState, string> = {
    done: "border-green-200 bg-green-50 text-healthy",
    now: "border-recovery bg-blue-50 text-recovery ring-2 ring-recovery/30",
    todo: "border-slate-200 bg-card text-slate-400",
    skipped: "border-dashed border-slate-200 bg-card text-slate-400",
};


export default function ControlLoop({ incident, verification, tasks, compact = false }: {
    incident: CityIncident;
    verification?: Verification;
    tasks?: FieldTask[];
    compact?: boolean;
}) {
    const steps = buildLoop(incident, verification, tasks);
    return (
        <div>
            <div className="mb-2 flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
                <RotateCw size={14} /> Command &amp; control loop
            </div>
            <ol className={`grid gap-2 ${compact ? "grid-cols-3 md:grid-cols-6" : "grid-cols-2 md:grid-cols-3 xl:grid-cols-6"}`}>
                {steps.map((s, i) => {
                    const Icon = ICON[s.state];
                    return (
                        <li key={s.key} className={`rounded-xl border px-3 py-2 ${COLOR[s.state]}`}>
                            <div className="flex items-center gap-1.5 text-sm font-semibold">
                                <Icon size={15} className="shrink-0" />
                                <span className="truncate">{i + 1}. {s.label}</span>
                            </div>
                            {!compact && <p className="mt-0.5 text-[11px] text-slate-500">{s.who}</p>}
                            {!compact && s.detail && <p className="mt-1 text-xs text-slate-600">{s.detail}</p>}
                        </li>
                    );
                })}
            </ol>
        </div>
    );
}
