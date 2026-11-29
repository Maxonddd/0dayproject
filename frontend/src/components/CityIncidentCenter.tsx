import { useState } from "react";

import {
    ShieldAlert,
    Clock,
    Network,
    AlertTriangle,
    ChevronDown,
    ChevronUp,
    Activity
} from "lucide-react";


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


interface CityIncident {
    status?: string;
    response_progress?: {
        total_assets: number;
        unresolved_assets: string[];
        contained_assets: string[];
        recovered_assets: string[];
    };
    incident_id: string;
    event_count: number;

    impact: {
        observed_assets: string[];
        potentially_affected_assets: string[];
        affected_services: string[];
        peak_risk_score: number;
        exposure_percentage: number;
    };

    events: CityEvent[];
}


interface Props {
    incidents: CityIncident[];
    onAssetSelect: (assetId: string) => void;
}


function getRiskColor(score: number) {

    if (score >= 85) return "text-red-500";

    if (score >= 65) return "text-red-400";

    if (score >= 30) return "text-yellow-400";

    return "text-emerald-400";
}


function getRiskLevel(score: number) {

    if (score >= 85) return "CRITICAL";

    if (score >= 65) return "HIGH";

    if (score >= 30) return "MEDIUM";

    return "LOW";
}


export default function CityIncidentCenter({
    incidents,
    onAssetSelect
}: Props) {

    const [expandedEvents, setExpandedEvents] =
        useState<string[]>([]);


    function toggleEvent(eventId: string) {

        setExpandedEvents(previous => {

            if (previous.includes(eventId)) {

                return previous.filter(
                    id => id !== eventId
                );
            }

            return [...previous, eventId];
        });
    }


    const sortedIncidents = [...incidents].sort(
        (a, b) =>
            b.impact.peak_risk_score -
            a.impact.peak_risk_score
    );


    return (

        <section className="mt-8 rounded-xl border border-slate-800 bg-[#111827] p-6">

            {/* Header */}

            <div className="mb-2 flex items-center gap-3">

                <ShieldAlert
                    size={28}
                    className="text-red-400"
                />

                <h2 className="text-xl font-bold">
                    Incident Command Center
                </h2>

            </div>

            <p className="mb-6 text-sm text-slate-400">
                Cross-infrastructure correlation,
                evidence and impact assessment
            </p>


            {/* Empty State */}

            {incidents.length === 0 && (

                <div className="rounded-xl border border-slate-800 bg-[#090e19] p-10 text-center">

                    <Activity
                        size={40}
                        className="mx-auto mb-4 text-emerald-400"
                    />

                    <h3 className="font-bold text-emerald-400">
                        No Correlated Incidents
                    </h3>

                    <p className="mt-2 text-sm text-slate-400">
                        Monitoring city infrastructure
                        for related security events.
                    </p>

                </div>
            )}


            {/* Incident Cards */}

            {sortedIncidents.map(incident => {

                const events = [...incident.events].sort(
                    (a, b) =>
                        new Date(a.timestamp).getTime() -
                        new Date(b.timestamp).getTime()
                );

                const severity = getRiskLevel(
                    incident.impact.peak_risk_score
                );

                const severityColor = getRiskColor(
                    incident.impact.peak_risk_score
                );

                const firstEvent = events[0];


                return (

                    <article
                        key={incident.incident_id}
                        className="mb-6 rounded-xl border border-slate-700 bg-[#090e19] p-6"
                    >

                        {/* Incident Header */}

                        <div className="mb-5 flex flex-wrap items-center justify-between gap-4">

                            <div>

                                <h3 className="text-xl font-bold">
                                    Suspected Correlated Incident
                                </h3>

                                <p className="mt-1 text-xs text-slate-400">

                                    ID: {incident.incident_id}

                                </p>

                                {firstEvent && (

                                    <p className="mt-1 text-xs text-slate-400">

                                        First detected: {
                                            new Date(
                                                firstEvent.timestamp
                                            ).toLocaleString()
                                        }

                                    </p>
                                )}

                            </div>

                            <span className={`rounded-lg border border-slate-700 px-4 py-2 font-bold ${severityColor}`}>

                                {severity}

                            </span>

                        </div>


                        {/* Incident Response Progress */}

                        {incident.response_progress && (

                            <div className="mb-6 rounded-xl border border-slate-700 bg-[#111827] p-4">

                                <p className={`mb-4 font-bold ${
                                    incident.status === "RESOLVED"
                                        ? "text-emerald-400"
                                        : "text-yellow-400"
                                }`}>

                                    {(incident.status || "UNKNOWN").replaceAll("_", " ")}

                                </p>

                                <div className="grid grid-cols-2 gap-3 md:grid-cols-4">

                                    <Metric
                                        title="Observed Assets"
                                        value={incident.response_progress.total_assets}
                                        color="text-cyan-400"
                                    />

                                    <Metric
                                        title="Unresolved"
                                        value={incident.response_progress.unresolved_assets.length}
                                        color="text-red-400"
                                    />

                                    <Metric
                                        title="Contained"
                                        value={incident.response_progress.contained_assets.length}
                                        color="text-yellow-400"
                                    />

                                    <Metric
                                        title="Recovered"
                                        value={incident.response_progress.recovered_assets.length}
                                        color="text-emerald-400"
                                    />

                                </div>

                            </div>
                        )}

                        {/* Incident Metrics */}

                        <div className="grid grid-cols-2 gap-4 xl:grid-cols-4">

                            <Metric
                                title="Correlated Events"
                                value={incident.event_count}
                                color="text-cyan-400"
                            />

                            <Metric
                                title="Observed Assets"
                                value={
                                    incident.impact.observed_assets.length
                                }
                                color="text-red-400"
                            />

                            <Metric
                                title="Potentially Affected"
                                value={
                                    incident.impact.potentially_affected_assets.length
                                }
                                color="text-yellow-400"
                            />

                            <Metric
                                title="Potential Exposure"
                                value={`${incident.impact.exposure_percentage}%`}
                                color="text-yellow-400"
                            />

                        </div>


                        {/* Affected Services */}

                        <div className="mt-6">

                            <div className="mb-3 flex items-center gap-2">

                                <Network
                                    size={20}
                                    className="text-cyan-400"
                                />

                                <h4 className="font-bold">
                                    Exposed Service Domains
                                </h4>

                            </div>

                            <div className="flex flex-wrap gap-2">

                                {incident.impact.affected_services.map(
                                    service => (

                                        <span
                                            key={service}
                                            className="rounded-lg border border-yellow-900 bg-yellow-950/30 px-3 py-2 text-xs text-yellow-400"
                                        >

                                            {service.replaceAll("_", " ")}

                                        </span>
                                    )
                                )}

                            </div>

                        </div>


                        {/* Observed Assets */}

                        <div className="mt-6">

                            <h4 className="mb-3 font-bold">
                                Assets With Observed Events
                            </h4>

                            <div className="flex flex-wrap gap-2">

                                {incident.impact.observed_assets.map(
                                    assetId => (

                                        <button
                                            key={assetId}
                                            onClick={() =>
                                                onAssetSelect(assetId)
                                            }
                                            className="rounded-lg border border-red-900 bg-red-950/30 px-3 py-2 text-sm text-red-400 hover:bg-red-900/40"
                                        >

                                            {assetId}

                                        </button>
                                    )
                                )}

                            </div>

                        </div>


                        {/* Potential Blast Radius */}

                        <div className="mt-6">

                            <h4 className="mb-3 font-bold">
                                Potential Downstream Exposure
                            </h4>

                            <div className="flex flex-wrap gap-2">

                                {incident.impact.potentially_affected_assets.map(
                                    assetId => (

                                        <button
                                            key={assetId}
                                            onClick={() =>
                                                onAssetSelect(assetId)
                                            }
                                            className="rounded-lg border border-yellow-900 bg-yellow-950/30 px-3 py-2 text-sm text-yellow-400 hover:bg-yellow-900/40"
                                        >

                                            {assetId}

                                        </button>
                                    )
                                )}

                            </div>

                        </div>


                        {/* Timeline */}

                        <div className="mt-8">

                            <div className="mb-5 flex items-center gap-3">

                                <Clock
                                    size={22}
                                    className="text-cyan-400"
                                />

                                <h4 className="text-lg font-bold">
                                    Incident Timeline
                                </h4>

                            </div>


                            <div className="ml-3 border-l-2 border-slate-700 pl-6">

                                {events.map(event => {

                                    const expanded =
                                        expandedEvents.includes(
                                            event.event_id
                                        );

                                    return (

                                        <div
                                            key={event.event_id}
                                            className="relative mb-5 rounded-xl border border-slate-800 bg-[#111827] p-4"
                                        >

                                            <span className={`absolute -left-[33px] top-5 h-4 w-4 rounded-full border-2 border-[#090e19] ${
                                                event.risk_score >= 65
                                                    ? "bg-red-500"
                                                    : "bg-yellow-400"
                                            }`} />


                                            <button
                                                onClick={() =>
                                                    toggleEvent(event.event_id)
                                                }
                                                aria-expanded={expanded}
                                                className="flex w-full items-center justify-between gap-4 text-left"
                                            >

                                                <div>

                                                    <p className="text-xs text-slate-400">

                                                        {new Date(
                                                            event.timestamp
                                                        ).toLocaleTimeString()}

                                                        {" · "}

                                                        {event.asset_id}

                                                    </p>

                                                    <p className="mt-1 font-bold">

                                                        {event.event_type.replaceAll("_", " ")}

                                                    </p>

                                                </div>


                                                <div className="flex items-center gap-3">

                                                    <span className={`font-bold ${getRiskColor(event.risk_score)}`}>

                                                        {event.risk_score}/100

                                                    </span>

                                                    {expanded
                                                        ? <ChevronUp size={20} />
                                                        : <ChevronDown size={20} />
                                                    }

                                                </div>

                                            </button>


                                            {/* Expanded Evidence */}

                                            {expanded && (

                                                <div className="mt-4 border-t border-slate-700 pt-4">

                                                    <p className="mb-4 text-sm text-slate-300">

                                                        {event.details}

                                                    </p>


                                                    <div className="grid grid-cols-2 gap-3">

                                                        <Metric
                                                            title="Source IP"
                                                            value={
                                                                event.source_ip ||
                                                                "Unavailable"
                                                            }
                                                            color="text-cyan-400"
                                                        />

                                                        <Metric
                                                            title="Destination IP"
                                                            value={
                                                                event.destination_ip ||
                                                                "Unavailable"
                                                            }
                                                            color="text-cyan-400"
                                                        />

                                                    </div>


                                                    <h5 className="mb-3 mt-5 font-bold">
                                                        Received Telemetry
                                                    </h5>

                                                    {Object.entries(
                                                        event.telemetry || {}
                                                    ).map(([key, value]) => (

                                                        <div
                                                            key={key}
                                                            className="flex justify-between border-b border-slate-800 py-2 text-sm"
                                                        >

                                                            <span className="text-slate-400">

                                                                {key.replaceAll("_", " ")}

                                                            </span>

                                                            <span className="font-bold text-cyan-400">

                                                                {value}

                                                            </span>

                                                        </div>
                                                    ))}


                                                    {Object.keys(
                                                        event.telemetry || {}
                                                    ).length === 0 && (

                                                        <p className="text-sm text-slate-400">
                                                            No numeric telemetry supplied.
                                                        </p>
                                                    )}


                                                    <button
                                                        onClick={() =>
                                                            onAssetSelect(
                                                                event.asset_id
                                                            )
                                                        }
                                                        className="mt-5 rounded-lg border border-cyan-800 bg-cyan-950/30 px-4 py-2 text-sm font-bold text-cyan-400 hover:bg-cyan-900/40"
                                                    >

                                                        Investigate Asset

                                                    </button>

                                                </div>
                                            )}

                                        </div>
                                    );
                                })}

                            </div>

                        </div>


                        {/* Correlation Notice */}

                        <div className="mt-6 flex items-start gap-3 rounded-lg border border-yellow-900 bg-yellow-950/20 p-4">

                            <AlertTriangle
                                size={20}
                                className="shrink-0 text-yellow-400"
                            />

                            <p className="text-sm text-slate-400">

                                Correlation indicates potentially related
                                activity. It does not independently
                                establish a common attacker or confirm
                                compromise of every exposed asset.

                            </p>

                        </div>

                    </article>
                );
            })}

        </section>
    );
}


function Metric({
    title,
    value,
    color
}: {
    title: string;
    value: string | number;
    color: string;
}) {

    return (

        <div className="rounded-lg border border-slate-800 bg-[#111827] p-4">

            <p className="mb-2 text-xs text-slate-400">

                {title}

            </p>

            <p className={`break-all text-lg font-bold ${color}`}>

                {value}

            </p>

        </div>
    );
}