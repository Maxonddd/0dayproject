import { useEffect, useMemo, useState } from "react";

import {
    Activity,
    AlertTriangle,
    CheckCircle2,
    Clock,
    HeartPulse,
    LifeBuoy,
    Lock,
    Maximize2,
    ListChecks,
    Map as MapIcon,
    RotateCcw,
    Server,
    ShieldAlert,
    ShieldCheck,
    Timer,
    X,
    Zap
} from "lucide-react";

import {
    Area,
    AreaChart,
    CartesianGrid,
    ResponsiveContainer,
    Tooltip,
    XAxis,
    YAxis
} from "recharts";

import { authFetch } from "../auth/auth";
import RecoveryCityMap from "./RecoveryCityMap";

import {
    assetPlace,
    average,
    buildIncidentPlaybook,
    buildRecoveryQueue,
    buildTimeline,
    computeIncidentMetrics,
    formatDuration,
    serviceRestoration,
    SEVERITY_ORDER,
    stageOf
} from "../recovery/recoveryModel";

import type {
    CityStatus,
    QueueItem,
    RecoveryStage,
    Severity
} from "../recovery/recoveryModel";


const SEVERITY_STYLE: Record<Severity, string> = {
    CRITICAL: "bg-red-500/20 text-red-300 border-red-500/50",
    HIGH: "bg-orange-500/20 text-orange-300 border-orange-500/50",
    MEDIUM: "bg-amber-500/20 text-amber-300 border-amber-500/50",
    LOW: "bg-slate-600/30 text-slate-300 border-slate-600"
};

const STAGE_STYLE: Record<RecoveryStage, { label: string; cls: string }> = {
    AT_RISK: { label: "Detected", cls: "bg-amber-500/15 text-amber-300" },
    OUTAGE: { label: "Service down", cls: "bg-red-500/15 text-red-300" },
    CONTAINED: { label: "Contained", cls: "bg-sky-500/15 text-sky-300" },
    RECOVERED: { label: "Recovered", cls: "bg-emerald-500/15 text-emerald-300" },
    HEALTHY: { label: "Healthy", cls: "bg-slate-600/30 text-slate-300" }
};

const PLAYBOOK_STYLE: Record<string, string> = {
    BLOCK: "bg-red-500/20 text-red-300",
    CONTAIN: "bg-sky-500/20 text-sky-300",
    REVIEW: "bg-orange-500/20 text-orange-300",
    INVESTIGATE: "bg-amber-500/20 text-amber-300",
    RESTORE: "bg-emerald-500/20 text-emerald-300",
    MONITOR: "bg-slate-600/40 text-slate-300"
};

const RECOVERY_CHECKS = [
    { key: "threat_removed", label: "Threat removed from the asset" },
    { key: "integrity_verified", label: "Integrity verified (config / firmware)" },
    { key: "health_check_passed", label: "Health check passed" },
    { key: "approved", label: "Analyst approves restoring service" }
] as const;

type CheckKey = typeof RECOVERY_CHECKS[number]["key"];


export default function RecoveryDashboard() {

    const [city, setCity] = useState<CityStatus | null>(null);
    const [connected, setConnected] = useState(false);
    const [updatedAt, setUpdatedAt] = useState<Date | null>(null);
    const [now, setNow] = useState(() => Date.now());

    const [busy, setBusy] = useState<string | null>(null);
    const [notice, setNotice] = useState<{ ok: boolean; text: string } | null>(null);
    const [recovering, setRecovering] = useState<QueueItem | null>(null);
    const [selectedAsset, setSelectedAsset] = useState<string | null>(null);
    const [selectedIncident, setSelectedIncident] = useState<string | null>(null);
    // Order from the backend RecoveryPrioritizer plug-in (role 1), when available.
    const [backendOrder, setBackendOrder] = useState<string[] | null>(null);


    // Live polling of the simulated city (same source as the city dashboard)

    useEffect(() => {

        let active = true;
        let timer: ReturnType<typeof setTimeout>;
        const controller = new AbortController();

        async function load() {
            try {
                const response = await authFetch(
                    "/api/city/simulation/status",
                    { signal: controller.signal }
                );
                if (!response.ok) throw new Error("status " + response.status);
                const data = await response.json();
                try {
                    const q = await authFetch("/api/integration/recovery-queue?mode=simulation", { signal: controller.signal });
                    if (active) setBackendOrder(q.ok ? (await q.json()).map((i: { asset_id: string }) => i.asset_id) : null);
                } catch {
                    if (active) setBackendOrder(null);
                }
                if (active) {
                    setCity(data);
                    setConnected(true);
                    setUpdatedAt(new Date());
                }
            } catch {
                if (active) setConnected(false);
            } finally {
                if (active) timer = setTimeout(load, 1000);
            }
        }

        load();

        const clock = setInterval(() => setNow(Date.now()), 1000);

        return () => {
            active = false;
            clearTimeout(timer);
            clearInterval(clock);
            controller.abort();
        };

    }, []);


    const queue = useMemo(() => {
        if (!city) return [];
        const local = buildRecoveryQueue(city);
        if (!backendOrder) return local;
        const rank = (id: string) => {
            const i = backendOrder.indexOf(id);
            return i === -1 ? Number.MAX_SAFE_INTEGER : i;
        };
        return [...local].sort((a, b) => rank(a.asset.asset_id) - rank(b.asset.asset_id));
    }, [city, backendOrder]);

    async function resetDemo() {
        setBusy("reset");
        try {
            const r = await authFetch("/api/integration/simulation/reset", { method: "POST" });
            setNotice(r.ok ? { ok: true, text: "Simulated city reset to a healthy state." } : { ok: false, text: "Reset failed (HTTP " + r.status + ")." });
            setSelectedIncident(null);
            setSelectedAsset(null);
        } finally {
            setBusy(null);
        }
    }
    const services = useMemo(() => city ? serviceRestoration(city) : [], [city]);
    const incidents = useMemo(() => city ? computeIncidentMetrics(city) : [], [city]);
    const timeline = useMemo(() => city ? buildTimeline(city) : [], [city]);

    const stageCounts = useMemo(() => {
        const counts: Record<RecoveryStage, number> = {
            AT_RISK: 0, OUTAGE: 0, CONTAINED: 0, RECOVERED: 0, HEALTHY: 0
        };
        city?.assets.forEach(a => { counts[stageOf(a)] += 1; });
        return counts;
    }, [city]);

    const severityCounts = useMemo(() => {
        const counts: Record<Severity, number> = { CRITICAL: 0, HIGH: 0, MEDIUM: 0, LOW: 0 };
        incidents
            .filter(i => i.incident.status !== "RESOLVED")
            .forEach(i => { counts[i.severity] += 1; });
        return counts;
    }, [incidents]);

    const mttd = average(incidents.map(i => i.timeToDetect));
    const mttc = average(incidents.map(i => i.timeToContain));
    const mttr = average(incidents.map(i => i.timeToRecover));

    const openIncidents = incidents.filter(i => i.incident.status !== "RESOLVED");

    const focus =
        incidents.find(i => i.incident.incident_id === selectedIncident) ||
        openIncidents[0] ||
        incidents[0] ||
        null;

    const playbook = useMemo(
        () => city && focus ? buildIncidentPlaybook(city, focus.incident, assetPlace) : [],
        [city, focus]
    );

    const chartData = (city?.continuity_history || []).map(r => ({
        time: new Date(r.timestamp).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" }),
        score: r.continuity_score,
        reason: r.reason
    }));


    // Actions (simulation engine only)

    async function contain(item: QueueItem) {
        setBusy(item.asset.asset_id);
        setNotice(null);
        try {
            const response = await authFetch(
                `/api/city/simulation/assets/${encodeURIComponent(item.asset.asset_id)}/contain`,
                {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ approved: true })
                }
            );
            const data = await response.json();
            if (!response.ok) throw new Error(data.detail || "Containment failed");
            setNotice(data.executed
                ? { ok: true, text: `${item.asset.name} contained (${data.action.replaceAll("_", " ").toLowerCase()}).` }
                : { ok: false, text: `${item.asset.name}: containment not executed (${data.action}).` });
        } catch (error) {
            setNotice({ ok: false, text: String((error as Error).message) });
        } finally {
            setBusy(null);
        }
    }

    async function recover(item: QueueItem, checks: Record<CheckKey, boolean>) {
        setBusy(item.asset.asset_id);
        setNotice(null);
        try {
            const response = await authFetch(
                `/api/city/simulation/assets/${encodeURIComponent(item.asset.asset_id)}/recover`,
                {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify(checks)
                }
            );
            const data = await response.json();
            if (!response.ok) throw new Error(data.detail || "Recovery failed");
            if (data.recovered) {
                setNotice({ ok: true, text: `${item.asset.name} restored. Continuity ${data.continuity_before.continuity_score}% → ${data.continuity_after.continuity_score}%.` });
            } else {
                const extra = data.missing_checks?.join(", ") || data.dependencies?.join(", ") || "";
                setNotice({ ok: false, text: `${item.asset.name} not recovered: ${data.reason}${extra ? ` (${extra})` : ""}.` });
            }
            setRecovering(null);
        } catch (error) {
            setNotice({ ok: false, text: String((error as Error).message) });
        } finally {
            setBusy(null);
        }
    }


    if (!city) {
        return (
            <div className="min-h-screen bg-[#090e19] p-10 text-center text-slate-400">
                {connected ? "Loading recovery status..." : "Waiting for the city simulation (is the backend running with SIMULATION_ENABLED=true?)"}
            </div>
        );
    }

    const continuity = city.continuity.continuity_score;
    const continuityColor =
        continuity >= 90 ? "text-emerald-400" : continuity >= 60 ? "text-amber-400" : "text-red-400";


    return (

        <div className="min-h-screen bg-[#090e19] p-6 text-slate-100">

            {/* Header */}

            <header className="mb-6 flex flex-wrap items-center justify-between gap-4">
                <div className="flex items-center gap-4">
                    <LifeBuoy size={40} className="text-emerald-400" />
                    <div>
                        <h1 className="text-3xl font-bold">Recovery Command Center</h1>
                        <p className="text-sm tracking-widest text-slate-400">
                            DETECT · ASSESS · CONTAIN · RECOVER
                        </p>
                    </div>
                </div>
                <div className="flex items-center gap-3 text-sm">
                    <button
                        onClick={() => document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen()}
                        className="flex items-center gap-1.5 rounded-lg border border-slate-700 px-3 py-1 text-slate-300 hover:bg-slate-800"
                        title="Presentation mode"
                    >
                        <Maximize2 size={14} /> Present
                    </button>
                    <button
                        onClick={resetDemo}
                        disabled={busy !== null}
                        className="flex items-center gap-1.5 rounded-lg border border-slate-700 px-3 py-1 text-slate-300 hover:bg-slate-800 disabled:opacity-40"
                        title="Reset the simulated city"
                    >
                        <RotateCcw size={14} /> Reset demo
                    </button>
                    <span className="rounded-full border border-purple-500/50 bg-purple-500/10 px-3 py-1 text-purple-300">
                        SIMULATION
                    </span>
                    <span className={`h-3 w-3 rounded-full ${connected ? "bg-emerald-400 animate-pulse" : "bg-red-500"}`} />
                    <span>{connected ? "LIVE" : "DISCONNECTED"}</span>
                    {updatedAt && (
                        <span className="text-slate-500">updated {updatedAt.toLocaleTimeString()}</span>
                    )}
                </div>
            </header>


            {notice && (
                <div className={`mb-5 flex items-center justify-between rounded-lg border p-3 text-sm ${
                    notice.ok ? "border-emerald-700 bg-emerald-950/40 text-emerald-300" : "border-amber-700 bg-amber-950/40 text-amber-300"
                }`}>
                    <span>{notice.text}</span>
                    <button onClick={() => setNotice(null)} className="opacity-70 hover:opacity-100"><X size={16} /></button>
                </div>
            )}


            {/* City state banner */}

            {(() => {
                const down = city.continuity.unavailable_assets.length;
                const attacked = stageCounts.AT_RISK + stageCounts.OUTAGE;
                const state = openIncidents.length === 0 && down === 0
                    ? { cls: "border-emerald-600/60 bg-emerald-950/40 text-emerald-300", title: "ALL CITY SERVICES OPERATIONAL", sub: incidents.length ? `${incidents.length} incident${incidents.length > 1 ? "s" : ""} handled · average recovery ${formatDuration(mttr)}` : "No active threats" }
                    : attacked > 0 && stageCounts.CONTAINED === 0 && (city.recovery_records || []).length === 0
                        ? { cls: "border-red-600/70 bg-red-950/50 text-red-300", title: "CITY UNDER ATTACK", sub: `${attacked} asset${attacked > 1 ? "s" : ""} affected · ${down} service${down === 1 ? "" : "s"} down · respond now` }
                        : { cls: "border-amber-600/60 bg-amber-950/40 text-amber-300", title: "RECOVERY IN PROGRESS", sub: `${stageCounts.CONTAINED} contained · ${down} service${down === 1 ? "" : "s"} still down · ${queue.length} step${queue.length === 1 ? "" : "s"} left` };
                return (
                    <section className={`mb-5 flex flex-wrap items-center justify-between gap-4 rounded-xl border px-6 py-4 ${state.cls}`}>
                        <div className="flex items-center gap-4">
                            <span className="relative flex h-4 w-4">
                                <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-current opacity-60" />
                                <span className="relative inline-flex h-4 w-4 rounded-full bg-current" />
                            </span>
                            <div>
                                <p className="text-2xl font-black tracking-wide">{state.title}</p>
                                <p className="text-sm opacity-80">{state.sub}</p>
                            </div>
                        </div>
                        <div className="text-right">
                            <p className="text-xs uppercase tracking-widest opacity-70">City continuity</p>
                            <p className={`text-4xl font-black ${continuityColor}`}>{continuity}%</p>
                        </div>
                    </section>
                );
            })()}


            {/* Map + recommendations */}

            <section className="mb-5 grid grid-cols-1 gap-5 xl:grid-cols-3">

                <Panel title="Live city map" icon={<MapIcon size={18} className="text-cyan-400" />} className="xl:col-span-2"
                    right={<span className="text-xs text-slate-500">click an asset to find it in the recovery queue</span>}>
                    <RecoveryCityMap assets={city.assets} selected={selectedAsset} onSelect={id => setSelectedAsset(id === selectedAsset ? null : id)} />
                </Panel>

                <Panel title="Recommended actions" icon={<ListChecks size={18} className="text-emerald-400" />}
                    right={focus && <span className={`rounded-full border px-2 py-0.5 text-xs font-bold ${SEVERITY_STYLE[focus.severity]}`}>{focus.severity} · {focus.incident.incident_id.slice(0, 8)}</span>}>
                    {!focus ? (
                        <Empty text="No incidents. The recommendation engine will propose a response plan as soon as an attack is detected." />
                    ) : (
                        <>
                            <p className="mb-3 text-xs text-slate-400">
                                {focus.incident.event_count} correlated events across {focus.incident.impact.affected_services.map(s => s.replace("_", " ").toLowerCase()).join(", ")}. Exposure {focus.incident.impact.exposure_percentage}% of the city.
                            </p>
                            <ol className="max-h-[560px] space-y-2.5 overflow-y-auto pr-1">
                                {playbook.map((step, i) => (
                                    <li key={i} className={`flex gap-3 rounded-lg border p-3 ${step.done ? "border-emerald-900/60 bg-emerald-950/20" : "border-slate-800 bg-[#0b1220]"}`}>
                                        <span className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-xs font-bold ${
                                            step.done ? "bg-emerald-600 text-white" : PLAYBOOK_STYLE[step.kind]
                                        }`}>
                                            {step.done ? "✓" : i + 1}
                                        </span>
                                        <div>
                                            <p className={`text-sm ${step.done ? "text-slate-400 line-through decoration-emerald-700" : "text-slate-100"}`}>{step.text}</p>
                                            {step.why && !step.done && <p className="mt-0.5 text-xs text-slate-500">{step.why}</p>}
                                        </div>
                                    </li>
                                ))}
                            </ol>
                        </>
                    )}
                </Panel>

            </section>


            {/* KPI row */}

            <section className="grid grid-cols-2 gap-4 md:grid-cols-3 xl:grid-cols-6">
                <Kpi title="City continuity" value={`${continuity}%`} color={continuityColor} icon={<Activity size={20} />} />
                <Kpi title="Services down" value={city.continuity.unavailable_assets.length} color={city.continuity.unavailable_assets.length ? "text-red-400" : "text-emerald-400"} icon={<Server size={20} />} />
                <Kpi title="Running on backup" value={city.continuity.backup_assets.length} color="text-sky-400" icon={<Zap size={20} />} />
                <Kpi title="Open incidents" value={openIncidents.length} color={openIncidents.length ? "text-orange-400" : "text-emerald-400"} icon={<ShieldAlert size={20} />} />
                <Kpi title="Assets recovered" value={(city.recovery_records || []).filter(r => r.recovered).length} color="text-emerald-400" icon={<CheckCircle2 size={20} />} />
                <Kpi title="Total events" value={city.total_events} color="text-cyan-400" icon={<HeartPulse size={20} />} />
            </section>


            {/* Speed metrics + pipeline */}

            <section className="mt-5 grid grid-cols-1 gap-5 xl:grid-cols-3">

                <Panel title="Response speed" icon={<Timer size={18} className="text-cyan-400" />}>
                    <div className="grid grid-cols-3 gap-3">
                        <Speed label="Time to detect" short="MTTD" value={formatDuration(mttd)} />
                        <Speed label="Time to contain" short="MTTC" value={formatDuration(mttc)} />
                        <Speed label="Time to recover" short="MTTR" value={formatDuration(mttr)} />
                    </div>
                    <p className="mt-3 text-xs text-slate-500">
                        Averages over {incidents.length} incident{incidents.length === 1 ? "" : "s"}. Detect is measured from the first incident event, contain from detection, recover from incident start until every affected asset is back.
                    </p>
                </Panel>

                <Panel title="Recovery pipeline (assets)" icon={<RotateCcw size={18} className="text-emerald-400" />} className="xl:col-span-2">
                    <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
                        {(["AT_RISK", "OUTAGE", "CONTAINED", "RECOVERED", "HEALTHY"] as RecoveryStage[]).map((stage, i) => (
                            <div key={stage} className="relative rounded-lg border border-slate-800 bg-[#0b1220] p-4">
                                <p className="text-xs uppercase tracking-wider text-slate-500">{i + 1}. {STAGE_STYLE[stage].label}</p>
                                <p className={`mt-2 text-3xl font-bold ${STAGE_STYLE[stage].cls.split(" ")[1]}`}>{stageCounts[stage]}</p>
                            </div>
                        ))}
                    </div>
                    <div className="mt-4 flex flex-wrap gap-2 text-xs">
                        <span className="text-slate-500">Open incidents by severity:</span>
                        {SEVERITY_ORDER.map(s => (
                            <span key={s} className={`rounded-full border px-2.5 py-0.5 font-semibold ${SEVERITY_STYLE[s]}`}>
                                {s} {severityCounts[s]}
                            </span>
                        ))}
                    </div>
                </Panel>

            </section>


            {/* Priority queue + services */}

            <section className="mt-5 grid grid-cols-1 gap-5 xl:grid-cols-3">

                <Panel title="Recovery priority queue" icon={<AlertTriangle size={18} className="text-orange-400" />} className="xl:col-span-2"
                    right={<span className="text-xs text-slate-500">{backendOrder ? "order from backend recovery algorithm" : "ordered by criticality, blast radius and dependencies"}</span>}>
                    {queue.length === 0 ? (
                        <Empty text="All city services are healthy. Nothing to recover." />
                    ) : (
                        <div className="overflow-x-auto">
                            <table className="w-full text-left text-sm">
                                <thead className="border-b border-slate-800 text-xs uppercase text-slate-500">
                                    <tr>
                                        <th className="p-2">#</th>
                                        <th className="p-2">Asset</th>
                                        <th className="p-2">Status</th>
                                        <th className="p-2">Criticality</th>
                                        <th className="p-2">Impact</th>
                                        <th className="p-2">Recommended next step</th>
                                        <th className="p-2 text-right">Action</th>
                                    </tr>
                                </thead>
                                <tbody>
                                    {queue.map((item, i) => (
                                        <tr key={item.asset.asset_id} className={`border-b border-slate-800/70 align-middle transition ${selectedAsset === item.asset.asset_id ? "bg-cyan-500/10" : ""}`}>
                                            <td className="p-2 text-lg font-bold text-slate-500">{i + 1}</td>
                                            <td className="p-2">
                                                <p className="font-semibold">{item.asset.name}</p>
                                                <p className="font-mono text-xs text-slate-500">{item.asset.asset_id} · risk {item.asset.risk_score}</p>
                                            </td>
                                            <td className="p-2">
                                                <span className={`whitespace-nowrap rounded-full px-2.5 py-1 text-xs font-semibold ${STAGE_STYLE[item.stage].cls}`}>
                                                    {STAGE_STYLE[item.stage].label}
                                                </span>
                                                {item.asset.backup_active && (
                                                    <span className="ml-1 rounded-full bg-sky-500/15 px-2 py-1 text-xs text-sky-300">backup</span>
                                                )}
                                            </td>
                                            <td className="p-2">
                                                <Dots value={item.asset.criticality} />
                                            </td>
                                            <td className="p-2 text-xs text-slate-400">
                                                {item.dependents.length
                                                    ? `${item.dependents.length} dependent${item.dependents.length > 1 ? "s" : ""}`
                                                    : "no dependents"}
                                            </td>
                                            <td className="p-2 text-xs">
                                                <span className={item.blockedBy.length ? "text-slate-500" : "text-slate-200"}>
                                                    {item.blockedBy.length > 0 && <Lock size={12} className="mr-1 inline" />}
                                                    {item.nextStep}
                                                </span>
                                            </td>
                                            <td className="p-2 text-right">
                                                <div className="flex justify-end gap-2">
                                                    {item.canContain && (
                                                        <button
                                                            disabled={busy !== null}
                                                            onClick={() => contain(item)}
                                                            className="rounded-md border border-sky-600 px-3 py-1.5 text-xs font-semibold text-sky-300 hover:bg-sky-900/30 disabled:opacity-40"
                                                        >
                                                            Contain
                                                        </button>
                                                    )}
                                                    {item.canRecover && (
                                                        <button
                                                            disabled={busy !== null || item.blockedBy.length > 0}
                                                            onClick={() => setRecovering(item)}
                                                            className="rounded-md border border-emerald-600 px-3 py-1.5 text-xs font-semibold text-emerald-300 hover:bg-emerald-900/30 disabled:opacity-40"
                                                        >
                                                            Recover
                                                        </button>
                                                    )}
                                                </div>
                                            </td>
                                        </tr>
                                    ))}
                                </tbody>
                            </table>
                        </div>
                    )}
                </Panel>

                <Panel title="Service restoration" icon={<ShieldCheck size={18} className="text-emerald-400" />}>
                    <div className="space-y-4">
                        {services.map(s => (
                            <div key={s.service}>
                                <div className="mb-1 flex justify-between text-sm">
                                    <span>{s.label}</span>
                                    <span className="text-slate-400">
                                        {s.available}/{s.total} up{s.onBackup ? ` · ${s.onBackup} on backup` : ""}
                                    </span>
                                </div>
                                <div className="h-2.5 overflow-hidden rounded-full bg-slate-800">
                                    <div
                                        className={`h-full rounded-full transition-all duration-700 ${
                                            s.percent >= 90 ? "bg-emerald-500" : s.percent >= 50 ? "bg-amber-500" : "bg-red-500"
                                        }`}
                                        style={{ width: `${s.percent}%` }}
                                    />
                                </div>
                                <p className="mt-0.5 text-right text-xs text-slate-500">{s.percent}%</p>
                            </div>
                        ))}
                    </div>
                </Panel>

            </section>


            {/* Continuity chart + incidents */}

            <section className="mt-5 grid grid-cols-1 gap-5 xl:grid-cols-3">

                <Panel title="City continuity over time" icon={<Activity size={18} className="text-cyan-400" />} className="xl:col-span-2">
                    <div className="h-56">
                        <ResponsiveContainer width="100%" height="100%">
                            <AreaChart data={chartData} margin={{ top: 5, right: 10, left: -20, bottom: 0 }}>
                                <defs>
                                    <linearGradient id="contFill" x1="0" y1="0" x2="0" y2="1">
                                        <stop offset="0%" stopColor="#22d3ee" stopOpacity={0.35} />
                                        <stop offset="100%" stopColor="#22d3ee" stopOpacity={0} />
                                    </linearGradient>
                                </defs>
                                <CartesianGrid stroke="#1e293b" vertical={false} />
                                <XAxis dataKey="time" stroke="#64748b" fontSize={11} minTickGap={30} />
                                <YAxis domain={[0, 100]} stroke="#64748b" fontSize={11} unit="%" />
                                <Tooltip
                                    contentStyle={{ background: "#0f172a", border: "1px solid #334155", borderRadius: 8, fontSize: 12 }}
                                    formatter={(v) => [`${v}%`, "Continuity"]}
                                    labelFormatter={(label, payload) => `${label} · ${payload?.[0]?.payload?.reason ?? ""}`}
                                />
                                <Area type="stepAfter" dataKey="score" stroke="#22d3ee" strokeWidth={2} fill="url(#contFill)" isAnimationActive={false} />
                            </AreaChart>
                        </ResponsiveContainer>
                    </div>
                </Panel>

                <Panel title="Incidents" icon={<ShieldAlert size={18} className="text-red-400" />}>
                    {incidents.length === 0 ? (
                        <Empty text="No correlated incidents yet." />
                    ) : (
                        <div className="max-h-56 space-y-3 overflow-y-auto pr-1">
                            {incidents.map(m => (
                                <div key={m.incident.incident_id} onClick={() => setSelectedIncident(m.incident.incident_id)} className={`cursor-pointer rounded-lg border bg-[#0b1220] p-3 hover:border-slate-600 ${focus?.incident.incident_id === m.incident.incident_id ? "border-cyan-700" : "border-slate-800"}`}>
                                    <div className="flex items-center justify-between gap-2">
                                        <span className={`rounded-full border px-2 py-0.5 text-xs font-bold ${SEVERITY_STYLE[m.severity]}`}>{m.severity}</span>
                                        <span className="text-xs text-slate-400">{(m.incident.status || "").replaceAll("_", " ")}</span>
                                    </div>
                                    <p className="mt-2 font-mono text-xs text-slate-500">{m.incident.incident_id.slice(0, 8)} · {m.incident.event_count} events · {m.incident.impact.affected_services.join(", ")}</p>
                                    <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-slate-800">
                                        <div className="h-full rounded-full bg-emerald-500 transition-all duration-700" style={{ width: `${m.progress}%` }} />
                                    </div>
                                    <div className="mt-1 flex justify-between text-xs text-slate-500">
                                        <span>{m.progress}% restored</span>
                                        <span>
                                            {m.recoveredAt
                                                ? `recovered in ${formatDuration(m.timeToRecover)}`
                                                : `open ${formatDuration((now - m.startedAt) / 1000)}`}
                                        </span>
                                    </div>
                                </div>
                            ))}
                        </div>
                    )}
                </Panel>

            </section>


            {/* Timeline */}

            <section className="mt-5">
                <Panel title="Response timeline" icon={<Clock size={18} className="text-slate-300" />}>
                    {timeline.length === 0 ? (
                        <Empty text="No detections or response actions yet. Run the city attack simulator to start a scenario." />
                    ) : (
                        <ol className="relative ml-2 border-l border-slate-800">
                            {timeline.map((t, i) => (
                                <li key={i} className="mb-3 ml-5">
                                    <span className={`absolute -left-[7px] mt-1.5 h-3 w-3 rounded-full ${
                                        t.kind === "DETECT" ? "bg-amber-400" : t.kind === "CONTAIN" ? "bg-sky-400" : t.kind === "RECOVER" ? "bg-emerald-400" : "bg-slate-500"
                                    }`} />
                                    <div className="flex flex-wrap items-baseline gap-x-3">
                                        <span className="font-mono text-xs text-slate-500">{new Date(t.time).toLocaleTimeString()}</span>
                                        <span className="text-sm font-semibold">{t.title}</span>
                                        <span className="font-mono text-xs text-cyan-400">{t.assetId}</span>
                                        <span className="text-xs text-slate-400">{t.detail}</span>
                                    </div>
                                </li>
                            ))}
                        </ol>
                    )}
                </Panel>
            </section>


            {recovering && (
                <RecoveryDialog
                    item={recovering}
                    busy={busy !== null}
                    onCancel={() => setRecovering(null)}
                    onConfirm={checks => recover(recovering, checks)}
                />
            )}

        </div>
    );
}


function RecoveryDialog({ item, busy, onCancel, onConfirm }: {
    item: QueueItem;
    busy: boolean;
    onCancel: () => void;
    onConfirm: (checks: Record<CheckKey, boolean>) => void;
}) {
    const [checks, setChecks] = useState<Record<CheckKey, boolean>>({
        threat_removed: false,
        integrity_verified: false,
        health_check_passed: false,
        approved: false
    });
    const allChecked = Object.values(checks).every(Boolean);

    return (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
            <div className="w-full max-w-md rounded-xl border border-slate-700 bg-[#111827] p-6 shadow-2xl">
                <div className="mb-4 flex items-center justify-between">
                    <h3 className="text-lg font-bold">Verified recovery</h3>
                    <button onClick={onCancel} className="text-slate-400 hover:text-white"><X size={18} /></button>
                </div>
                <p className="mb-4 text-sm text-slate-400">
                    Restore <span className="font-semibold text-slate-200">{item.asset.name}</span> ({item.asset.asset_id}) to normal operation. All checks are required before the service comes back.
                </p>
                <div className="space-y-2">
                    {RECOVERY_CHECKS.map(c => (
                        <label key={c.key} className="flex cursor-pointer items-center gap-3 rounded-lg border border-slate-800 p-3 hover:bg-slate-800/50">
                            <input
                                type="checkbox"
                                checked={checks[c.key]}
                                onChange={e => setChecks({ ...checks, [c.key]: e.target.checked })}
                                className="h-4 w-4 accent-emerald-500"
                            />
                            <span className="text-sm">{c.label}</span>
                        </label>
                    ))}
                </div>
                <div className="mt-5 flex justify-end gap-2">
                    <button onClick={onCancel} className="rounded-lg border border-slate-700 px-4 py-2 text-sm hover:bg-slate-800">Cancel</button>
                    <button
                        disabled={!allChecked || busy}
                        onClick={() => onConfirm(checks)}
                        className="rounded-lg bg-emerald-600 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-500 disabled:opacity-40"
                    >
                        {busy ? "Restoring..." : "Restore service"}
                    </button>
                </div>
            </div>
        </div>
    );
}


function Panel({ title, icon, right, className = "", children }: {
    title: string;
    icon?: React.ReactNode;
    right?: React.ReactNode;
    className?: string;
    children: React.ReactNode;
}) {
    return (
        <div className={`rounded-xl border border-slate-800 bg-[#111827] p-5 ${className}`}>
            <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
                <h2 className="flex items-center gap-2 font-semibold">{icon}{title}</h2>
                {right}
            </div>
            {children}
        </div>
    );
}

function Kpi({ title, value, icon, color }: {
    title: string;
    value: string | number;
    icon: React.ReactNode;
    color: string;
}) {
    return (
        <div className="rounded-xl border border-slate-800 bg-[#111827] p-4">
            <div className="flex items-center justify-between text-slate-400">
                <span className="text-xs">{title}</span>
                <span className={color}>{icon}</span>
            </div>
            <p className={`mt-3 text-3xl font-bold ${color}`}>{value}</p>
        </div>
    );
}

function Speed({ label, short, value }: { label: string; short: string; value: string }) {
    return (
        <div className="rounded-lg border border-slate-800 bg-[#0b1220] p-3 text-center">
            <p className="text-xs font-bold tracking-wider text-cyan-400">{short}</p>
            <p className="mt-1 text-2xl font-bold">{value}</p>
            <p className="text-xs text-slate-500">{label}</p>
        </div>
    );
}

function Dots({ value }: { value: number }) {
    return (
        <div className="flex gap-1" title={`Criticality ${value}/5`}>
            {[1, 2, 3, 4, 5].map(n => (
                <span key={n} className={`h-2 w-2 rounded-full ${n <= value ? "bg-orange-400" : "bg-slate-700"}`} />
            ))}
        </div>
    );
}

function Empty({ text }: { text: string }) {
    return <p className="py-6 text-center text-sm text-slate-500">{text}</p>;
}
