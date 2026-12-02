// Recovery model: pure functions that turn /city/simulation/status
// into what the Recovery Command Center shows.
//
// Role 1 (recovery algorithm & prioritization) can replace
// `buildRecoveryQueue` with the official algorithm without touching
// the UI. Role 2 (health & metrics) can replace `computeResponseMetrics`.

export interface CityAsset {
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
    last_updated?: string;
    district?: string;
    sector?: string;
    location?: string;
    residents_served?: number;
}

export interface CityEvent {
    event_id: string;
    asset_id: string;
    event_type: string;
    timestamp: string;
    details: string;
    risk_score: number;
    risk_level: string;
    incident_id?: string | null;
    source_ip?: string | null;
}

export interface ContinuityRecord {
    timestamp: string;
    continuity_score: number;
    unavailable_assets: string[];
    reason: string;
}

export interface ActionRecord {
    timestamp: string;
    asset_id: string;
    action: string;
    success: boolean;
    continuity_before: number;
    continuity_after: number;
    reason: string;
}

export interface RecoveryRecord {
    asset_id: string;
    recovered: boolean;
    previous_status: string;
    previous_risk: number;
    timestamp: string;
}

export interface IncidentClosure {
    status: string;
    reason: "RESOLVED" | "FALSE_POSITIVE";
    label: string;
    note: string;
    closed_by: string;
    closed_at: string;
    restored_assets: string[];
}

export interface CityIncident {
    incident_id: string;
    event_count: number;
    status?: string;
    events: CityEvent[];
    closure?: IncidentClosure;
    response_progress?: {
        total_assets: number;
        unresolved_assets: string[];
        contained_assets: string[];
        recovered_assets: string[];
    };
    impact: {
        observed_assets: string[];
        potentially_affected_assets: string[];
        affected_services: string[];
        peak_risk_score: number;
        exposure_percentage: number;
    };
}

export interface CityStatus {
    assets: CityAsset[];
    incidents: CityIncident[];
    total_events: number;
    continuity: {
        continuity_score: number;
        online_assets: string[];
        backup_assets: string[];
        unavailable_assets: string[];
    };
    recovery_records?: RecoveryRecord[];
    continuity_history?: ContinuityRecord[];
    action_history?: ActionRecord[];
    recovery_priorities?: RecoveryPriorityItem[];
    recovery_plan?: RecoveryPlanData;
    verifications?: import("../app/verification").Verification[];
    tasks?: import("../app/verification").FieldTask[];
    maintenance_windows?: Record<string, { until: string; note: string; by: string }>;
}

// From backend/city/city_priority_engine.py
export interface RecoveryPriorityItem {
    asset_id: string;
    name: string;
    cyber_risk_score: number;
    recovery_priority_score: number;
    recovery_rank: number;
    criteria: Record<string, number>;
    breakdown: Record<string, number>;
}

// From backend/city/city_recovery_planner.py
export interface RecoveryPlanStepData {
    step: number;
    asset_id: string;
    name: string;
    priority_score: number;
    priority_rank: number;
    action: string;
    after: string[];
    also_restores: string[];
    continuity_before: number;
    continuity_after: number;
    continuity_gain: number;
}

export interface RecoveryPlanData {
    current_continuity: number;
    projected_continuity: number;
    steps: RecoveryPlanStepData[];
    blocked_assets: string[];
}

export type Severity = "CRITICAL" | "HIGH" | "MEDIUM" | "LOW";

// Same thresholds as backend/city/city_detection_engine.py
export function severityOf(score: number): Severity {
    if (score >= 85) return "CRITICAL";
    if (score >= 65) return "HIGH";
    if (score >= 30) return "MEDIUM";
    return "LOW";
}

export const SEVERITY_ORDER: Severity[] = ["CRITICAL", "HIGH", "MEDIUM", "LOW"];

export const SERVICE_LABELS: Record<string, string> = {
    MUNICIPAL_IT: "Municipal IT",
    TRAFFIC: "Traffic",
    CCTV: "Cameras (CCTV)",
    IOT: "IoT & Sensors",
    WATER: "Water",
    POWER: "Power",
};

function byId(assets: CityAsset[]) {
    return new Map(assets.map(a => [a.asset_id, a]));
}

// Mirrors CityContinuityEngine.is_available
export function isAvailable(
    assetId: string,
    index: Map<string, CityAsset>,
    visited: Set<string> = new Set()
): boolean {
    if (visited.has(assetId)) return false;
    const asset = index.get(assetId);
    if (!asset) return false;
    if (asset.operational_status === "OFFLINE") return false;
    if (asset.isolated && !asset.backup_active) return false;
    if (!["ONLINE", "BACKUP_MODE"].includes(asset.operational_status)) return false;
    const next = new Set(visited).add(assetId);
    return asset.dependencies.every(d => isAvailable(d, index, next));
}

// Mirrors CityImpactEngine.calculate_blast_radius
export function dependentsOf(assetId: string, assets: CityAsset[]): string[] {
    const affected = new Set<string>();
    const queue = [assetId];
    while (queue.length) {
        const current = queue.shift()!;
        for (const a of assets) {
            if (a.dependencies.includes(current) && a.asset_id !== assetId && !affected.has(a.asset_id)) {
                affected.add(a.asset_id);
                queue.push(a.asset_id);
            }
        }
    }
    return [...affected];
}

// Mirrors CityContainmentEngine.recommend_action
export function recommendAction(asset: CityAsset, assets: CityAsset[]): string {
    if (asset.isolated) return "ALREADY_ISOLATED";
    if (asset.risk_score < 30) return "MONITOR";
    if (asset.risk_score < 65) return "INVESTIGATE";
    if (asset.backup_available) return "ACTIVATE_BACKUP_AND_ISOLATE";
    if (asset.criticality >= 4 || dependentsOf(asset.asset_id, assets).length) {
        return "MANUAL_REVIEW_REQUIRED";
    }
    return "ISOLATE_ASSET";
}

export type RecoveryStage =
    | "AT_RISK"        // detected, not yet contained
    | "OUTAGE"         // service down, not isolated
    | "CONTAINED"      // isolated (maybe running on backup)
    | "RECOVERED"
    | "HEALTHY";

export function stageOf(asset: CityAsset): RecoveryStage {
    if (asset.isolated) return "CONTAINED";
    if (asset.operational_status !== "ONLINE" && asset.operational_status !== "BACKUP_MODE") {
        return "OUTAGE";
    }
    if (asset.risk_score >= 30) return "AT_RISK";
    if (asset.security_status === "RECOVERED") return "RECOVERED";
    return "HEALTHY";
}

export interface QueueItem {
    asset: CityAsset;
    stage: RecoveryStage;
    available: boolean;
    dependents: string[];
    blockedBy: string[];
    priority: number;
    recommendation: string;
    canContain: boolean;
    canRecover: boolean;
    nextStep: string;
}

// Recovery prioritization (placeholder for role 1's algorithm):
// score = criticality * 20 + downstream dependents * 10 + risk / 10.
// Items blocked by an unavailable dependency go after the item that
// blocks them, so the queue reads as an execution order.
export function buildRecoveryQueue(city: CityStatus): QueueItem[] {
    const index = byId(city.assets);

    const items: QueueItem[] = city.assets
        .map(asset => {
            const stage = stageOf(asset);
            const dependents = dependentsOf(asset.asset_id, city.assets);
            const blockedBy = asset.dependencies.filter(d => !isAvailable(d, index));
            const recommendation = recommendAction(asset, city.assets);
            const canContain = ["ACTIVATE_BACKUP_AND_ISOLATE", "ISOLATE_ASSET"].includes(recommendation);
            const canRecover =
                asset.isolated ||
                asset.operational_status === "OFFLINE" ||
                asset.operational_status === "BACKUP_MODE";

            let nextStep = "Monitor";
            if (stage === "AT_RISK" || stage === "OUTAGE") {
                if (canContain) nextStep = recommendation === "ACTIVATE_BACKUP_AND_ISOLATE"
                    ? "Contain: switch to backup and isolate"
                    : "Contain: isolate asset";
                else if (recommendation === "MANUAL_REVIEW_REQUIRED") nextStep = "Manual review, then restore";
                else if (recommendation === "INVESTIGATE") nextStep = "Investigate, then restore";
                else nextStep = "Restore service";
            }
            if (stage === "CONTAINED") nextStep = "Verify threat removed, then recover";
            if (blockedBy.length && canRecover) nextStep = `Wait for ${blockedBy.join(", ")}`;

            const priority =
                asset.criticality * 20 + dependents.length * 10 + Math.round(asset.risk_score / 10);

            return {
                asset,
                stage,
                available: isAvailable(asset.asset_id, index),
                dependents,
                blockedBy,
                priority,
                recommendation,
                canContain,
                canRecover,
                nextStep,
            };
        })
        .filter(i => i.stage !== "HEALTHY" && i.stage !== "RECOVERED");

    // Order: unblocked before blocked, then by priority score.
    items.sort((a, b) => {
        const blockedA = a.blockedBy.length > 0 ? 1 : 0;
        const blockedB = b.blockedBy.length > 0 ? 1 : 0;
        if (blockedA !== blockedB) return blockedA - blockedB;
        return b.priority - a.priority;
    });

    return items;
}

export interface ServiceRestoration {
    service: string;
    label: string;
    total: number;
    available: number;
    onBackup: number;
    percent: number;
}

export function serviceRestoration(city: CityStatus): ServiceRestoration[] {
    const index = byId(city.assets);
    const groups = new Map<string, CityAsset[]>();
    for (const a of city.assets) {
        groups.set(a.asset_type, [...(groups.get(a.asset_type) || []), a]);
    }
    return [...groups.entries()].map(([service, list]) => {
        const totalWeight = list.reduce((s, a) => s + a.criticality, 0);
        const up = list.filter(a => isAvailable(a.asset_id, index));
        const upWeight = up.reduce((s, a) => s + a.criticality, 0);
        return {
            service,
            label: SERVICE_LABELS[service] || service,
            total: list.length,
            available: up.length,
            onBackup: up.filter(a => a.backup_active).length,
            percent: totalWeight ? Math.round((upWeight / totalWeight) * 100) : 100,
        };
    }).sort((a, b) => a.percent - b.percent);
}

export interface IncidentMetrics {
    incident: CityIncident;
    severity: Severity;
    startedAt: number;
    detectedAt: number | null;
    containedAt: number | null;
    recoveredAt: number | null;
    timeToDetect: number | null;   // seconds
    timeToContain: number | null;  // seconds from detection
    timeToRecover: number | null;  // seconds from start
    progress: number;              // 0..100 assets back to normal
}

const ts = (s: string) => new Date(s).getTime();

export function computeIncidentMetrics(city: CityStatus): IncidentMetrics[] {
    const actions = city.action_history || [];
    const recoveries = city.recovery_records || [];

    return city.incidents.map(incident => {
        const assets = new Set(incident.impact.observed_assets);
        const times = incident.events.map(e => ts(e.timestamp));
        const startedAt = Math.min(...times);

        const detection = incident.events
            .filter(e => e.risk_score >= 30)
            .map(e => ts(e.timestamp))
            .sort((a, b) => a - b)[0] ?? null;

        const contain = actions
            .filter(a => a.action === "CONTAIN" && a.success && assets.has(a.asset_id))
            .map(a => ts(a.timestamp))
            .filter(t => t >= startedAt)
            .sort((a, b) => a - b)[0] ?? null;

        const closedAt = incident.closure ? ts(incident.closure.closed_at) : null;
        const resolved = incident.status === "RESOLVED" || incident.status === "FALSE_POSITIVE";
        const recovered = closedAt !== null ? closedAt : resolved
            ? recoveries
                .filter(r => r.recovered && assets.has(r.asset_id))
                .map(r => ts(r.timestamp))
                .filter(t => t >= startedAt)
                .sort((a, b) => b - a)[0] ?? null
            : null;

        const p = incident.response_progress;
        const total = p?.total_assets || assets.size || 1;
        const unresolved = p ? p.unresolved_assets.length : total;

        return {
            incident,
            severity: severityOf(incident.impact.peak_risk_score),
            startedAt,
            detectedAt: detection,
            containedAt: contain,
            recoveredAt: recovered,
            timeToDetect: detection !== null ? (detection - startedAt) / 1000 : null,
            timeToContain: contain !== null && detection !== null ? Math.max(0, contain - detection) / 1000 : null,
            timeToRecover: recovered !== null ? (recovered - startedAt) / 1000 : null,
            progress: incident.closure ? 100 : Math.round(((total - unresolved) / total) * 100),
        };
    }).sort((a, b) =>
        SEVERITY_ORDER.indexOf(a.severity) - SEVERITY_ORDER.indexOf(b.severity) ||
        b.startedAt - a.startedAt
    );
}

export function average(values: (number | null)[]): number | null {
    const v = values.filter((x): x is number => x !== null);
    return v.length ? v.reduce((s, x) => s + x, 0) / v.length : null;
}

export function formatDuration(seconds: number | null): string {
    if (seconds === null) return "—";
    if (seconds < 1) return "< 1s";
    if (seconds < 60) return `${Math.round(seconds)}s`;
    const m = Math.floor(seconds / 60);
    const s = Math.round(seconds % 60);
    if (m < 60) return `${m}m ${s.toString().padStart(2, "0")}s`;
    return `${Math.floor(m / 60)}h ${m % 60}m`;
}

export interface TimelineEntry {
    time: number;
    kind: "DETECT" | "CONTAIN" | "RECOVER" | "FAILED";
    assetId: string;
    title: string;
    detail: string;
}

export function buildTimeline(city: CityStatus, limit = 25): TimelineEntry[] {
    const entries: TimelineEntry[] = [];
    for (const incident of city.incidents) {
        for (const e of incident.events) {
            if (e.risk_score < 30) continue;
            entries.push({
                time: ts(e.timestamp),
                kind: "DETECT",
                assetId: e.asset_id,
                title: `${e.event_type.replaceAll("_", " ")} detected`,
                detail: `${e.risk_level} · risk ${e.risk_score}`,
            });
        }
    }
    for (const a of city.action_history || []) {
        const kind = !a.success ? "FAILED" : a.action === "CONTAIN" ? "CONTAIN" : "RECOVER";
        entries.push({
            time: ts(a.timestamp),
            kind,
            assetId: a.asset_id,
            title: a.success
                ? (a.action === "CONTAIN" ? "Contained" : "Service restored")
                : `${a.action === "CONTAIN" ? "Containment" : "Recovery"} not executed`,
            detail: a.success
                ? `Continuity ${a.continuity_before}% → ${a.continuity_after}%`
                : a.reason || "Conditions not met",
        });
    }
    return entries.sort((a, b) => b.time - a.time).slice(0, limit);
}

export interface PlaybookStep {
    text: string;
    why?: string;
    done: boolean;
    kind: "BLOCK" | "CONTAIN" | "REVIEW" | "INVESTIGATE" | "RESTORE" | "MONITOR";
}

// Written, concrete recommendation per incident: who to block, what
// to isolate, and in which order to bring services back.
export function buildIncidentPlaybook(
    city: CityStatus,
    incident: CityIncident,
    placeOf: (assetId: string) => string = id => id
): PlaybookStep[] {
    const index = byId(city.assets);
    const involved = new Set(incident.impact.observed_assets);
    const queue = buildRecoveryQueue(city).filter(i => involved.has(i.asset.asset_id));
    const steps: PlaybookStep[] = [];
    const label = (a: CityAsset) => `${a.name} (${placeOf(a.asset_id)})`;

    if (incident.status === "RESOLVED") {
        return [{
            kind: "MONITOR",
            done: false,
            text: `All affected services are restored. Keep ${[...involved].join(", ")} under heightened monitoring and file the incident report.`,
        }];
    }

    const ips = [...new Set(incident.events.map(e => e.source_ip).filter((ip): ip is string => !!ip))];
    for (const ip of ips) {
        const targets = [...new Set(incident.events.filter(e => e.source_ip === ip).map(e => e.asset_id))];
        steps.push({
            kind: "BLOCK",
            done: false,
            text: `Block ${ip} at the city perimeter firewall.`,
            why: `Source of the attack on ${targets.join(", ")}.`,
        });
    }

    for (const item of queue) {
        const a = item.asset;
        const deps = item.dependents.length;
        const depText = deps ? (deps > 1 ? `${deps} services depend on it` : "1 service depends on it") : "no other service depends on it";
        if (item.stage === "CONTAINED") {
            steps.push({
                kind: "CONTAIN", done: true,
                text: a.backup_active ? `${label(a)} isolated, running on backup.` : `${label(a)} isolated.`,
            });
        } else if (item.recommendation === "ACTIVATE_BACKUP_AND_ISOLATE") {
            steps.push({
                kind: "CONTAIN", done: false,
                text: `Switch ${label(a)} to backup and isolate the primary.`,
                why: `Risk ${a.risk_score}, criticality ${a.criticality}/5, ${depText}.`,
            });
        } else if (item.recommendation === "ISOLATE_ASSET") {
            steps.push({
                kind: "CONTAIN", done: false,
                text: `Isolate ${label(a)} from the city network.`,
                why: `Risk ${a.risk_score}, no backup, ${depText}.`,
            });
        } else if (item.recommendation === "MANUAL_REVIEW_REQUIRED") {
            steps.push({
                kind: "REVIEW", done: false,
                text: `Manual review of ${label(a)} before isolating it.`,
                why: `No backup and criticality ${a.criticality}/5: isolating it takes the service down.`,
            });
        } else if (item.recommendation === "INVESTIGATE") {
            const last = [...incident.events].reverse().find(e => e.asset_id === a.asset_id);
            steps.push({
                kind: "INVESTIGATE", done: false,
                text: `Investigate ${label(a)}${last ? `: ${last.event_type.replaceAll("_", " ").toLowerCase()}` : ""}.`,
                why: `Risk ${a.risk_score}: below the automatic isolation threshold.`,
            });
        }
    }

    const restorable = queue.filter(i => i.canRecover);
    if (restorable.length) {
        // Dependencies first: an asset waits for anything it depends on.
        const ordered = [...restorable].sort((x, y) => {
            if (x.asset.dependencies.some(d => d === y.asset.asset_id)) return 1;
            if (y.asset.dependencies.some(d => d === x.asset.asset_id)) return -1;
            return x.blockedBy.length - y.blockedBy.length || y.priority - x.priority;
        });
        const first = ordered[0];
        steps.push({
            kind: "RESTORE",
            done: false,
            text: `Restore in this order: ${ordered.map(i => i.asset.name).join(" → ")}.`,
            why: `${first.asset.name} first: ${first.dependents.length
                ? `${first.dependents.length} other services depend on it`
                : `highest criticality (${first.asset.criticality}/5) of the services that are down`}.`,
        });
    }

    const stillDown = incident.impact.potentially_affected_assets.filter(id => !involved.has(id) && !isAvailable(id, index));
    if (stillDown.length) {
        steps.push({
            kind: "MONITOR", done: false,
            text: `Watch knock-on effects on ${stillDown.join(", ")}.`,
            why: "Down because something they depend on is down.",
        });
    }

    return steps;
}

// Geographic-style layout of the simulated city (viewBox 1000 x 520).
export const ASSET_PLACES: Record<string, { x: number; y: number; place: string }> = {
    "IT-001": { x: 500, y: 250, place: "City Hall data center" },
    "TRF-001": { x: 215, y: 130, place: "Traffic HQ, North district" },
    "TRF-002": { x: 120, y: 360, place: "Main St / Herzl junction" },
    "CAM-001": { x: 760, y: 115, place: "Police CCTV room" },
    "CAM-002": { x: 300, y: 420, place: "Main St / Herzl junction" },
    "IOT-001": { x: 690, y: 400, place: "Industrial zone gateway" },
    "IOT-002": { x: 880, y: 455, place: "Park air-quality sensor" },
    "WTR-001": { x: 880, y: 265, place: "Water pumping station" },
    "PWR-001": { x: 480, y: 425, place: "West district substation" },
};

export function assetPlace(assetId: string): string {
    return ASSET_PLACES[assetId]?.place ?? assetId;
}
