import { useMemo, useState } from "react";
import { ArrowLeft, Clock, ListChecks, Server, ShieldAlert, Timer, Wrench, XCircle } from "lucide-react";

import { hrefFor, useCityData } from "../app/cityData";
import { SEVERITY_BADGE, STAGE_BADGE, STAGE_STYLE } from "../app/incidents";
import { useNow } from "../app/useNow";
import IncidentTimeline from "../components/IncidentTimeline";
import RecoveryPriority from "../components/RecoveryPriority";
import CloseIncidentDialog from "../components/CloseIncidentDialog";
import { Badge, Card, Empty, Notice, PageTitle, ProgressBar } from "../components/ui";
import {
    assetPlace,
    buildIncidentPlaybook,
    buildRecoveryQueue,
    buildTimeline,
    formatDuration,
    stageOf,
} from "../recovery/recoveryModel";
import { useCan } from "../app/user";


const STEP_STYLE: Record<string, string> = {
    BLOCK: "bg-red-50 text-critical",
    CONTAIN: "bg-orange-50 text-high",
    REVIEW: "bg-orange-50 text-high",
    INVESTIGATE: "bg-amber-50 text-warning",
    RESTORE: "bg-blue-50 text-recovery",
    MONITOR: "bg-slate-100 text-slate-600",
};

export function Playbook({ steps }: { steps: ReturnType<typeof buildIncidentPlaybook> }) {
    return (
        <ol className="space-y-2.5">
            {steps.map((step, i) => (
                <li key={i} className={`flex gap-3 rounded-xl border p-3 ${step.done ? "border-green-200 bg-green-50/50" : "border-slate-200"}`}>
                    <span className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-xs font-bold ${step.done ? "bg-healthy text-white" : STEP_STYLE[step.kind]}`}>
                        {step.done ? "✓" : i + 1}
                    </span>
                    <div>
                        <p className={`text-sm ${step.done ? "text-slate-400 line-through" : "text-slate-800"}`}>{step.text}</p>
                        {step.why && !step.done && <p className="mt-0.5 text-xs text-slate-500">{step.why}</p>}
                    </div>
                </li>
            ))}
        </ol>
    );
}

export default function IncidentDetails({ id }: { id: string }) {
    const can = useCan();
    const { city, incidents, backendOrder, refresh } = useCityData();
    const [notice, setNotice] = useState<{ ok: boolean; text: string } | null>(null);
    const [closing, setClosing] = useState(false);
    const now = useNow();
    const inc = incidents.find(i => i.incident.incident_id === id || i.code === id);

    const involved = useMemo(() => new Set(inc?.incident.impact.observed_assets || []), [inc]);

    const queue = useMemo(() => {
        if (!city) return [];
        const items = buildRecoveryQueue(city).filter(q => involved.has(q.asset.asset_id));
        if (!backendOrder) return items;
        const rank = (x: string) => (backendOrder.indexOf(x) + 1) || 1e9;
        return items.sort((a, b) => rank(a.asset.asset_id) - rank(b.asset.asset_id));
    }, [city, involved, backendOrder]);

    if (!city) return null;
    if (!inc) {
        return (
            <>
                <a href="#/incidents/open" className="mb-4 inline-flex items-center gap-1 text-sm text-recovery"><ArrowLeft size={16} /> Back</a>
                <Card><Empty text="Incident not found (the simulation may have been reset)." /></Card>
            </>
        );
    }

    const playbook = buildIncidentPlaybook(city, inc.incident, assetPlace);
    const timeline = buildTimeline(city, 100).filter(t => involved.has(t.assetId) && t.time >= inc.startedAt);
    const assets = city.assets.filter(a => involved.has(a.asset_id) || inc.incident.impact.potentially_affected_assets.includes(a.asset_id));

    return (
        <>
            <a href={inc.open ? "#/incidents/open" : "#/incidents/closed"} className="mb-3 inline-flex items-center gap-1 text-sm font-medium text-recovery hover:underline">
                <ArrowLeft size={16} /> {inc.open ? "Open incidents" : "Closed incidents"}
            </a>
            <PageTitle
                title={`${inc.code} · ${inc.title}`}
                subtitle={<span className="flex flex-wrap items-center gap-2">
                    <Badge className={SEVERITY_BADGE[inc.severity]}>{inc.severity}</Badge>
                    <Badge className={STAGE_BADGE[inc.stage]}>{inc.stage}</Badge>
                    <span>Started {new Date(inc.startedAt).toLocaleTimeString()} · {inc.open ? `open ${formatDuration((now - inc.startedAt) / 1000)}` : `closed in ${formatDuration(inc.timeToRecover)}`}</span>
                </span>}
                right={<div className="flex gap-2">
                    <a href={hrefFor({ page: "story", id: inc.incident.incident_id })}
                        className="rounded-lg bg-recovery px-3 py-2 text-sm font-semibold text-white">Incident story</a>
                    {inc.open && can("incident:close") && (
                        <button onClick={() => setClosing(true)}
                            className="flex items-center gap-2 rounded-lg border border-slate-300 bg-card px-3 py-2 text-sm font-medium text-slate-600 hover:bg-slate-50">
                            <XCircle size={15} /> Close incident
                        </button>
                    )}
                </div>}
            />
            <Notice notice={notice} onClose={() => setNotice(null)} />
            {inc.incident.closure && (
                <div className="mb-4 rounded-xl border border-slate-200 bg-card px-4 py-3 text-sm">
                    <span className="font-semibold text-ink">{inc.incident.closure.label}</span>
                    <span className="text-slate-500"> · {new Date(inc.incident.closure.closed_at).toLocaleTimeString()}{inc.incident.closure.closed_by ? ` · by ${inc.incident.closure.closed_by}` : ""}</span>
                    {inc.incident.closure.note && <p className="mt-1 italic text-slate-500">{inc.incident.closure.note}</p>}
                    {inc.incident.closure.restored_assets.length > 0 && <p className="mt-1 text-xs text-slate-500">Returned to normal: {inc.incident.closure.restored_assets.join(", ")}</p>}
                </div>
            )}
            {closing && <CloseIncidentDialog incident={inc} onClose={() => setClosing(false)}
                onDone={r => { setNotice(r); refresh(); }} />}

            <div className="grid grid-cols-2 gap-4 lg:grid-cols-5">
                {[
                    ["Time to detect", formatDuration(inc.timeToDetect)],
                    ["Time to contain", formatDuration(inc.timeToContain)],
                    ["Time to recover", formatDuration(inc.timeToRecover)],
                    ["City exposure", `${inc.incident.impact.exposure_percentage}%`],
                    ["Peak risk", inc.incident.impact.peak_risk_score],
                ].map(([label, value]) => (
                    <div key={label} className="rounded-2xl border border-slate-200 bg-card p-4 shadow-sm">
                        <p className="text-xs text-slate-500">{label}</p>
                        <p className="mt-1 text-2xl font-bold text-ink">{value}</p>
                    </div>
                ))}
            </div>

            <Card className="mt-5" title="Restoration progress" icon={<Timer size={18} />}
                right={<span className="text-sm font-semibold text-recovery">{inc.progress}%</span>}>
                <ProgressBar percent={inc.progress} bar={inc.open ? "bg-recovery" : "bg-healthy"} />
            </Card>

            <div className="mt-5 grid grid-cols-1 gap-5 xl:grid-cols-5">
                <Card title="Recommended actions" icon={<ListChecks size={18} />} className="xl:col-span-3">
                    <Playbook steps={playbook} />
                </Card>
                <Card title="Affected systems" icon={<Server size={18} />} className="xl:col-span-2">
                    <ul className="divide-y divide-slate-100">
                        {assets.map(a => {
                            const st = STAGE_STYLE[stageOf(a)];
                            return (
                                <li key={a.asset_id} className="flex items-center justify-between gap-3 py-2.5">
                                    <div>
                                        <p className="text-sm font-semibold text-ink">{a.name}</p>
                                        <p className="text-xs text-slate-400">{a.asset_id} · {assetPlace(a.asset_id)}{involved.has(a.asset_id) ? "" : " · knock-on"}</p>
                                    </div>
                                    <Badge className={st.cls}>{st.label}</Badge>
                                </li>
                            );
                        })}
                    </ul>
                </Card>
            </div>

            <Card className="mt-5" title="Recovery for this incident" icon={<Wrench size={18} />}>
                <RecoveryPriority items={queue} onResult={r => { setNotice(r); refresh(); }} />
            </Card>

            <Card className="mt-5" title="Incident timeline" icon={<Clock size={18} />}>
                <IncidentTimeline entries={timeline} />
            </Card>

            <p className="mt-4 flex items-center gap-1 text-xs text-slate-400"><ShieldAlert size={12} /> Incident id {inc.incident.incident_id}</p>
        </>
    );
}
