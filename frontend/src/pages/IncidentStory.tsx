import { useState } from "react";
import {
    AlertTriangle, ArrowRight, Ban, BookOpenText, CheckCircle2, Crosshair, Globe, HeartPulse,
    KeyRound, Network, PlayCircle, Radar, Route as RouteIcon, Server, ShieldAlert, ShieldCheck, Timer, Wrench,
} from "lucide-react";

import { containAsset } from "../app/actions";
import { hrefFor, useCityData } from "../app/cityData";
import { useIntegration } from "../app/useIntegration";
import CloseIncidentDialog from "../components/CloseIncidentDialog";
import ControlLoop from "../components/ControlLoop";
import VerificationCard from "../components/VerificationCard";
import { useCan } from "../app/user";
import ExecutionDialog from "../components/ExecutionDialog";
import type { ExecutionTarget } from "../components/ExecutionDialog";
import { Badge, Card, Empty, Notice, PageTitle } from "../components/ui";
import { formatDuration } from "../recovery/recoveryModel";


interface Hop { from: string; from_external: boolean; to: string; time: string; technique: string; rule: string | null; mitre: string | null; lateral: boolean; c2?: boolean }
interface KillChainStep { time: string; asset_id: string; event_type: string; risk_score: number; rule: string | null; title: string; mitre: string | null; evidence: string | null; phase: string; source_ip: string | null }
interface Story {
    incident_id: string;
    status: string;
    closure?: { label: string; note: string } | null;
    verdict: { type: "ATTACK" | "FAULT"; confidence: string; reasons: string[] };
    source: { attacker_ips: string[]; c2_ips: string[]; entry_asset: string | null; entry_asset_name: string | null; entry_technique: string | null; accounts_used: string[] };
    affected: { asset_id: string; name: string; type: string | null; peak_risk: number; phases: string[]; status: string | null; isolated: boolean }[];
    at_risk: { asset_id: string; name: string }[];
    attack_path: Hop[];
    kill_chain: KillChainStep[];
    isolate: { asset_id: string; name: string; action: string; needed: boolean; done: boolean; reason: string }[];
    block: { ip: string; why: string }[];
    restore: { asset_id: string; name: string; rank: number | null; blocked_by: string[]; done: boolean; safety: string[]; steps: string[] }[];
    stage: "DETECT" | "ASSESS" | "CONTAIN" | "RECOVER";
    times: Record<"started" | "detected" | "assessed" | "contained" | "recovered", string | null>;
    metrics: Record<"time_to_detect" | "time_to_assess" | "time_to_contain" | "time_to_recover", number | null>;
}
interface Stories { metrics: { mttd: number | null; mttc: number | null; mttr: number | null }; stories: Story[] }

const STAGES = [
    { key: "DETECT", label: "Detect", icon: Radar, time: "detected" },
    { key: "ASSESS", label: "Assess", icon: Crosshair, time: "assessed" },
    { key: "CONTAIN", label: "Contain", icon: ShieldAlert, time: "contained" },
    { key: "RECOVER", label: "Recover", icon: HeartPulse, time: "recovered" },
] as const;

const PHASE_COLOR: Record<string, string> = {
    "Reconnaissance": "bg-slate-100 text-slate-600",
    "Initial access": "bg-amber-50 text-warning",
    "Execution": "bg-orange-50 text-high",
    "Persistence": "bg-orange-50 text-high",
    "Command and control": "bg-red-50 text-critical",
    "Discovery": "bg-amber-50 text-warning",
    "Lateral movement": "bg-red-50 text-critical",
    "Impact": "bg-red-50 text-critical",
    "Fault": "bg-slate-100 text-slate-600",
};

const clock = (iso: string | null) => iso ? new Date(iso).toLocaleTimeString() : "—";
const dur = (s: number | null) => s === null ? "—" : formatDuration(s);


// Incident story: the challenge questions answered for one incident,
// the Detect -> Assess -> Contain -> Recover stages and the success metrics.
export default function IncidentStory({ id }: { id?: string }) {
    const { incidents, city, refresh } = useCityData();
    const { data, error } = useIntegration<[Stories]>(["incident-stories?mode=simulation"]);
    const [target, setTarget] = useState<ExecutionTarget | null>(null);
    const [notice, setNotice] = useState<{ ok: boolean; text: string } | null>(null);
    const [busy, setBusy] = useState<string | null>(null);
    const [closing, setClosing] = useState(false);

    const stories = data?.[0].stories ?? [];
    const avg = data?.[0].metrics;
    const view = (incidentId: string) => incidents.find(i => i.incident.incident_id === incidentId);
    const ordered = [...stories].sort((a, b) =>
        Number(b.status !== "RESOLVED" && b.status !== "FALSE_POSITIVE") - Number(a.status !== "RESOLVED" && a.status !== "FALSE_POSITIVE")
        || Number(b.verdict.type === "ATTACK") - Number(a.verdict.type === "ATTACK")
        || (b.times.detected || "").localeCompare(a.times.detected || ""));
    const story = stories.find(s => s.incident_id === id || view(s.incident_id)?.code === id) ?? ordered[0];
    const assetName = (a: string) => city?.assets.find(x => x.asset_id === a)?.name || a;
    const can = useCan();
    const verification = story && city?.verifications?.find(v => v.incident_id === story.incident_id);

    async function contain(assetId: string) {
        setBusy(assetId);
        setNotice(await containAsset(assetId, assetName(assetId)));
        refresh();
        setBusy(null);
    }

    return (
        <>
            <PageTitle title="Incident Story" subtitle="Attack or fault, where it came from, how it moved, what to isolate and how to restore safely"
                right={story && (
                    <div className="flex gap-2">
                        <a href={hrefFor({ page: "incident", id: story.incident_id })}
                            className="rounded-lg border border-slate-300 bg-card px-3 py-2 text-sm font-medium text-slate-600 hover:bg-slate-50">Technical details</a>
                        {view(story.incident_id)?.open && can("incident:close") && (
                            <button onClick={() => setClosing(true)}
                                className="rounded-lg border border-slate-300 bg-card px-3 py-2 text-sm font-medium text-slate-600 hover:bg-slate-50">Close incident</button>
                        )}
                    </div>
                )} />
            {error && <div className="mb-4 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-warning">{error}</div>}
            <Notice notice={notice} onClose={() => setNotice(null)} />

            {stories.length > 1 && (
                <div className="mb-4 flex flex-wrap gap-2">
                    {ordered.map(s => {
                        const v = view(s.incident_id);
                        const active = s.incident_id === story?.incident_id;
                        return (
                            <a key={s.incident_id} href={hrefFor({ page: "story", id: s.incident_id })}
                                className={`flex items-center gap-2 rounded-xl border px-3 py-2 text-sm ${active ? "border-recovery bg-blue-50 text-ink" : "border-slate-200 bg-card text-slate-600 hover:bg-slate-50"}`}>
                                <span className={`h-2 w-2 rounded-full ${s.verdict.type === "ATTACK" ? "bg-critical" : "bg-slate-400"}`} />
                                <span className="font-semibold">{v?.code || s.incident_id.slice(0, 8)}</span>
                                <span className="hidden max-w-[220px] truncate sm:inline">{v?.title}</span>
                            </a>
                        );
                    })}
                </div>
            )}

            {!story ? (
                <Card><Empty text="No incidents yet. Run the log-driven attack (python simulator/city_log_attack.py) to see the full story." /></Card>
            ) : (
                <>
                {view(story.incident_id) && (
                    <div className="mb-5 space-y-5">
                        <Card>
                            <ControlLoop incident={view(story.incident_id)!.incident} verification={verification} tasks={city?.tasks ?? []} />
                        </Card>
                        {verification && (
                            <VerificationCard verification={verification} tasks={city?.tasks ?? []}
                                primaryAsset={[...story.affected].sort((a, b) => b.peak_risk - a.peak_risk)[0]?.asset_id ?? story.affected[0]?.asset_id}
                                onChanged={n => { setNotice(n); refresh(); }} />
                        )}
                    </div>
                )}
                <StoryView story={story} code={view(story.incident_id)?.code} title={view(story.incident_id)?.title}
                    canAct={can("response:execute")} verified={verification ? verification.can_act : true}
                    avg={avg} assetName={assetName} busy={busy} onContain={contain}
                    onRestore={(assetId) => setTarget(assetId
                        ? { assetId, label: assetName(assetId) }
                        : { assetId: null, label: "the whole recovery plan", order: story.restore.map(r => ({ asset_id: r.asset_id, name: r.name })) })} />
                </>
            )}

            {target && <ExecutionDialog target={target} onClose={() => setTarget(null)} onDone={refresh} />}
            {closing && story && view(story.incident_id) && (
                <CloseIncidentDialog incident={view(story.incident_id)!} onClose={() => setClosing(false)}
                    onDone={r => { setNotice(r); refresh(); }} />
            )}
        </>
    );
}


function StoryView({ story, code, title, avg, assetName, busy, onContain, onRestore, canAct, verified }: {
    story: Story;
    canAct: boolean;
    verified: boolean;
    code?: string;
    title?: string;
    avg?: Stories["metrics"];
    assetName: (a: string) => string;
    busy: string | null;
    onContain: (assetId: string) => void;
    onRestore: (assetId: string | null) => void;
}) {
    const attack = story.verdict.type === "ATTACK";
    const stageIndex = STAGES.findIndex(s => s.key === story.stage);
    const closed = story.status === "RESOLVED" || story.status === "FALSE_POSITIVE";
    const lateral = story.attack_path.filter(h => h.lateral);

    return (
        <>
            {/* verdict banner */}
            <div className={`mb-5 flex flex-wrap items-center gap-4 rounded-2xl border px-5 py-4 ${attack ? "border-red-200 bg-red-50" : "border-slate-200 bg-card"}`}>
                {attack ? <ShieldAlert size={36} className="text-critical" /> : <Wrench size={36} className="text-slate-500" />}
                <div className="min-w-0 flex-1">
                    <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{code} · {title}</p>
                    <p className={`text-2xl font-extrabold ${attack ? "text-critical" : "text-ink"}`}>
                        {attack ? "Cyber attack" : "Technical fault, not an attack"}
                        <span className="ml-3 align-middle text-sm font-semibold text-slate-500">{story.verdict.confidence} confidence</span>
                    </p>
                </div>
                {closed && <Badge className="bg-green-50 text-healthy">{story.closure?.label || "Recovered"}</Badge>}
            </div>

            {/* stage bar */}
            <div className="mb-5 grid grid-cols-2 gap-2 md:grid-cols-4">
                {STAGES.map((s, i) => {
                    const done = i <= stageIndex;
                    const current = i === stageIndex && !(closed || story.times.recovered);
                    const t = story.times[s.time];
                    return (
                        <div key={s.key} className={`relative rounded-2xl border p-4 ${current ? "border-recovery bg-blue-50 ring-2 ring-recovery/40" : done ? "border-green-200 bg-card" : "border-slate-200 bg-card opacity-60"}`}>
                            <div className="flex items-center gap-2">
                                <s.icon size={20} className={current ? "text-recovery" : done ? "text-healthy" : "text-slate-400"} />
                                <p className="text-lg font-bold text-ink">{s.label}</p>
                                {done && !current && <CheckCircle2 size={16} className="ml-auto text-healthy" />}
                                {current && <span className="ml-auto rounded-full bg-recovery px-2 py-0.5 text-[10px] font-bold uppercase text-white">now</span>}
                            </div>
                            <p className="mt-1 font-mono text-xs text-slate-500">{t ? clock(t) : done ? "skipped" : "pending"}</p>
                        </div>
                    );
                })}
            </div>

            {/* success metrics timeline */}
            <Card title="Success metrics" icon={<Timer size={18} />}
                right={avg && <span className="text-xs text-slate-400">all incidents: MTTD <b className="text-ink">{dur(avg.mttd)}</b> · MTTC <b className="text-ink">{dur(avg.mttc)}</b> · MTTR <b className="text-ink">{dur(avg.mttr)}</b></span>}>
                <div className="flex flex-wrap items-stretch gap-2">
                    {[
                        { label: attack ? "First malicious log line" : "Fault started", value: clock(story.times.started), sub: "" },
                        { label: "Detected after", value: dur(story.metrics.time_to_detect), sub: clock(story.times.detected) },
                        { label: "Assessed after", value: dur(story.metrics.time_to_assess), sub: clock(story.times.assessed) },
                        { label: "Contained after", value: dur(story.metrics.time_to_contain), sub: clock(story.times.contained) },
                        { label: "Recovered after", value: dur(story.metrics.time_to_recover), sub: clock(story.times.recovered) },
                    ].map((m, i) => (
                        <div key={m.label} className="flex items-center gap-2">
                            {i > 0 && <ArrowRight size={16} className="text-slate-300" />}
                            <div className="min-w-[130px] rounded-xl border border-slate-200 px-4 py-3">
                                <p className="text-xs text-slate-500">{m.label}</p>
                                <p className="text-2xl font-bold text-ink">{m.value}</p>
                                {m.sub && <p className="font-mono text-[11px] text-slate-400">{m.sub}</p>}
                            </div>
                        </div>
                    ))}
                </div>
            </Card>

            <div className="mt-5 grid grid-cols-1 gap-5 xl:grid-cols-2">
                {/* 1. attack or fault */}
                <Card title="1. Attack or fault?" icon={<AlertTriangle size={18} />}>
                    <ul className="space-y-2">
                        {story.verdict.reasons.map(r => (
                            <li key={r} className="flex gap-2 text-sm text-slate-600"><CheckCircle2 size={16} className={`mt-0.5 shrink-0 ${attack ? "text-critical" : "text-slate-400"}`} />{r}</li>
                        ))}
                    </ul>
                </Card>

                {/* 2. source */}
                <Card title="2. Where did it come from?" icon={<Globe size={18} />}>
                    {attack ? (
                        <div className="space-y-3 text-sm">
                            <Row label="Attacker">{story.source.attacker_ips.length ? story.source.attacker_ips.map(ip => <Badge key={ip} className="mr-1 bg-red-50 font-mono text-critical">{ip}</Badge>) : "internal"}</Row>
                            {story.source.c2_ips.length > 0 && <Row label="Command & control">{story.source.c2_ips.map(ip => <Badge key={ip} className="mr-1 bg-red-50 font-mono text-critical">{ip}</Badge>)}</Row>}
                            <Row label="Entry point"><span className="font-semibold text-ink">{story.source.entry_asset_name}</span> <span className="font-mono text-xs text-slate-400">{story.source.entry_asset}</span></Row>
                            <Row label="How">{story.source.entry_technique}</Row>
                            {story.source.accounts_used.length > 0 && <Row label="Accounts used">{story.source.accounts_used.map(u => <Badge key={u} className="mr-1 bg-amber-50 text-warning">{u}</Badge>)}</Row>}
                        </div>
                    ) : (
                        <p className="text-sm text-slate-600">No external source. It started on <span className="font-semibold text-ink">{story.source.entry_asset_name}</span>: {story.source.entry_technique}</p>
                    )}
                </Card>

                {/* 3. affected */}
                <Card title="3. Which assets are affected?" icon={<Server size={18} />}>
                    <div className="space-y-2">
                        {story.affected.map(a => (
                            <div key={a.asset_id} className="flex flex-wrap items-center gap-2 rounded-xl border border-slate-200 px-3 py-2">
                                <span className="font-semibold text-ink">{a.name}</span>
                                <span className="font-mono text-xs text-slate-400">{a.asset_id}</span>
                                <span className="ml-auto flex flex-wrap gap-1">{a.phases.map(p => <Badge key={p} className={PHASE_COLOR[p] || "bg-slate-100 text-slate-600"}>{p}</Badge>)}</span>
                                <span className="w-16 text-right font-mono text-xs font-semibold text-ink">risk {a.peak_risk}</span>
                            </div>
                        ))}
                    </div>
                    {story.at_risk.length > 0 && (
                        <p className="mt-3 text-xs text-slate-500">At risk through dependencies: {story.at_risk.map(a => a.name).join(", ")}</p>
                    )}
                </Card>

                {/* 4. lateral movement */}
                <Card title="4. How did it move? (attack path)" icon={<RouteIcon size={18} />}
                    right={attack && <span className="text-xs text-slate-400">{lateral.length} lateral hop{lateral.length === 1 ? "" : "s"}</span>}>
                    {story.attack_path.length === 0 ? <Empty text={attack ? "No movement between systems seen." : "A fault does not move between systems."} /> : (
                        <AttackPath hops={story.attack_path} assetName={assetName} />
                    )}
                </Card>

                {/* 5. isolate */}
                <Card title="5. What to isolate?" icon={<Ban size={18} />}>
                    {!attack && !story.isolate.some(i => i.needed) ? (
                        <p className="text-sm text-slate-600">Nothing. It is an equipment fault: fix or replace the device, no isolation needed.</p>
                    ) : (
                        <>
                            {story.block.length > 0 && (
                                <div className="mb-3 rounded-xl bg-red-50 px-3 py-2 text-sm text-critical">
                                    Block at the city firewall: {story.block.map(b => <span key={b.ip} className="mr-2 font-mono font-semibold">{b.ip} <span className="font-sans font-normal">({b.why})</span></span>)}
                                </div>
                            )}
                            {story.source.accounts_used.length > 0 && (
                                <p className="mb-3 flex items-center gap-2 text-sm text-slate-600"><KeyRound size={15} className="text-warning" /> Disable and reset: {story.source.accounts_used.join(", ")}</p>
                            )}
                            <div className="space-y-2">
                                {story.isolate.map(i => (
                                    <div key={i.asset_id} className="flex flex-wrap items-center gap-2 rounded-xl border border-slate-200 px-3 py-2 text-sm">
                                        <span className="font-semibold text-ink">{i.name}</span>
                                        <span className="text-xs text-slate-500">{i.action.replaceAll("_", " ").toLowerCase()}</span>
                                        <span className="ml-auto">
                                            {i.done ? <Badge className="bg-green-50 text-healthy">done</Badge>
                                                : i.needed && !canAct ? <Badge className="bg-slate-100 text-slate-500">commander isolates</Badge>
                                                : i.needed && !verified ? <Badge className="bg-amber-50 text-warning">verify first</Badge>
                                                : i.needed ? (
                                                    <button onClick={() => onContain(i.asset_id)} disabled={busy !== null}
                                                        className="rounded-lg bg-high px-3 py-1 text-xs font-semibold text-white disabled:opacity-40">
                                                        {busy === i.asset_id ? "..." : "Contain"}
                                                    </button>
                                                ) : <Badge className="bg-slate-100 text-slate-500">monitor</Badge>}
                                        </span>
                                    </div>
                                ))}
                            </div>
                        </>
                    )}
                </Card>

                {/* 6. restore */}
                <Card title="6. How to restore safely?" icon={<ShieldCheck size={18} />}
                    right={!closed && canAct && (
                        <button onClick={() => onRestore(null)} className="flex items-center gap-1.5 rounded-lg bg-recovery px-3 py-1.5 text-xs font-semibold text-white">
                            <PlayCircle size={14} /> Execute plan
                        </button>
                    )}>
                    <ol className="space-y-2">
                        {story.restore.map((r, i) => (
                            <li key={r.asset_id} className="rounded-xl border border-slate-200 p-3">
                                <div className="flex flex-wrap items-center gap-2">
                                    <span className={`flex h-6 w-6 items-center justify-center rounded-full text-xs font-bold text-white ${r.done ? "bg-healthy" : "bg-recovery"}`}>{i + 1}</span>
                                    <span className="font-semibold text-ink">{r.name}</span>
                                    {r.blocked_by.length > 0 && <Badge className="bg-amber-50 text-warning">after {r.blocked_by.join(", ")}</Badge>}
                                    <span className="ml-auto">
                                        {r.done ? <Badge className="bg-green-50 text-healthy">restored</Badge> : !canAct ? null : (
                                            <button onClick={() => onRestore(r.asset_id)} disabled={r.blocked_by.length > 0}
                                                className="rounded-lg border border-recovery px-3 py-1 text-xs font-semibold text-recovery disabled:opacity-40">Execute</button>
                                        )}
                                    </span>
                                </div>
                                <ul className="mt-2 space-y-1 pl-8 text-xs text-slate-600">
                                    {r.safety.map(s => <li key={s} className="list-disc">{s}</li>)}
                                </ul>
                                {r.steps.length > 0 && !r.done && <p className="mt-1 pl-8 text-[11px] text-slate-400">then: {r.steps.join(" → ")}</p>}
                            </li>
                        ))}
                    </ol>
                </Card>
            </div>

            {/* kill chain */}
            <Card className="mt-5" title="What happened, step by step" icon={<BookOpenText size={18} />}>
                <ol className="relative ml-2 border-l-2 border-slate-200">
                    {story.kill_chain.map((e, i) => (
                        <li key={i} className="mb-3 ml-5">
                            <span className={`absolute -left-[7px] mt-1.5 h-3 w-3 rounded-full ring-4 ring-card ${e.risk_score >= 70 ? "bg-critical" : e.risk_score >= 30 ? "bg-warning" : "bg-slate-400"}`} />
                            <div className="flex flex-wrap items-baseline gap-x-2">
                                <span className="font-mono text-xs text-slate-400">{clock(e.time)}</span>
                                <Badge className={PHASE_COLOR[e.phase] || "bg-slate-100 text-slate-600"}>{e.phase}</Badge>
                                <span className="text-sm font-semibold text-ink">{e.title}</span>
                            </div>
                            <p className="text-xs text-slate-500">
                                <span className="font-mono text-recovery">{e.asset_id}</span>
                                {e.rule && <> · {e.rule}</>}
                                {e.mitre && <> · MITRE {e.mitre}</>}
                                {" "}· risk {e.risk_score}
                            </p>
                        </li>
                    ))}
                </ol>
            </Card>
        </>
    );
}


function Row({ label, children }: { label: string; children: React.ReactNode }) {
    return (
        <div className="flex flex-wrap gap-x-3">
            <span className="w-36 shrink-0 text-xs uppercase tracking-wide text-slate-400">{label}</span>
            <span className="min-w-0 flex-1 text-slate-600">{children}</span>
        </div>
    );
}


// Columns by hop depth: internet -> entry -> reached from entry -> ...
function AttackPath({ hops, assetName }: { hops: Hop[]; assetName: (a: string) => string }) {
    const depth = new Map<string, number>();
    const roots = hops.filter(h => h.from_external).map(h => h.from);
    roots.forEach(r => depth.set(r, 0));
    for (let pass = 0; pass < 6; pass++) {
        for (const h of hops) {
            if (h.c2) continue;
            const d = depth.get(h.from);
            if (d !== undefined && (depth.get(h.to) ?? 99) > d + 1) depth.set(h.to, d + 1);
        }
    }
    hops.forEach(h => { if (!h.c2 && !depth.has(h.from)) depth.set(h.from, 0); if (!h.c2 && !depth.has(h.to)) depth.set(h.to, (depth.get(h.from) ?? 0) + 1); });
    const columns: string[][] = [];
    depth.forEach((d, node) => { (columns[d] ||= []).push(node); });
    const via = (node: string) => hops.find(h => h.to === node && !h.c2);
    const c2 = hops.filter(h => h.c2);

    return (
        <div>
            <div className="flex items-center gap-2 overflow-x-auto pb-1">
                {columns.map((col, i) => (
                    <div key={i} className="flex items-center gap-2">
                        {i > 0 && <ArrowRight size={18} className="text-critical" />}
                        <div className="flex flex-col gap-2">
                            {col.map(node => {
                                const external = hops.some(h => h.from === node && h.from_external);
                                const hop = via(node);
                                return (
                                    <div key={node} title={hop?.technique}
                                        className={`rounded-xl border px-3 py-2 ${external ? "border-red-300 bg-red-50" : "border-slate-200 bg-card"}`}>
                                        <p className="flex items-center gap-1.5 text-sm font-semibold text-ink">
                                            {external ? <Globe size={14} className="text-critical" /> : <Network size={14} className="text-recovery" />}
                                            {external ? node : assetName(node)}
                                        </p>
                                        <p className="font-mono text-[11px] text-slate-400">{external ? "internet" : node}</p>
                                        {hop && <p className="mt-0.5 max-w-[170px] truncate text-[11px] text-slate-500">{hop.lateral ? "lateral: " : ""}{hop.technique}</p>}
                                    </div>
                                );
                            })}
                        </div>
                    </div>
                ))}
            </div>
            {c2.length > 0 && (
                <p className="mt-3 text-xs text-critical">Calls home: {c2.map(h => `${assetName(h.from)} → ${h.to}`).join(", ")}</p>
            )}
        </div>
    );
}
