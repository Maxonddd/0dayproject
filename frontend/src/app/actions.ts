import { authFetch } from "../auth/auth";

export interface ExecutionStep {
    step: number;
    key: string;
    label: string;
    required: boolean;
    detail: string;
    status: "pending" | "done" | "skipped";
}

export interface ActionResult {
    ok: boolean;
    text: string;
    execution?: ExecutionStep[];
}

export interface RecoveryChecks {
    threat_removed: boolean;
    integrity_verified: boolean;
    health_check_passed: boolean;
    approved: boolean;
}

async function post(url: string, body?: unknown) {
    const response = await authFetch(url, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: body === undefined ? undefined : JSON.stringify(body),
    });
    const data: Record<string, unknown> = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(String(data.detail || `HTTP ${response.status}`));
    return data;
}



export async function containAsset(
    _assetId: string, name: string
): Promise<ActionResult> {
    window.location.hash = "#classic";
    return {
        ok: false,
        text: `${name}: use the approved Response Plan Center.`
    };
}

export async function recoverAsset(
    _assetId: string, name: string, _checks: RecoveryChecks
): Promise<ActionResult> {
    window.location.hash = "#classic";
    return {
        ok: false,
        text: `${name}: recovery requires an approved response plan.`
    };
}

export async function getExecutionPlan(assetId: string): Promise<ExecutionStep[]> {
    const response = await authFetch(`/api/city/simulation/assets/${encodeURIComponent(assetId)}/recovery-execution`);
    if (!response.ok) return [];
    const data = await response.json();
    return data.steps ?? [];
}

export interface ExecutionResult {
    asset_id: string;
    name?: string;
    rank: number;
    contained_first?: string | null;
    recovered: boolean;
    reason?: string | null;
    execution: ExecutionStep[];
    continuity_after?: number;
}

export interface ExecutionRun {
    algorithm: string;
    continuity_before: number;
    continuity_after: number;
    results: ExecutionResult[];
    remaining: string[];
}

// Recovery Execution driven by the recovery queue: one asset, or the whole
// queue in priority order when assetId is null (contains first if needed).
export async function executeRecovery(assetId: string | null, checks: RecoveryChecks): Promise<ExecutionRun> {
    return await post("/api/integration/simulation/execute", { ...checks, asset_id: assetId }) as unknown as ExecutionRun;
}

export async function closeIncident(incidentId: string, reason: "RESOLVED" | "FALSE_POSITIVE", note: string): Promise<ActionResult> {
    try {
        const data = await post(`/api/city/simulation/incidents/${encodeURIComponent(incidentId)}/close`, { reason, note }) as {
            closure?: { label: string; restored_assets: string[] };
        };
        const restored = data.closure?.restored_assets?.length ? ` Restored: ${data.closure.restored_assets.join(", ")}.` : "";
        return { ok: true, text: `Incident closed (${data.closure?.label}).${restored}` };
    } catch (error) {
        return { ok: false, text: (error as Error).message };
    }
}

export async function resetSimulation(): Promise<ActionResult> {
    try {
        await post("/api/integration/simulation/reset");
        return { ok: true, text: "Simulated city reset to a healthy state." };
    } catch (error) {
        return { ok: false, text: `Reset failed: ${(error as Error).message}` };
    }
}
