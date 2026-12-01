import { useEffect, useState } from "react";

import {
    ShieldCheck,
    Activity,
    AlertTriangle,
    Server,
    Network
} from "lucide-react";

import { authFetch } from "../auth/auth";

import CityTopology from "./CityTopology";
import ResponsePlanCenter from "./ResponsePlanCenter";
import CityIncidentCenter from "./CityIncidentCenter";
import CityContinuityHistory from "./CityContinuityHistory";
import CityResponseHistory from "./CityResponseHistory";
import CityAssetInvestigation from "./CityAssetInvestigation";
import CityRecoveryPriorities, {
    type RecoveryPriority
} from "./CityRecoveryPriorities";
import CityRecoveryPlan, {
    type RecoveryPlan
} from "./CityRecoveryPlan";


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


interface CityEvent {
    event_id: string;
    asset_id: string;
    event_type: string;
    timestamp: string;
    source_ip: string | null;
    destination_ip: string | null;
    details: string;
    risk_score: number;
    risk_level: string;
    telemetry: Record<string, number>;
}

interface ContinuityRecord {
    timestamp: string;
    continuity_score: number;
    unavailable_assets: string[];
    reason: string;
}

interface ActionRecord {
    timestamp: string;
    asset_id: string;
    action: string;
    success: boolean;
    continuity_before: number;
    continuity_after: number;
    reason: string;
}

interface ResponseProgress {
    total_assets: number;
    unresolved_assets: string[];
    contained_assets: string[];
    recovered_assets: string[];
}

interface CityIncident {
    events: CityEvent[];
    status?: string;
    response_progress?: ResponseProgress;
    incident_id: string;
    event_count: number;

    impact: {
        observed_assets: string[];
        potentially_affected_assets: string[];
        affected_services: string[];
        peak_risk_score: number;
        exposure_percentage: number;
    };
}


interface CityStatus {
    continuity_history?: ContinuityRecord[];
    action_history?: ActionRecord[];
    recovery_priorities?: RecoveryPriority[];
    recovery_plan?: RecoveryPlan;
    assets: CityAsset[];
    incidents: CityIncident[];
    total_events: number;

    continuity: {
        continuity_score: number;
        online_assets: string[];
        backup_assets: string[];
        unavailable_assets: string[];
    };
}


export default function CityDashboard() {

    const [city, setCity] =
        useState<CityStatus | null>(null);

    const [connected, setConnected] =
        useState(false);

    const [error, setError] =
        useState("");

    const [selectedAssetId, setSelectedAssetId] =
        useState<string | null>(null);


    // Real-time city status

    useEffect(() => {

        let active = true;

        let timer: ReturnType<typeof setTimeout>;

        const controller = new AbortController();


        async function loadCityStatus() {

            try {

                const response = await authFetch(
                    "/api/city/simulation/status",
                    {
                        signal: controller.signal
                    }
                );

                if (!response.ok) {

                    throw new Error(
                        "Failed to load city status"
                    );
                }

                const data = await response.json();

                if (active) {

                    setCity(data);

                    setConnected(true);

                    setError("");
                }

            } catch {

                if (active) {

                    setConnected(false);

                    setError(
                        "City connection unavailable"
                    );
                }

            } finally {

                if (active) {

                    timer = setTimeout(
                        loadCityStatus,
                        1000
                    );
                }
            }
        }


        loadCityStatus();


        return () => {

            active = false;

            clearTimeout(timer);

            controller.abort();
        };

    }, []);


    // Calculate peak potential exposure

    const exposure = city
        ? Math.max(
            0,
            ...city.incidents.map(
                incident =>
                    incident.impact.exposure_percentage
            )
        )
        : 0;


    // Find selected asset from latest server data

    const selectedAsset = city?.assets.find(
        asset => asset.asset_id === selectedAssetId
    );


    return (

        <div className="min-h-screen bg-[#090e19] p-6 text-slate-100">

            {/* Header */}

            <header className="mb-8 flex flex-wrap items-center justify-between gap-4">

                <div className="flex items-center gap-4">

                    <ShieldCheck
                        size={42}
                        className="text-cyan-400"
                    />

                    <div>

                        <h1 className="text-3xl font-bold">
                            SentinelFlow
                        </h1>

                        <p className="text-sm tracking-widest text-slate-400">
                            SMART CITY COMMAND CENTER
                        </p>

                    </div>

                </div>


                <div className="flex items-center gap-2">

                    <span
                        className={`h-3 w-3 rounded-full ${
                            connected
                                ? "bg-emerald-400"
                                : "bg-red-500"
                        }`}
                    />

                    <span className="text-sm">

                        {connected
                            ? "LIVE CONNECTION"
                            : "DISCONNECTED"}

                    </span>

                </div>

            </header>


            {/* Connection Error */}

            {error && (

                <div className="mb-6 rounded-lg border border-red-800 bg-red-950/40 p-4 text-red-400">

                    {error}

                    {city && " — Showing last received data"}

                </div>
            )}


            {/* City Metrics */}

            {!city ? (

                <div className="p-10 text-center text-slate-400">

                    {error
                        ? "Waiting for connection..."
                        : "Loading city infrastructure..."}

                </div>

            ) : (

                <div className="grid grid-cols-1 gap-5 md:grid-cols-2 xl:grid-cols-4">

                    <MetricCard
                        title="Operational Continuity"
                        value={`${city.continuity.continuity_score}%`}
                        icon={<Activity size={24} />}
                        color={
                            city.continuity.continuity_score === 100
                                ? "text-emerald-400"
                                : "text-amber-400"
                        }
                    />

                    <MetricCard
                        title="Correlated Incidents"
                        value={city.incidents.length}
                        icon={<AlertTriangle size={24} />}
                        color="text-red-400"
                    />

                    <MetricCard
                        title="City Assets"
                        value={city.assets.length}
                        icon={<Server size={24} />}
                        color="text-cyan-400"
                    />

                    <MetricCard
                        title="Peak Potential Exposure"
                        value={`${exposure}%`}
                        icon={<Network size={24} />}
                        color="text-amber-400"
                    />

                </div>
            )}


            <ResponsePlanCenter />

            {/* Interactive City Topology */}

            {city && (

                <CityTopology
                    assets={city.assets}
                    onAssetSelect={setSelectedAssetId}
                    unavailableAssets={city.continuity.unavailable_assets}
                />

            )}


            {city && (
                <>
                    <CityIncidentCenter
                        incidents={city.incidents}
                        onAssetSelect={setSelectedAssetId}
                    />

                    <CityRecoveryPlan
                        plan={city.recovery_plan}
                        onAssetSelect={setSelectedAssetId}
                    />

                    <CityRecoveryPriorities
                        priorities={city.recovery_priorities || []}
                        onAssetSelect={setSelectedAssetId}
                    />

                    <CityContinuityHistory
                        history={city.continuity_history || []}
                    />

                    <CityResponseHistory
                        actions={city.action_history || []}
                        onAssetSelect={setSelectedAssetId}
                    />
                </>
            )}

            {/* Asset Investigation Window */}

            {city && selectedAsset && (

                <CityAssetInvestigation

                    key={selectedAsset.asset_id}

                    asset={selectedAsset}

                    assets={city.assets}

                    onClose={() =>
                        setSelectedAssetId(null)
                    }

                />

            )}

        </div>
    );
}


interface MetricCardProps {
    title: string;
    value: string | number;
    icon: React.ReactNode;
    color: string;
}


function MetricCard({
    title,
    value,
    icon,
    color
}: MetricCardProps) {

    return (

        <div className="rounded-xl border border-slate-800 bg-[#111827] p-6">

            <div className="mb-5 flex items-center justify-between">

                <span className="text-sm text-slate-400">
                    {title}
                </span>

                <div className={color}>
                    {icon}
                </div>

            </div>

            <div className={`text-4xl font-bold ${color}`}>

                {value}

            </div>

        </div>
    );
}