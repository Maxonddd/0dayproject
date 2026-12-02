import { useEffect, useState } from "react";
import {
    Activity,
    ArrowDownToLine,
    ArrowUpFromLine,
    History,
    ListOrdered,
    MapPin,
    ShieldAlert,
    Wrench,
    X
} from "lucide-react";

import { getExecutionPlan } from "../app/actions";
import type { ExecutionStep } from "../app/actions";
import { SEVERITY_BADGE, serviceLabel, STAGE_STYLE } from "../app/incidents";
import RecoveryExecution from "./RecoveryExecution";
import MaintenanceControl from "./MaintenanceControl";
import { Badge, ProgressBar } from "./ui";
import {
    assetPlace,
    dependentsOf,
    isAvailable,
    severityOf,
    stageOf
} from "../recovery/recoveryModel";
import type { CityAsset, CityEvent, CityStatus } from "../recovery/recoveryModel";


// Everything about one city system, in one place.
// Opens as a side panel when a system is clicked on the map.


const CRITERIA = [
    { key: "safety", label: "Public safety", bar: "bg-critical" },
    { key: "essential_needs", label: "Essential needs", bar: "bg-recovery" },
    { key: "disruption", label: "Service disruption", bar: "bg-warning" },
    { key: "population", label: "Population affected", bar: "bg-violet-500" },
    { key: "dependencies", label: "Systems depending on it", bar: "bg-healthy" },
];

const pretty = (s: string) =>
    s.toLowerCase().replaceAll("_", " ").replace(/^\w/, c => c.toUpperCase());

const time = (s: string) => new Date(s).toLocaleTimeString();

const list = (ids: string[]) =>
    ids.length <= 1
        ? ids.join("")
        : `${ids.slice(0, -1).join(", ")} and ${ids[ids.length - 1]}`;


export default function AssetDetailPanel({
    city,
    assetId,
    onSelect,
    onClose
}: {
    city: CityStatus;
    assetId: string;
    onSelect: (assetId: string) => void;
    onClose: () => void;
}) {

    const asset = city.assets.find(a => a.asset_id === assetId);

    // Close on Escape
    useEffect(() => {
        const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
        window.addEventListener("keydown", onKey);
        return () => window.removeEventListener("keydown", onKey);
    }, [onClose]);

    if (!asset) return null;

    return (
        <div className="fixed inset-0 z-50 flex justify-end">

            {/* Backdrop */}
            <button
                aria-label="Close"
                onClick={onClose}
                className="absolute inset-0 bg-slate-900/40"
            />

            <aside
                role="dialog"
                aria-label={`${asset.name} details`}
                className="relative flex h-full w-full max-w-2xl flex-col overflow-y-auto bg-page shadow-2xl"
            >
                <PanelBody
                    key={asset.asset_id}
                    city={city}
                    asset={asset}
                    onSelect={onSelect}
                    onClose={onClose}
                />
            </aside>
        </div>
    );
}


function PanelBody({
    city,
    asset,
    onSelect,
    onClose
}: {
    city: CityStatus;
    asset: CityAsset;
    onSelect: (assetId: string) => void;
    onClose: () => void;
}) {

    const index = new Map(city.assets.map(a => [a.asset_id, a]));
    const stage = stageOf(asset);
    const style = STAGE_STYLE[stage];
    const available = isAvailable(asset.asset_id, index);

    const downDeps = asset.dependencies.filter(d => !isAvailable(d, index));
    const directDependents = city.assets.filter(a => a.dependencies.includes(asset.asset_id));
    const allDependents = dependentsOf(asset.asset_id, city.assets);

    const events: (CityEvent & { incident_id?: string | null })[] = city.incidents
        .flatMap(i => i.events.map(e => ({ ...e, incident_id: e.incident_id ?? i.incident_id })))
        .filter(e => e.asset_id === asset.asset_id)
        .sort((a, b) => new Date(b.timestamp).getTime() - new Date(a.timestamp).getTime());

    const actions = (city.action_history || [])
        .filter(a => a.asset_id === asset.asset_id)
        .slice()
        .reverse();

    const priority = city.recovery_priorities?.find(p => p.asset_id === asset.asset_id);
    const plan = city.recovery_plan;
    const planStep = plan?.steps.find(s => s.asset_id === asset.asset_id);
    const restoredBy = plan?.steps.find(s => s.also_restores.includes(asset.asset_id));

    // Recovery execution preview (only meaningful when it needs recovery)
    const needsRecovery =
        asset.isolated ||
        asset.operational_status === "OFFLINE" ||
        asset.operational_status === "BACKUP_MODE";
    const stateKey = `${asset.operational_status}|${asset.isolated}|${asset.backup_active}`;
    const [execution, setExecution] = useState<ExecutionStep[]>([]);

    useEffect(() => {
        if (!needsRecovery) return;
        let active = true;
        getExecutionPlan(asset.asset_id)
            .then(steps => { if (active) setExecution(steps); })
            .catch(() => { if (active) setExecution([]); });
        return () => { active = false; };
    }, [asset.asset_id, stateKey, needsRecovery]);

    const summary = buildSummary({
        asset, stage, available, downDeps,
        events, planStep, restoredBy,
        totalSteps: plan?.steps.length ?? 0,
        dependentCount: allDependents.length
    });

    return (
        <>
            {/* ---------- Header ---------- */}
            <header className="sticky top-0 z-10 border-b border-slate-200 bg-card px-6 py-5">
                <div className="flex items-start justify-between gap-4">
                    <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-2">
                            <h2 className="text-2xl font-bold text-ink">{asset.name}</h2>
                            <Badge className={style.cls}>{style.label}</Badge>
                        </div>
                        <p className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-slate-500">
                            <span className="font-mono">{asset.asset_id}</span>
                            <span>·</span>
                            <span>{serviceLabel(asset.asset_type)}</span>
                            <span>·</span>
                            <span className="flex items-center gap-1"><MapPin size={14} />{assetPlace(asset.asset_id)}</span>
                        </p>
                    </div>
                    <button
                        onClick={onClose}
                        aria-label="Close"
                        className="rounded-lg p-2 text-slate-400 hover:bg-slate-100 hover:text-ink"
                    >
                        <X size={20} />
                    </button>
                </div>

                {/* Plain-language summary */}
                <div className={`mt-4 rounded-xl px-4 py-3 text-sm leading-relaxed ${style.cls}`}>
                    {summary.map((line, i) => <p key={i}>{line}</p>)}
                </div>
                <MaintenanceControl assetId={asset.asset_id} />
            </header>

            <div className="space-y-5 px-6 py-5">

                {/* ---------- Key facts ---------- */}
                <Section title="At a glance" icon={<Activity size={17} />}>
                    <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
                        <Fact label="Working for residents" value={available ? "Yes" : "No"}
                            tone={available ? "text-healthy" : "text-critical"} />
                        <Fact label="Cyber risk" value={
                            <span className="flex items-center gap-2">
                                {asset.risk_score}
                                <Badge className={SEVERITY_BADGE[severityOf(asset.risk_score)]}>
                                    {severityOf(asset.risk_score)}
                                </Badge>
                            </span>
                        } />
                        <Fact label="Importance" value={`${asset.criticality} / 5`} />
                        <Fact label="Service state" value={pretty(asset.operational_status)}
                            tone={asset.operational_status === "OFFLINE" ? "text-critical" : undefined} />
                        <Fact label="Security state" value={pretty(asset.security_status)} />
                        <Fact label="Isolated from network" value={asset.isolated ? "Yes" : "No"}
                            tone={asset.isolated ? "text-recovery" : undefined} />
                        <Fact label="Backup" value={
                            asset.backup_active ? "Running on backup"
                                : asset.backup_available ? "Available, not in use"
                                    : "No backup"
                        } tone={asset.backup_active ? "text-recovery" : undefined} />
                        {asset.last_updated && (
                            <Fact label="Last change" value={time(asset.last_updated)} />
                        )}
                    </div>
                </Section>

                {/* ---------- Connections ---------- */}
                <Section title="Connections" icon={<ArrowUpFromLine size={17} />}>
                    <div className="grid gap-4 sm:grid-cols-2">
                        <div>
                            <p className="mb-2 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-slate-400">
                                <ArrowDownToLine size={13} /> Needs these to work
                            </p>
                            {asset.dependencies.length === 0
                                ? <p className="text-sm text-slate-400">Nothing. It works on its own.</p>
                                : asset.dependencies.map(id => (
                                    <AssetChip key={id} asset={index.get(id)} id={id}
                                        up={isAvailable(id, index)} onSelect={onSelect} />
                                ))}
                        </div>
                        <div>
                            <p className="mb-2 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-slate-400">
                                <ArrowUpFromLine size={13} /> Stops these if it fails
                            </p>
                            {directDependents.length === 0
                                ? <p className="text-sm text-slate-400">No other system depends on it.</p>
                                : directDependents.map(a => (
                                    <AssetChip key={a.asset_id} asset={a} id={a.asset_id}
                                        up={isAvailable(a.asset_id, index)} onSelect={onSelect} />
                                ))}
                            {allDependents.length > directDependents.length && (
                                <p className="mt-1 text-xs text-slate-400">
                                    + {allDependents.length - directDependents.length} more further down the chain
                                    ({allDependents.filter(id => !directDependents.some(d => d.asset_id === id)).join(", ")})
                                </p>
                            )}
                        </div>
                    </div>
                </Section>

                {/* ---------- Recovery ---------- */}
                <Section title="Recovery" icon={<ListOrdered size={17} />}>
                    {!priority && !planStep && !restoredBy ? (
                        <p className="text-sm text-slate-400">
                            Nothing to recover. This system is working normally.
                        </p>
                    ) : (
                        <div className="space-y-4">

                            {planStep && (
                                <div className="rounded-xl border border-blue-200 bg-blue-50 p-4">
                                    <p className="text-sm font-bold text-recovery">
                                        Step {planStep.step} of {plan?.steps.length} in the recovery plan
                                    </p>
                                    <p className="mt-1 text-sm text-ink">{planStep.action}</p>
                                    <div className="mt-2 flex flex-wrap gap-x-5 gap-y-1 text-xs text-slate-500">
                                        {planStep.after.length > 0 && <span>Do this after: {planStep.after.join(", ")}</span>}
                                        {planStep.also_restores.length > 0 && (
                                            <span className="text-healthy">Also brings back: {planStep.also_restores.join(", ")}</span>
                                        )}
                                        <span className="font-semibold text-healthy">
                                            City continuity +{planStep.continuity_gain.toFixed(1)} pts → {planStep.continuity_after}%
                                        </span>
                                    </div>
                                </div>
                            )}

                            {!planStep && restoredBy && (
                                <div className="rounded-xl border border-green-200 bg-green-50 p-4 text-sm">
                                    <p className="font-bold text-healthy">Comes back on its own</p>
                                    <p className="mt-1 text-ink">
                                        No action needed on this system. It starts working again once{" "}
                                        <button onClick={() => onSelect(restoredBy.asset_id)} className="font-semibold text-recovery hover:underline">
                                            {restoredBy.name}
                                        </button>{" "}
                                        is restored (step {restoredBy.step}).
                                    </p>
                                </div>
                            )}

                            {priority && (
                                <div>
                                    <div className="mb-2 flex items-baseline justify-between">
                                        <p className="text-sm font-semibold text-ink">
                                            Priority #{priority.recovery_rank}
                                            <span className="ml-2 font-normal text-slate-400">
                                                of {city.recovery_priorities?.length} affected systems
                                            </span>
                                        </p>
                                        <p className="text-sm text-slate-500">
                                            Score <span className="text-lg font-bold text-ink">{priority.recovery_priority_score}</span> / 100
                                        </p>
                                    </div>
                                    <p className="mb-3 text-xs text-slate-400">Why it got this score:</p>
                                    <div className="space-y-2">
                                        {CRITERIA.map(c => {
                                            const pts = priority.breakdown[c.key] ?? 0;
                                            const rating = priority.criteria[c.key] ?? 0;
                                            return (
                                                <div key={c.key} className="grid grid-cols-[10rem_1fr_3.5rem] items-center gap-3 text-sm">
                                                    <span className="text-slate-600">{c.label}</span>
                                                    <ProgressBar percent={rating * 20} bar={c.bar} />
                                                    <span className="text-right text-xs text-slate-500">+{pts} pts</span>
                                                </div>
                                            );
                                        })}
                                    </div>
                                </div>
                            )}

                            {needsRecovery && execution.length > 0 && (
                                <div>
                                    <p className="mb-2 flex items-center gap-1.5 text-sm font-semibold text-ink">
                                        <Wrench size={15} /> What recovery will do
                                    </p>
                                    <RecoveryExecution steps={execution} />
                                </div>
                            )}
                        </div>
                    )}
                </Section>

                {/* ---------- Security events ---------- */}
                <Section title={`Security events (${events.length})`} icon={<ShieldAlert size={17} />}>
                    {events.length === 0 ? (
                        <p className="text-sm text-slate-400">No suspicious activity recorded on this system.</p>
                    ) : (
                        <Table head={["Time", "What happened", "Severity", "From", "Details"]}>
                            {events.map(e => (
                                <tr key={e.event_id} className="border-b border-slate-100 align-top">
                                    <td className="whitespace-nowrap p-2 text-slate-500">{time(e.timestamp)}</td>
                                    <td className="p-2 font-medium text-ink">{pretty(e.event_type)}</td>
                                    <td className="p-2">
                                        <Badge className={SEVERITY_BADGE[severityOf(e.risk_score)]}>
                                            {severityOf(e.risk_score)} · {e.risk_score}
                                        </Badge>
                                    </td>
                                    <td className="whitespace-nowrap p-2 font-mono text-xs text-slate-500">{e.source_ip || "—"}</td>
                                    <td className="p-2 text-xs text-slate-500">{e.details || "—"}</td>
                                </tr>
                            ))}
                        </Table>
                    )}
                </Section>

                {/* ---------- Response history ---------- */}
                <Section title={`Response history (${actions.length})`} icon={<History size={17} />}>
                    {actions.length === 0 ? (
                        <p className="text-sm text-slate-400">No containment or recovery actions taken yet.</p>
                    ) : (
                        <Table head={["Time", "Action", "Result", "City continuity", "Note"]}>
                            {actions.map((a, i) => {
                                const delta = a.continuity_after - a.continuity_before;
                                return (
                                    <tr key={`${a.timestamp}-${i}`} className="border-b border-slate-100 align-top">
                                        <td className="whitespace-nowrap p-2 text-slate-500">{time(a.timestamp)}</td>
                                        <td className="p-2 font-medium text-ink">
                                            {a.action === "CONTAIN" ? "Contained" : a.action === "RECOVER" ? "Recovered" : pretty(a.action)}
                                        </td>
                                        <td className={`p-2 font-semibold ${a.success ? "text-healthy" : "text-critical"}`}>
                                            {a.success ? "Done" : "Not done"}
                                        </td>
                                        <td className="whitespace-nowrap p-2 text-xs">
                                            {a.continuity_before}% → {a.continuity_after}%
                                            {delta !== 0 && (
                                                <span className={`ml-1 font-semibold ${delta > 0 ? "text-healthy" : "text-critical"}`}>
                                                    ({delta > 0 ? "+" : ""}{delta.toFixed(1)})
                                                </span>
                                            )}
                                        </td>
                                        <td className="p-2 text-xs text-slate-500">{a.reason || "—"}</td>
                                    </tr>
                                );
                            })}
                        </Table>
                    )}
                </Section>
            </div>
        </>
    );
}


// ---------- plain-language summary ----------

function buildSummary({
    asset, stage, available, downDeps, events,
    planStep, restoredBy, totalSteps, dependentCount
}: {
    asset: CityAsset;
    stage: string;
    available: boolean;
    downDeps: string[];
    events: CityEvent[];
    planStep?: { step: number };
    restoredBy?: { name: string; step: number };
    totalSteps: number;
    dependentCount: number;
}): string[] {

    const lines: string[] = [];
    const name = asset.name;

    if (stage === "CONTAINED") {
        lines.push(asset.backup_active
            ? `${name} has been cut off from the network to stop the attack. Residents are served by the backup system in the meantime.`
            : `${name} has been cut off from the network to stop the attack. The service is off until it is recovered.`);
    } else if (stage === "OUTAGE") {
        lines.push(`${name} is down and not serving residents.`);
    } else if (stage === "AT_RISK") {
        lines.push(`${name} is under attack (risk ${asset.risk_score}) but is still running.`);
    } else if (!available && downDeps.length) {
        lines.push(`${name} itself is fine, but it is not working because ${list(downDeps)} ${downDeps.length > 1 ? "are" : "is"} down.`);
    } else if (stage === "RECOVERED") {
        lines.push(`${name} was restored after the attack and is working normally.`);
    } else {
        lines.push(`${name} is working normally.`);
    }

    const last = events[0];
    if (last && stage !== "HEALTHY") {
        lines.push(`Last alert: ${pretty(last.event_type).toLowerCase()} at ${time(last.timestamp)}.`);
    }

    if (planStep) {
        lines.push(`It is step ${planStep.step} of ${totalSteps} in the recovery plan.`);
    } else if (restoredBy) {
        lines.push(`It will come back by itself once ${restoredBy.name} is restored.`);
    }

    if (dependentCount > 0 && stage !== "HEALTHY" && stage !== "RECOVERED") {
        lines.push(`${dependentCount} other system${dependentCount > 1 ? "s" : ""} rely on it.`);
    }

    return lines;
}


// ---------- small building blocks ----------

function Section({ title, icon, children }: {
    title: string;
    icon: React.ReactNode;
    children: React.ReactNode;
}) {
    return (
        <section className="rounded-2xl border border-slate-200 bg-card p-5 shadow-sm">
            <h3 className="mb-4 flex items-center gap-2 font-bold text-ink">
                <span className="text-recovery">{icon}</span>{title}
            </h3>
            {children}
        </section>
    );
}

function Fact({ label, value, tone }: {
    label: string;
    value: React.ReactNode;
    tone?: string;
}) {
    return (
        <div className="rounded-xl bg-slate-50 px-3 py-2.5">
            <p className="text-xs text-slate-400">{label}</p>
            <div className={`mt-0.5 text-sm font-semibold ${tone ?? "text-ink"}`}>{value}</div>
        </div>
    );
}

function AssetChip({ asset, id, up, onSelect }: {
    asset?: CityAsset;
    id: string;
    up: boolean;
    onSelect: (assetId: string) => void;
}) {
    return (
        <button
            onClick={() => onSelect(id)}
            className="mb-1.5 flex w-full items-center justify-between gap-3 rounded-lg border border-slate-200 px-3 py-2 text-left text-sm hover:border-recovery hover:bg-blue-50"
        >
            <span className="min-w-0">
                <span className="font-semibold text-ink">{asset?.name ?? id}</span>
                <span className="ml-2 font-mono text-xs text-slate-400">{id}</span>
            </span>
            <span className={`shrink-0 text-xs font-semibold ${up ? "text-healthy" : "text-critical"}`}>
                {up ? "Working" : "Down"}
            </span>
        </button>
    );
}

function Table({ head, children }: { head: string[]; children: React.ReactNode }) {
    return (
        <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
                <thead className="border-b border-slate-200 text-xs uppercase tracking-wide text-slate-400">
                    <tr>{head.map(h => <th key={h} className="p-2 font-semibold">{h}</th>)}</tr>
                </thead>
                <tbody>{children}</tbody>
            </table>
        </div>
    );
}
