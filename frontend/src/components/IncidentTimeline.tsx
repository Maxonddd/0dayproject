import type { TimelineEntry } from "../recovery/recoveryModel";

import { Empty } from "./ui";


const DOT: Record<TimelineEntry["kind"], string> = {
    DETECT: "bg-warning",
    CONTAIN: "bg-high",
    RECOVER: "bg-healthy",
    FAILED: "bg-slate-400",
};

const KIND_LABEL: Record<TimelineEntry["kind"], string> = {
    DETECT: "Detect",
    CONTAIN: "Contain",
    RECOVER: "Recover",
    FAILED: "Not executed",
};

export default function IncidentTimeline({ entries, empty }: { entries: TimelineEntry[]; empty?: string }) {
    if (!entries.length) return <Empty text={empty || "No activity yet."} />;
    return (
        <ol className="relative ml-2 border-l-2 border-slate-200">
            {entries.map((t, i) => (
                <li key={i} className="mb-4 ml-5">
                    <span className={`absolute -left-[7px] mt-1.5 h-3 w-3 rounded-full ring-4 ring-white ${DOT[t.kind]}`} />
                    <div className="flex flex-wrap items-baseline gap-x-3">
                        <span className="font-mono text-xs text-slate-400">{new Date(t.time).toLocaleTimeString()}</span>
                        <span className="text-xs font-semibold uppercase tracking-wide text-slate-400">{KIND_LABEL[t.kind]}</span>
                        <span className="text-sm font-semibold text-navy">{t.title}</span>
                        <span className="font-mono text-xs text-recovery">{t.assetId}</span>
                    </div>
                    <p className="text-xs text-slate-500">{t.detail}</p>
                </li>
            ))}
        </ol>
    );
}
