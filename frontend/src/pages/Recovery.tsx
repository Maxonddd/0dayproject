import { useMemo, useState } from "react";
import { Clock, ListChecks, PlayCircle, RotateCcw, ShieldCheck, Timer, Wrench } from "lucide-react";

import { resetSimulation } from "../app/actions";
import { useCityData } from "../app/cityData";
import { cityState, percentColor, SEVERITY_BADGE, STAGE_STYLE } from "../app/incidents";
import ExecutionDialog from "../components/ExecutionDialog";
import IncidentTimeline from "../components/IncidentTimeline";
import RecoveryPriority from "../components/RecoveryPriority";
import { Badge, Card, CityStateBanner, Empty, Notice, PageTitle, ProgressBar } from "../components/ui";
import {
    assetPlace,
    average,
    buildIncidentPlaybook,
    buildRecoveryQueue,
    buildTimeline,
    formatDuration,
    serviceRestoration,
    stageOf,
} from "../recovery/recoveryModel";
import type { RecoveryStage } from "../recovery/recoveryModel";
import { Playbook } from "./IncidentDetails";
import { useCan } from "../app/user";


export default function Recovery() {
    const can = useCan();
    const { city, incidents, backendOrder, refresh } = useCityData();
    const [notice, setNotice] = useState<{ ok: boolean; text: string } | null>(null);
    const [busy, setBusy] = useState(false);
    const [runPlan, setRunPlan] = useState(false);

    const queue = useMemo(() => {
        if (!city) return [];
        const items = buildRecoveryQueue(city);
        if (!backendOrder) return items;
        const rank = (x: string) => (backendOrder.indexOf(x) + 1) || 1e9;
        return items.sort((a, b) => rank(a.asset.asset_id) - rank(b.asset.asset_id));
    }, [city, backendOrder]);

    if (!city) return null;

    const state = cityState(city, incidents);
    const focus = incidents.find(i => i.open) || null;
    const stageCounts: Record<RecoveryStage, number> = { AT_RISK: 0, OUTAGE: 0, CONTAINED: 0, RECOVERED: 0, HEALTHY: 0 };
    city.assets.forEach(a => { stageCounts[stageOf(a)] += 1; });

    async function reset() {
        setBusy(true);
        setNotice(await resetSimulation());
        refresh();
        setBusy(false);
    }

    return (
        <>
            <PageTitle title="Recovery Queue" subtitle="Contain, restore and verify city services in priority order"
                right={<div className="flex gap-2">
                    {can("response:execute") && <button onClick={() => setRunPlan(true)} disabled={!queue.some(q => !q.blockedBy.length)}
                        className="flex items-center gap-2 rounded-lg bg-recovery px-3 py-2 text-sm font-semibold text-white disabled:opacity-40">
                        <PlayCircle size={15} /> Execute plan
                    </button>}
                    <button onClick={reset} disabled={busy}
                        className="flex items-center gap-2 rounded-lg border border-slate-300 bg-card px-3 py-2 text-sm font-medium text-slate-600 hover:bg-slate-50 disabled:opacity-40">
                        <RotateCcw size={15} /> Reset demo
                    </button>
                </div>} />
            {runPlan && <ExecutionDialog onClose={() => setRunPlan(false)} onDone={refresh}
                target={{ assetId: null, label: "the whole recovery plan", order: queue.map(q => ({ asset_id: q.asset.asset_id, name: q.asset.name })) }} />}
            <CityStateBanner {...state} continuity={city.continuity.continuity_score} />
            <Notice notice={notice} onClose={() => setNotice(null)} />

            <div className="grid grid-cols-1 gap-5 xl:grid-cols-3">
                <Card title="Response speed" icon={<Timer size={18} />}>
                    <div className="grid grid-cols-3 gap-3">
                        {[
                            ["MTTD", "Time to detect", average(incidents.map(i => i.timeToDetect))],
                            ["MTTC", "Time to contain", average(incidents.map(i => i.timeToContain))],
                            ["MTTR", "Time to recover", average(incidents.map(i => i.timeToRecover))],
                        ].map(([short, label, v]) => (
                            <div key={short as string} className="rounded-xl bg-slate-50 p-3 text-center">
                                <p className="text-xs font-bold tracking-wider text-recovery">{short}</p>
                                <p className="mt-1 text-2xl font-bold text-ink">{formatDuration(v as number | null)}</p>
                                <p className="text-xs text-slate-500">{label}</p>
                            </div>
                        ))}
                    </div>
                </Card>
                <Card title="Recovery pipeline" icon={<RotateCcw size={18} />} className="xl:col-span-2">
                    <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
                        {(["AT_RISK", "OUTAGE", "CONTAINED", "RECOVERED", "HEALTHY"] as RecoveryStage[]).map((s, i) => (
                            <div key={s} className="rounded-xl border border-slate-200 p-3">
                                <p className="text-xs uppercase tracking-wide text-slate-400">{i + 1}. {STAGE_STYLE[s].label}</p>
                                <p className="mt-1 text-3xl font-bold" style={{ color: STAGE_STYLE[s].dot }}>{stageCounts[s]}</p>
                            </div>
                        ))}
                    </div>
                </Card>
            </div>

            <div className="mt-5 grid grid-cols-1 gap-5 xl:grid-cols-3">
                <Card title="Recovery priority queue" icon={<Wrench size={18} />} className="xl:col-span-2"
                    right={<span className="text-xs text-slate-400">{backendOrder ? "order from backend recovery algorithm" : "ordered by criticality, blast radius and dependencies"}</span>}>
                    <RecoveryPriority items={queue} onResult={r => { setNotice(r); refresh(); }} />
                </Card>
                <Card title="Service restoration" icon={<ShieldCheck size={18} />}>
                    <div className="space-y-4">
                        {serviceRestoration(city).map(s => {
                            const c = percentColor(s.percent);
                            return (
                                <div key={s.service}>
                                    <div className="mb-1 flex justify-between text-sm">
                                        <span className="text-slate-700">{s.label}</span>
                                        <span className={`font-semibold ${c.text}`}>{s.percent}%</span>
                                    </div>
                                    <ProgressBar percent={s.percent} bar={c.bar} />
                                </div>
                            );
                        })}
                    </div>
                </Card>
            </div>

            <div className="mt-5 grid grid-cols-1 gap-5 xl:grid-cols-2">
                <Card title="Recommended actions" icon={<ListChecks size={18} />}
                    right={focus && <a href={`#/incident/${focus.incident.incident_id}`} className="flex items-center gap-2 text-sm text-recovery hover:underline">
                        <Badge className={SEVERITY_BADGE[focus.severity]}>{focus.severity}</Badge>{focus.code}</a>}>
                    {focus
                        ? <Playbook steps={buildIncidentPlaybook(city, focus.incident, assetPlace)} />
                        : <Empty text="No open incidents. Recommendations appear here as soon as an attack is detected." />}
                </Card>
                <Card title="Response timeline" icon={<Clock size={18} />}>
                    <div className="max-h-[460px] overflow-y-auto pr-1">
                        <IncidentTimeline entries={buildTimeline(city, 30)} empty="No detections yet. Run the city attack simulator to start a scenario." />
                    </div>
                </Card>
            </div>
        </>
    );
}
