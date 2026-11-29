import { useEffect, useState } from "react";

import {
    X,
    ShieldAlert,
    ShieldCheck,
    RefreshCw,
    Network,
    Server
} from "lucide-react";

import { authFetch } from "../auth/auth";


interface CityAsset {
    asset_id: string;
    name: string;
    asset_type: string;
    criticality: number;
    dependencies: string[];
    operational_status: string;
    security_status: string;
    risk_score: number;
    isolated: boolean;
    backup_available: boolean;
    backup_active: boolean;
}


interface Props {
    asset: CityAsset;
    assets: CityAsset[];
    onClose: () => void;
}


export default function CityAssetInvestigation({
    asset,
    assets,
    onClose
}: Props) {

    const [recommendation, setRecommendation] =
        useState("");

    const [loading, setLoading] = useState(false);

    const [message, setMessage] = useState("");

    const [error, setError] = useState("");

    const [threatRemoved, setThreatRemoved] =
        useState(false);

    const [integrityVerified, setIntegrityVerified] =
        useState(false);

    const [healthCheckPassed, setHealthCheckPassed] =
        useState(false);


    // Load recommendation from backend

    useEffect(() => {

        let active = true;

        const controller = new AbortController();

        setRecommendation("");

        async function loadRecommendation() {

            try {

                const response = await authFetch(
                    `/api/city/assets/${encodeURIComponent(asset.asset_id)}/recommendation`,
                    {
                        signal: controller.signal
                    }
                );

                if (!response.ok) {
                    throw new Error(
                        "Recommendation unavailable"
                    );
                }

                const data = await response.json();

                if (active) {
                    setRecommendation(data.recommendation);
                }

            } catch {

                if (active) {
                    setRecommendation("");
                }
            }
        }

        loadRecommendation();

        const interval = setInterval(
            loadRecommendation,
            2000
        );

        return () => {

            active = false;

            clearInterval(interval);

            controller.abort();
        };

    }, [asset.asset_id]);


    // Close with Escape

    useEffect(() => {

        const handleKey = (event: KeyboardEvent) => {

            if (event.key === "Escape") {
                onClose();
            }
        };

        window.addEventListener(
            "keydown",
            handleKey
        );

        return () => {

            window.removeEventListener(
                "keydown",
                handleKey
            );
        };

    }, [onClose]);


    // Calculate downstream dependencies

    function calculateBlastRadius() {

        const visited = new Set<string>();

        visited.add(asset.asset_id);

        const queue = [asset.asset_id];

        while (queue.length > 0) {

            const current = queue.shift()!;

            for (const item of assets) {

                if (
                    item.dependencies.includes(current) &&
                    !visited.has(item.asset_id)
                ) {

                    visited.add(item.asset_id);

                    queue.push(item.asset_id);
                }
            }
        }

        visited.delete(asset.asset_id);

        return assets.filter(
            item => visited.has(item.asset_id)
        );
    }


    const affectedAssets = calculateBlastRadius();


    // Containment

    async function containAsset() {

        const approved = window.confirm(
            `Approve simulated containment of ${asset.name}?`
        );

        if (!approved) return;

        setLoading(true);
        setMessage("");
        setError("");

        try {

            const response = await authFetch(
                `/api/city/assets/${encodeURIComponent(asset.asset_id)}/contain`,
                {
                    method: "POST",

                    headers: {
                        "Content-Type": "application/json"
                    },

                    body: JSON.stringify({
                        approved: true
                    })
                }
            );

            const data = await response.json();

            if (!response.ok || !data.executed) {

                throw new Error(
                    data.reason ||
                    "Containment was not executed"
                );
            }

            setMessage(
                `Containment completed. Continuity: ${
                    data.continuity_before.continuity_score
                }% → ${
                    data.continuity_after.continuity_score
                }%`
            );

        } catch (err) {

            setError(
                err instanceof Error
                    ? err.message
                    : "Containment failed"
            );

        } finally {

            setLoading(false);
        }
    }


    // Recovery

    async function recoverAsset() {

        if (
            !threatRemoved ||
            !integrityVerified ||
            !healthCheckPassed
        ) {

            setError(
                "Complete all recovery checks first."
            );

            return;
        }

        const approved = window.confirm(
            `Approve simulated recovery of ${asset.name}?`
        );

        if (!approved) return;

        setLoading(true);
        setMessage("");
        setError("");

        try {

            const response = await authFetch(
                `/api/city/assets/${encodeURIComponent(asset.asset_id)}/recover`,
                {
                    method: "POST",

                    headers: {
                        "Content-Type": "application/json"
                    },

                    body: JSON.stringify({

                        threat_removed: threatRemoved,

                        integrity_verified: integrityVerified,

                        health_check_passed: healthCheckPassed,

                        approved: true
                    })
                }
            );

            const data = await response.json();

            if (!response.ok || !data.recovered) {

                throw new Error(
                    data.reason || "Recovery failed"
                );
            }

            setMessage(
                `Asset recovered. Continuity: ${
                    data.continuity_before.continuity_score
                }% → ${
                    data.continuity_after.continuity_score
                }%`
            );

            setThreatRemoved(false);
            setIntegrityVerified(false);
            setHealthCheckPassed(false);

        } catch (err) {

            setError(
                err instanceof Error
                    ? err.message
                    : "Recovery failed"
            );

        } finally {

            setLoading(false);
        }
    }


    const canContain =
        !asset.isolated &&
        (
            recommendation === "ISOLATE_ASSET" ||
            recommendation === "ACTIVATE_BACKUP_AND_ISOLATE"
        );


    return (

        <div
            className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-5"
            onClick={onClose}
        >

            <div
                role="dialog"
                aria-modal="true"
                aria-label="City Asset Investigation"
                className="max-h-[90vh] w-full max-w-3xl overflow-y-auto rounded-2xl border border-slate-700 bg-[#111827] p-7 text-white"
                onClick={event => event.stopPropagation()}
            >

                {/* Header */}

                <div className="mb-7 flex items-center justify-between gap-4">

                    <div className="flex items-center gap-4">

                        <Server
                            size={38}
                            className="text-cyan-400"
                        />

                        <div>

                            <h2 className="text-2xl font-bold">
                                {asset.name}
                            </h2>

                            <p className="text-sm text-slate-400">

                                {asset.asset_id}
                                {" · "}
                                {asset.asset_type}

                            </p>

                        </div>

                    </div>

                    <button
                        onClick={onClose}
                        aria-label="Close investigation"
                        className="text-slate-400 hover:text-white"
                    >

                        <X size={26} />

                    </button>

                </div>


                {/* Asset Metrics */}

                <div className="grid grid-cols-2 gap-4">

                    <Metric
                        title="Risk Score"
                        value={`${asset.risk_score}/100`}
                        color={
                            asset.risk_score >= 65
                                ? "text-red-400"
                                : asset.risk_score >= 30
                                    ? "text-yellow-400"
                                    : "text-emerald-400"
                        }
                    />

                    <Metric
                        title="Criticality"
                        value={`${asset.criticality}/5`}
                        color="text-yellow-400"
                    />

                    <Metric
                        title="Operational Status"
                        value={asset.operational_status}
                        color={
                            asset.backup_active
                                ? "text-cyan-400"
                                : asset.operational_status === "ONLINE"
                                    ? "text-emerald-400"
                                    : "text-red-400"
                        }
                    />

                    <Metric
                        title="Security Status"
                        value={asset.security_status}
                        color={
                            asset.risk_score >= 65
                                ? "text-red-400"
                                : asset.risk_score >= 30
                                    ? "text-yellow-400"
                                    : "text-emerald-400"
                        }
                    />

                </div>


                {/* Blast Radius */}

                <section className="mt-6 rounded-xl border border-slate-700 bg-[#090e19] p-5">

                    <div className="mb-4 flex items-center gap-3">

                        <Network className="text-yellow-400" />

                        <h3 className="text-lg font-bold">
                            Potential Blast Radius
                        </h3>

                    </div>

                    <p className="mb-4 text-3xl font-bold text-yellow-400">
                        {affectedAssets.length}
                    </p>

                    <p className="mb-4 text-sm text-slate-400">
                        Downstream assets potentially affected
                    </p>

                    {affectedAssets.length === 0 && (

                        <p className="text-slate-400">
                            No downstream dependencies.
                        </p>
                    )}

                    {affectedAssets.map(item => (

                        <div
                            key={item.asset_id}
                            className="flex items-center justify-between gap-3 border-b border-slate-800 py-3"
                        >

                            <div>

                                <p className="font-semibold">
                                    {item.name}
                                </p>

                                <p className="text-xs text-slate-400">
                                    {item.asset_id}
                                </p>

                            </div>

                            <span className="text-xs text-yellow-400">
                                POTENTIALLY EXPOSED
                            </span>

                        </div>
                    ))}

                </section>


                {/* Backup Status */}

                <section className="mt-5 rounded-xl border border-slate-700 bg-[#090e19] p-5">

                    <h3 className="mb-3 font-bold">
                        Operational Resilience
                    </h3>

                    <p className="text-slate-400">

                        Backup Available:

                        <span className="ml-2 font-bold text-white">
                            {asset.backup_available ? "YES" : "NO"}
                        </span>

                    </p>

                    <p className="mt-2 text-slate-400">

                        Backup Active:

                        <span className="ml-2 font-bold text-cyan-400">
                            {asset.backup_active ? "YES" : "NO"}
                        </span>

                    </p>

                    <p className="mt-2 text-slate-400">

                        Isolated:

                        <span className="ml-2 font-bold text-white">
                            {asset.isolated ? "YES" : "NO"}
                        </span>

                    </p>

                </section>


                {/* Recommendation */}

                <section className="mt-5 rounded-xl border border-cyan-900 bg-cyan-950/20 p-5">

                    <div className="mb-3 flex items-center gap-3">

                        <ShieldAlert className="text-cyan-400" />

                        <h3 className="font-bold">
                            Recommended Response
                        </h3>

                    </div>

                    <p className="mb-4 font-semibold text-cyan-400">

                        {recommendation
                            ? recommendation.replaceAll("_", " ")
                            : "Recommendation unavailable"}

                    </p>

                    <button
                        onClick={containAsset}
                        disabled={loading || !canContain}
                        className="flex w-full items-center justify-center gap-3 rounded-lg border border-cyan-600 bg-cyan-900/30 p-3 font-bold text-cyan-400 transition hover:bg-cyan-900/60 disabled:cursor-not-allowed disabled:opacity-40"
                    >

                        <ShieldCheck size={20} />

                        {loading
                            ? "Processing..."
                            : "Approve Containment"}

                    </button>

                </section>


                {/* Recovery Checklist */}
                {(
                    asset.isolated ||
                    asset.operational_status === "OFFLINE" ||
                    asset.operational_status === "BACKUP_MODE"
                ) && (

                    <section className="mt-5 rounded-xl border border-emerald-900 bg-emerald-950/20 p-5">

                        <div className="mb-4 flex items-center gap-3">

                            <RefreshCw className="text-emerald-400" />

                            <h3 className="font-bold">
                                Recovery Verification
                            </h3>

                        </div>

                        <p className="mb-4 text-sm text-slate-400">
                            Analyst-confirmed simulation checks
                        </p>

                        <div className="space-y-4">

                            <label className="flex items-center gap-3">

                                <input
                                    type="checkbox"
                                    checked={threatRemoved}
                                    onChange={event =>
                                        setThreatRemoved(event.target.checked)
                                    }
                                />

                                Threat removed

                            </label>

                            <label className="flex items-center gap-3">

                                <input
                                    type="checkbox"
                                    checked={integrityVerified}
                                    onChange={event =>
                                        setIntegrityVerified(event.target.checked)
                                    }
                                />

                                System integrity verified

                            </label>

                            <label className="flex items-center gap-3">

                                <input
                                    type="checkbox"
                                    checked={healthCheckPassed}
                                    onChange={event =>
                                        setHealthCheckPassed(event.target.checked)
                                    }
                                />

                                Health check passed

                            </label>

                        </div>

                        <button
                            onClick={recoverAsset}
                            disabled={
                                loading ||
                                !threatRemoved ||
                                !integrityVerified ||
                                !healthCheckPassed
                            }
                            className="mt-5 w-full rounded-lg border border-emerald-600 bg-emerald-900/30 p-3 font-bold text-emerald-400 hover:bg-emerald-900/60 disabled:cursor-not-allowed disabled:opacity-40"
                        >

                            Approve Recovery

                        </button>

                    </section>
                )}


                {/* Action Result */}

                {message && (

                    <div className="mt-5 rounded-lg border border-emerald-700 bg-emerald-950/30 p-4 text-emerald-400">

                        {message}

                    </div>
                )}


                {error && (

                    <div className="mt-5 rounded-lg border border-red-700 bg-red-950/30 p-4 text-red-400">

                        {error}

                    </div>
                )}

            </div>

        </div>
    );
}


function Metric({
    title,
    value,
    color
}: {
    title: string;
    value: string;
    color: string;
}) {

    return (

        <div className="rounded-xl border border-slate-700 bg-[#090e19] p-4">

            <p className="mb-2 text-sm text-slate-400">
                {title}
            </p>

            <p className={`text-xl font-bold ${color}`}>
                {value}
            </p>

        </div>
    );
}