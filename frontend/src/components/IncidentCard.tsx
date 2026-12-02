import { ChevronRight, Clock } from "lucide-react";

import { hrefFor } from "../app/cityData";
import { SEVERITY_BADGE, STAGE_BADGE } from "../app/incidents";
import type { IncidentView } from "../app/incidents";
import { formatDuration } from "../recovery/recoveryModel";

import { Badge } from "./ui";
import VerificationBadge from "./VerificationBadge";


// Compact row (Overview "Recent incidents") or full card (incident lists).
export default function IncidentCard({ incident, compact = false, now }: {
    incident: IncidentView;
    compact?: boolean;
    now: number;
}) {
    const duration = incident.open
        ? `open ${formatDuration((now - incident.startedAt) / 1000)}`
        : `closed in ${formatDuration(incident.timeToRecover)}`;

    if (compact) {
        return (
            <a href={hrefFor({ page: "story", id: incident.incident.incident_id })}
                className="flex items-center gap-4 border-b border-slate-100 py-3 last:border-0 hover:bg-slate-50">
                <div className="min-w-0 flex-1">
                    <p className="text-xs font-medium text-slate-400">{incident.code}</p>
                    <p className="truncate font-semibold text-ink">{incident.title}</p>
                    <div className="mt-1 flex flex-wrap gap-1.5"><Badge className={SEVERITY_BADGE[incident.severity]}>{incident.severity}</Badge>
                        {incident.open && <VerificationBadge incidentId={incident.incident.incident_id} />}</div>
                </div>
                <div className="text-right">
                    <Badge className={STAGE_BADGE[incident.stage]}>{incident.stage}</Badge>
                    <p className="mt-1 text-xs text-slate-400">{duration}</p>
                </div>
                <ChevronRight size={18} className="text-slate-300" />
            </a>
        );
    }

    return (
        <a href={hrefFor({ page: "story", id: incident.incident.incident_id })}
            className="block rounded-2xl border border-slate-200 bg-card p-5 shadow-sm transition hover:-translate-y-0.5 hover:shadow-md">
            <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                    <p className="text-xs font-medium text-slate-400">{incident.code} · {incident.incident.incident_id.slice(0, 8)}</p>
                    <p className="mt-0.5 font-semibold text-ink">{incident.title}</p>
                </div>
                <Badge className={SEVERITY_BADGE[incident.severity]}>{incident.severity}</Badge>
            </div>
            <p className="mt-2 text-sm text-slate-500">
                {incident.incident.event_count} events · {incident.services.join(", ")}
            </p>
            {incident.open && <div className="mt-2"><VerificationBadge incidentId={incident.incident.incident_id} /></div>}
            <div className="mt-3 h-2 overflow-hidden rounded-full bg-slate-200">
                <div className={`h-full rounded-full ${incident.open ? "bg-recovery" : "bg-healthy"} transition-all duration-700`}
                    style={{ width: `${incident.progress}%` }} />
            </div>
            {incident.incident.closure && (
                <p className="mt-2 text-xs text-slate-500">
                    <Badge className={incident.incident.closure.reason === "FALSE_POSITIVE" ? "bg-slate-100 text-slate-600" : "bg-green-50 text-healthy"}>
                        {incident.incident.closure.reason === "FALSE_POSITIVE" ? "False positive" : "Closed by analyst"}
                    </Badge>
                    {incident.incident.closure.note && <span className="ml-2 italic">{incident.incident.closure.note}</span>}
                </p>
            )}
            <div className="mt-2 flex items-center justify-between text-xs text-slate-500">
                <Badge className={STAGE_BADGE[incident.stage]}>{incident.stage}</Badge>
                <span>{incident.progress}% restored</span>
                <span className="flex items-center gap-1"><Clock size={12} />{duration}</span>
            </div>
        </a>
    );
}
