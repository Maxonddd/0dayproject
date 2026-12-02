
import { useEffect, useRef, useState } from "react";
import {
    ShieldCheck,
    ShieldAlert,
    CheckCircle,
    Clock,
    Server,
    Activity,
    AlertTriangle
} from "lucide-react";

import { authFetch } from "../auth/auth";

interface ServiceStatus {
    primary_healthy: boolean;
    backup_healthy: boolean;
}

interface StepResult {
    success?: boolean;
    checks?: Record<string, unknown>;
    service_status?: ServiceStatus;
    reason?: string;
    error?: string;
    timestamp?: string;
}

interface ResponseStep {
    step: number;
    action: string;
    status: string;
    description?: string;
    result?: StepResult;
}

interface ResponsePlan {
    plan_id: string;
    incident_id: string;
    asset_id: string;
    source: string;
    status: string;
    risk_score: number;
    approved_by?: string;
    approved_at?: string;
    closed_by?: string;
    closed_at?: string;
    blocked_reason?: string;
    steps: ResponseStep[];
}

interface Incident {
    incident_id: string;
    events: {
        asset_id: string;
        risk_score: number;
    }[];
}

const API = "/api/response-plans";

const MANAGED_ASSETS = [
    "IT-001",
    "CAM-001",
    "CAM-002",
    "IOT-002"
];

const labels = [
    "Activate Backup & Isolate",
    "Verify Containment",
    "Verify Simulation Completion",
    "Recover Primary Service",
    "Verify System Health"
];

const buttonStyle =
    "rounded-lg border border-cyan-700 " +
    "bg-cyan-950/40 px-5 py-3 font-bold " +
    "text-cyan-400 hover:bg-cyan-900/40 " +
    "disabled:opacity-40 disabled:cursor-not-allowed";

async function request<T>(
    url: string,
    options: RequestInit = {}
): Promise<T> {

    const response = await authFetch(url, options);

    if (!response.ok) {

        const data = await response.json().catch(() => null);

        throw new Error(
            typeof data?.detail === "string"
                ? data.detail
                : `Request failed (${response.status})`
        );
    }

    return response.json() as Promise<T>;
}

function formatStatus(status: string) {
    return status.replaceAll("_", " ");
}

function statusColor(status: string) {

    if (["VERIFIED", "CLOSED"].includes(status))
        return "text-emerald-400";

    if (["FAILED", "BLOCKED"].includes(status))
        return "text-red-400";

    if (["QUEUED", "RUNNING"].includes(status))
        return "text-cyan-400";

    return "text-yellow-400";
}

function ServiceCard({
    name,
    healthy
}: {
    name: string;
    healthy?: boolean;
}) {

    return (
        <div className="rounded-xl border border-slate-700 bg-[#090e19] p-4">
            <Server className={
                healthy === true
                    ? "text-emerald-400"
                    : "text-slate-400"
            } />

            <p className="mt-3 text-sm text-slate-400">
                {name}
            </p>

            <p className={`mt-1 text-xl font-bold ${
                healthy === true
                    ? "text-emerald-400"
                    : "text-slate-400"
            }`}>
                {healthy === undefined
                    ? "Unknown"
                    : healthy
                        ? "Healthy"
                        : "Not healthy"}
            </p>
        </div>
    );
}

export default function ResponsePlanCenter() {

    const [plans, setPlans] = useState<ResponsePlan[]>([]);
    const [incidents, setIncidents] = useState<Incident[]>([]);
    const [incidentId, setIncidentId] = useState("");
    const [assetId, setAssetId] = useState("IT-001");
    const [selectedId, setSelectedId] = useState("");

    const [source, setSource] =
        useState<"REAL" | "SIMULATION">("SIMULATION");

    const [busy, setBusy] = useState(false);
    const [connected, setConnected] = useState(false);
    const [feedReady, setFeedReady] = useState(false);
    const [error, setError] = useState("");
    const [feedError, setFeedError] = useState("");
    const [actionError, setActionError] = useState("");

    const mutation = useRef(false);

    useEffect(() => {

        let active = true;

        const controller = new AbortController();

        let timer: ReturnType<typeof setTimeout>;

        async function refresh() {

            try {

                if (!mutation.current) {

                    const data = await request<ResponsePlan[]>(
                        `${API}/`,
                        { signal: controller.signal }
                    );

                    if (active && !mutation.current) {

                        setPlans(data);
                        setConnected(true);
                        setError("");
                    }
                }

            } catch (err) {

                if (active) {

                    setConnected(false);
                    setError(
                        err instanceof Error
                            ? err.message
                            : "Response service unavailable"
                    );
                }

            } finally {

                if (active)
                    timer = setTimeout(refresh, 1000);
            }
        }

        refresh();

        return () => {

            active = false;
            clearTimeout(timer);
            controller.abort();
        };

    }, []);

    useEffect(() => {

        let active = true;

        const controller = new AbortController();

        let timer: ReturnType<typeof setTimeout>;

        setIncidents([]);
        setIncidentId("");
        setFeedReady(false);
        setFeedError("");

        async function refreshIncidents() {

            try {

                const url = source === "SIMULATION"
                    ? "/api/city/simulation/status"
                    : "/api/city/status";

                const data = await request<{
                    incidents: Incident[];
                }>(url, {
                    signal: controller.signal
                });

                if (active) {

                    setIncidents(
                        data.incidents.filter(incident =>
                            incident.events.some(event =>
                                MANAGED_ASSETS.includes(event.asset_id) &&
                                event.risk_score >= 65
                            )
                        )
                    );

                    setFeedReady(true);
                    setFeedError("");
                }

            } catch (err) {

                if (active) {

                    setFeedReady(false);

                    setFeedError(
                        err instanceof Error
                            ? err.message
                            : "Incident feed unavailable"
                    );
                }

            } finally {

                if (active)
                    timer = setTimeout(refreshIncidents, 2000);
            }
        }

        refreshIncidents();

        return () => {

            active = false;
            clearTimeout(timer);
            controller.abort();
        };

    }, [source]);

    const plan = plans.find(
        item => item.plan_id === selectedId
    ) ?? plans.find(
        item => !["CLOSED", "FAILED", "CANCELLED"].includes(
            item.status
        )
    ) ?? plans[0];

    const verified = plan?.steps.filter(
        step => step.status === "VERIFIED"
    ).length ?? 0;

    const lastResult = plan
        ? [...plan.steps].reverse().find(
            step => step.result?.service_status
        )?.result
        : undefined;

    const service = lastResult?.service_status;

    const activePlan = plans.some(
        item => item.asset_id === assetId &&
            !["CLOSED", "FAILED", "CANCELLED"].includes(
                item.status
            )
    );

    const eligibleIncidents = incidents.filter(
        incident => incident.events.some(
            event => event.asset_id === assetId &&
                event.risk_score >= 65
        )
    );

    async function execute(
        operation: () => Promise<ResponsePlan>
    ) {

        if (mutation.current) return;

        mutation.current = true;

        setBusy(true);
        setActionError("");

        try {

            const result = await operation();

            setPlans(previous => [
                result,
                ...previous.filter(
                    item => item.plan_id !== result.plan_id
                )
            ]);

            setSelectedId(result.plan_id);

        } catch (err) {

            setActionError(
                err instanceof Error
                    ? err.message
                    : "Operation failed"
            );

        } finally {

            mutation.current = false;
            setBusy(false);
        }
    }

    function generatePlan() {

        if (!incidentId || !feedReady ||
            activePlan ||
            !eligibleIncidents.some(
                item => item.incident_id === incidentId
            )
        ) return;

        void execute(() => request<ResponsePlan>(
            `${API}/generate`,
            {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    incident_id: incidentId,
                    asset_id: assetId
                })
            }
        ));
    }

    function approveAndStart() {

        if (!plan) return;

        if (!window.confirm(
            `Approve and execute ${plan.source} response plan for ${plan.asset_id}?`
        )) return;

        const id = encodeURIComponent(plan.plan_id);

        void execute(async () => {

            if (plan.status === "AWAITING_APPROVAL") {

                const approved = await request<ResponsePlan>(
                    `${API}/${id}/approve`,
                    { method: "POST" }
                );

                setPlans(previous => previous.map(
                    item => item.plan_id === approved.plan_id
                        ? approved
                        : item
                ));
            }

            return request<ResponsePlan>(
                `${API}/${id}/start`,
                { method: "POST" }
            );
        });
    }

    function closePlan() {

        if (!plan) return;

        if (!window.confirm(
            "Approve final closure using the recorded lab evidence?"
        )) return;

        void execute(() => request<ResponsePlan>(
            `${API}/${encodeURIComponent(plan.plan_id)}/close`,
            { method: "POST" }
        ));
    }

    return (

        <section className="mt-8 rounded-xl border border-slate-800 bg-[#111827] p-6">

            <div className="mb-5 flex flex-wrap items-center justify-between gap-4">

                <div className="flex items-center gap-3">

                    <ShieldCheck
                        size={32}
                        className="text-cyan-400"
                    />

                    <div>
                        <h2 className="text-xl font-bold">
                            Automated Incident Response
                        </h2>

                        <p className="text-sm text-slate-400">
                            Human-approved multi-asset orchestration
                        </p>
                    </div>
                </div>

                <span className={
                    connected
                        ? "text-emerald-400"
                        : "text-red-400"
                }>
                    {connected
                        ? "● RESPONSE API ONLINE"
                        : "● RESPONSE API OFFLINE"}
                </span>

            </div>

            {(error || actionError) && (

                <div className="mb-4 rounded-lg border border-red-800 bg-red-950/30 p-4 text-red-400">
                    {error || actionError}
                </div>
            )}

            <div className="mb-6 rounded-xl border border-slate-700 bg-[#090e19] p-4">

                <h3 className="mb-3 font-bold">
                    Create Response Plan
                </h3>

                <div className="flex flex-wrap gap-3">

                    {(["SIMULATION", "REAL"] as const).map(mode => (

                        <button
                            key={mode}
                            disabled={busy}
                            onClick={() => {
                                if (source === mode) return;
                                setFeedReady(false);
                                setIncidentId("");
                                setIncidents([]);
                                setSource(mode);
                            }}
                            className={`rounded-lg border px-4 py-2 ${
                                source === mode
                                    ? "border-cyan-500 text-cyan-400"
                                    : "border-slate-700 text-slate-400"
                            }`}
                        >
                            {mode}
                        </button>
                    ))}

                </div>

                <p className="mt-3 text-xs text-slate-400">
                    Simulation evidence is valid only for the lab.
                    Real incidents stop after verified containment pending remediation.
                </p>

                {feedError && (
                    <p className="mt-3 text-sm text-yellow-400">
                        Incident feed: {feedError}
                    </p>
                )}

                <div className="mt-4 flex flex-wrap gap-3">

                    <select
                        value={assetId}
                        disabled={busy}
                        onChange={event => {
                            setAssetId(event.target.value);
                            setIncidentId("");
                        }}
                        className="rounded-lg border border-slate-700 bg-[#111827] p-3 text-sm"
                    >
                        {MANAGED_ASSETS.map(asset => (
                            <option key={asset} value={asset}>
                                {asset}
                            </option>
                        ))}
                    </select>

                    <select
                        value={incidentId}
                        disabled={!feedReady || busy}
                        onChange={event =>
                            setIncidentId(event.target.value)
                        }
                        className="min-w-0 flex-1 rounded-lg border border-slate-700 bg-[#111827] p-3 text-sm"
                    >

                        <option value="">
                            Select eligible incident
                        </option>

                        {eligibleIncidents.map(incident => (

                            <option
                                key={incident.incident_id}
                                value={incident.incident_id}
                            >
                                {incident.incident_id}
                            </option>
                        ))}

                    </select>

                    <button
                        className={buttonStyle}
                        disabled={
                            busy ||
                            !connected ||
                            !feedReady ||
                            !incidentId ||
                            activePlan ||
                            !eligibleIncidents.some(
                                item => item.incident_id === incidentId
                            )
                        }
                        onClick={generatePlan}
                    >
                        Generate Plan
                    </button>

                </div>

                {activePlan && (
                    <p className="mt-3 text-xs text-yellow-400">
                        {assetId} already has an active response plan.
                    </p>
                )}

            </div>

            {plans.length > 0 && (

                <select
                    value={plan?.plan_id ?? ""}
                    onChange={event =>
                        setSelectedId(event.target.value)
                    }
                    disabled={busy}
                    className="mb-5 w-full rounded-lg border border-slate-700 bg-[#090e19] p-3 text-sm"
                >

                    {plans.map(item => (

                        <option
                            key={item.plan_id}
                            value={item.plan_id}
                        >
                            {item.asset_id} | {item.source} | {item.status} | {item.incident_id}
                        </option>
                    ))}

                </select>
            )}

            {!plan && (

                <div className="rounded-xl border border-slate-800 p-8 text-center text-slate-400">

                    <Activity
                        size={36}
                        className="mx-auto mb-3 text-cyan-400"
                    />

                    No response plans available.

                </div>
            )}

            {plan && (

                <article className="rounded-xl border border-slate-700 bg-[#090e19] p-5">

                    <div className="flex flex-wrap items-center justify-between gap-3">

                        <div>

                            <p className="text-xs text-slate-400">
                                {plan.source} · {plan.asset_id}
                            </p>

                            <h3 className={`mt-2 text-2xl font-bold ${statusColor(plan.status)}`}>
                                {formatStatus(plan.status)}
                            </h3>

                            <p className="mt-2 break-all text-xs text-slate-400">
                                Incident: {plan.incident_id}
                            </p>

                        </div>

                        <div className="text-right">

                            <p className="text-xs text-slate-400">
                                Risk score
                            </p>

                            <p className="text-3xl font-bold text-red-400">
                                {plan.risk_score}/100
                            </p>

                        </div>

                    </div>

                    <div className="mt-6 flex justify-between text-sm">

                        <span className="text-slate-400">
                            Verified execution steps
                        </span>

                        <span className="font-bold text-cyan-400">
                            {verified}/5
                        </span>

                    </div>

                    <div className="mt-2 h-2 overflow-hidden rounded-full bg-slate-800">

                        <div
                            className="h-full bg-emerald-400 transition-all"
                            style={{
                                width: `${verified * 20}%`
                            }}
                        />

                    </div>

                    <p className="mb-2 mt-6 text-xs text-slate-400">
                        Last recorded service state — not live health
                    </p>

                    <div className="grid grid-cols-2 gap-4">

                        <ServiceCard
                            name="Primary Service"
                            healthy={service?.primary_healthy}
                        />

                        <ServiceCard
                            name="Backup Service"
                            healthy={service?.backup_healthy}
                        />

                    </div>

                    {lastResult?.timestamp && (

                        <p className="mt-2 text-xs text-slate-500">
                            Recorded: {new Date(
                                lastResult.timestamp
                            ).toLocaleString()}
                        </p>
                    )}

                    <h4 className="mb-5 mt-8 text-lg font-bold">
                        Response Timeline
                    </h4>

                    <div className="space-y-3">

                        <div className="flex items-center gap-3 rounded-lg border border-slate-800 p-4">

                            {plan.approved_by
                                ? <CheckCircle className="text-emerald-400" />
                                : <Clock className="text-yellow-400" />}

                            <div>

                                <p className="font-bold">
                                    Initial SOC Approval
                                </p>

                                <p className="text-xs text-slate-400">
                                    {plan.approved_by ?? "Pending"}
                                    {plan.approved_at &&
                                        ` · ${new Date(
                                            plan.approved_at
                                        ).toLocaleString()}`
                                    }
                                </p>

                            </div>

                        </div>

                        {plan.steps.map(step => (

                            <div
                                key={step.step}
                                className="rounded-lg border border-slate-800 bg-[#111827] p-4"
                            >

                                <div className="flex items-center gap-3">

                                    {step.status === "VERIFIED"
                                        ? <CheckCircle className="text-emerald-400" />
                                        : step.status === "FAILED"
                                            ? <ShieldAlert className="text-red-400" />
                                            : <Clock className="text-slate-400" />
                                    }

                                    <div className="flex-1">

                                        <p className="font-bold">
                                            {step.step}. {
                plan.source === "REAL" && step.step === 3
                    ? "Independent Threat Verification Required"
                    : labels[step.step - 1] ?? step.action
            }
                                        </p>

                                        <p className={`text-xs ${statusColor(step.status)}`}>
                                            {formatStatus(step.status)}
                                        </p>

                                    </div>

                                </div>

                                {step.result && (

                                    <details className="mt-3 border-t border-slate-800 pt-3">

                                        <summary className="cursor-pointer text-sm text-cyan-400">
                                            Execution evidence
                                        </summary>

                                        {Object.entries(
                                            step.result.checks ?? {}
                                        ).map(([key, value]) => (

                                            <div
                                                key={key}
                                                className="mt-2 flex justify-between gap-3 text-xs"
                                            >

                                                <span className="text-slate-400">
                                                    {formatStatus(key)}
                                                </span>

                                                <span className="text-slate-200">
                                                    {String(value)}
                                                </span>

                                            </div>
                                        ))}

                                        <pre className="mt-3 overflow-auto whitespace-pre-wrap break-all text-xs text-slate-400">
                                            {JSON.stringify(
                                                step.result,
                                                null,
                                                2
                                            )}
                                        </pre>

                                    </details>
                                )}

                            </div>
                        ))}

                        <div className="flex items-center gap-3 rounded-lg border border-slate-800 p-4">

                            {plan.status === "CLOSED"
                                ? <CheckCircle className="text-emerald-400" />
                                : <Clock className="text-yellow-400" />}

                            <div>

                                <p className="font-bold">
                                    Final SOC Closure
                                </p>

                                <p className="text-xs text-slate-400">
                                    {plan.closed_by ?? "Pending"}
                                    {plan.closed_at &&
                                        ` · ${new Date(
                                            plan.closed_at
                                        ).toLocaleString()}`
                                    }
                                </p>

                            </div>

                        </div>

                    </div>

                    {plan.status === "BLOCKED" && (

                        <div className="mt-5 flex gap-3 rounded-lg border border-red-800 bg-red-950/30 p-4 text-red-400">

                            <AlertTriangle className="shrink-0" />

                            {plan.blocked_reason ??
                                "Execution blocked. Analyst review required."}

                        </div>
                    )}

                    <div className="mt-6 flex flex-wrap gap-3">

                        {["AWAITING_APPROVAL", "APPROVED"].includes(
                            plan.status
                        ) && (

                            <button
                                className={buttonStyle}
                                disabled={busy || !connected}
                                onClick={approveAndStart}
                            >
                                {busy
                                    ? "Processing..."
                                    : plan.status === "APPROVED"
                                        ? "Start Approved Plan"
                                        : "Approve & Execute"}
                            </button>
                        )}

                        {plan.status === "AWAITING_CLOSURE" && (

                            <button
                                className="rounded-lg border border-emerald-700 bg-emerald-950/40 px-5 py-3 font-bold text-emerald-400 hover:bg-emerald-900/40 disabled:opacity-40"
                                disabled={
                                    busy ||
                                    !connected ||
                                    verified !== 5 ||
                                    plan.source !== "SIMULATION"
                                }
                                onClick={closePlan}
                            >
                                {busy
                                    ? "Processing..."
                                    : "Approve Final Closure"}
                            </button>
                        )}

                        {plan.status === "CLOSED" && (

                            <p className="font-bold text-emerald-400">
                                ✓ Response plan closed by SOC
                            </p>
                        )}

                    </div>

                </article>
            )}

        </section>
    );
}
