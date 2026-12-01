// View-model helpers shared by the pages: incident naming, stages, alerts, colors.

import {
    computeIncidentMetrics,
    severityOf,
    SERVICE_LABELS,
} from "../recovery/recoveryModel";

import type {
    RecoveryStage,
    CityEvent,
    CityStatus,
    IncidentMetrics,
    Severity,
} from "../recovery/recoveryModel";


export type IncidentStage = "Investigation" | "Containment" | "Recovery" | "Closed";

export interface IncidentView extends IncidentMetrics {
    code: string;          // INC-001
    title: string;         // "Unusual connection on Municipal Core Server"
    stage: IncidentStage;
    open: boolean;
    primaryAssetId: string;
    services: string[];    // human labels
}

const pretty = (s: string) =>
    s.toLowerCase().replaceAll("_", " ").replace(/^\w/, c => c.toUpperCase());

export function serviceLabel(type: string) {
    return SERVICE_LABELS[type] || pretty(type);
}

export function buildIncidentViews(city: CityStatus): IncidentView[] {
    const metrics = computeIncidentMetrics(city);
    const assetName = new Map(city.assets.map(a => [a.asset_id, a.name]));

    // Stable numbering by start time (oldest = INC-001).
    const order = [...metrics].sort((a, b) => a.startedAt - b.startedAt).map(m => m.incident.incident_id);

    return metrics.map(m => {
        const top = [...m.incident.events].sort((a, b) => b.risk_score - a.risk_score)[0];
        const p = m.incident.response_progress;
        const status = m.incident.status;
        let stage: IncidentStage = "Investigation";
        const closed = status === "RESOLVED" || status === "FALSE_POSITIVE";
        if (closed) stage = "Closed";
        else if (status === "RESPONSE_IN_PROGRESS" && p) {
            const notContained = p.unresolved_assets.filter(id => !p.contained_assets.includes(id));
            stage = p.contained_assets.length && notContained.length === 0 ? "Recovery" : "Containment";
            if (p.recovered_assets.length && notContained.length === 0) stage = "Recovery";
        }
        const affected = m.incident.impact.observed_assets.length;
        return {
            ...m,
            code: `INC-${String(order.indexOf(m.incident.incident_id) + 1).padStart(3, "0")}`,
            title: top
                ? `${pretty(top.event_type)} on ${assetName.get(top.asset_id) || top.asset_id}${affected > 1 ? ` (+${affected - 1} systems)` : ""}`
                : "Incident",
            stage,
            open: !closed,
            primaryAssetId: top?.asset_id || "",
            services: m.incident.impact.affected_services.map(serviceLabel),
        };
    }).sort((a, b) => b.startedAt - a.startedAt);
}

export interface AlertView extends CityEvent {
    severity: Severity;
    incidentCode: string | null;
    open: boolean;
    assetName: string;
}

export function buildAlerts(city: CityStatus, incidents: IncidentView[]): AlertView[] {
    const assetName = new Map(city.assets.map(a => [a.asset_id, a.name]));
    const result: AlertView[] = [];
    for (const inc of incidents) {
        for (const e of inc.incident.events) {
            if (e.risk_score < 30) continue;
            result.push({
                ...e,
                severity: severityOf(e.risk_score),
                incidentCode: inc.code,
                open: inc.open,
                assetName: assetName.get(e.asset_id) || e.asset_id,
            });
        }
    }
    return result.sort((a, b) => new Date(b.timestamp).getTime() - new Date(a.timestamp).getTime());
}

export const SEVERITY_BADGE: Record<Severity, string> = {
    CRITICAL: "bg-red-50 text-critical ring-1 ring-red-200",
    HIGH: "bg-orange-50 text-high ring-1 ring-orange-200",
    MEDIUM: "bg-amber-50 text-warning ring-1 ring-amber-200",
    LOW: "bg-slate-100 text-slate-600 ring-1 ring-slate-200",
};

export const STAGE_BADGE: Record<IncidentStage, string> = {
    Investigation: "bg-amber-50 text-warning",
    Containment: "bg-orange-50 text-high",
    Recovery: "bg-blue-50 text-recovery",
    Closed: "bg-green-50 text-healthy",
};

export function percentColor(p: number) {
    if (p >= 100) return { bar: "bg-healthy", text: "text-healthy" };
    if (p >= 50) return { bar: "bg-warning", text: "text-warning" };
    if (p > 0) return { bar: "bg-high", text: "text-high" };
    return { bar: "bg-critical", text: "text-critical" };
}

export const titleCase = pretty;

export const STAGE_STYLE: Record<RecoveryStage, { label: string; cls: string; dot: string }> = {
    AT_RISK: { label: "Under attack", cls: "bg-orange-50 text-high", dot: "#EA580C" },
    OUTAGE: { label: "Service down", cls: "bg-red-50 text-critical", dot: "#DC2626" },
    CONTAINED: { label: "Contained", cls: "bg-blue-50 text-recovery", dot: "#2563EB" },
    RECOVERED: { label: "Recovered", cls: "bg-green-50 text-healthy", dot: "#16A34A" },
    HEALTHY: { label: "Healthy", cls: "bg-green-50 text-healthy", dot: "#16A34A" },
};

export function cityState(city: CityStatus, incidents: IncidentView[]) {
    const down = city.continuity.unavailable_assets.length;
    const open = incidents.filter(i => i.open);
    const contained = city.assets.filter(a => a.isolated).length;
    const recovered = (city.recovery_records || []).length;
    if (!open.length && !down) {
        return {
            state: "ok" as const,
            title: "ALL CITY SERVICES OPERATIONAL",
            sub: incidents.length ? `${incidents.length} incident${incidents.length > 1 ? "s" : ""} handled` : "No active threats",
        };
    }
    if (!contained && !recovered) {
        return {
            state: "attack" as const,
            title: "CITY UNDER ATTACK",
            sub: `${open.length} open incident${open.length === 1 ? "" : "s"} · ${down} service${down === 1 ? "" : "s"} down · respond now`,
        };
    }
    return {
        state: "recovery" as const,
        title: "RECOVERY IN PROGRESS",
        sub: `${contained} contained · ${down} service${down === 1 ? "" : "s"} still down`,
    };
}
