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

// Without a timeout, a request the server never answers (e.g. the server's
// terminal is frozen) leaves the button on "..." and every action locked.
const ACTION_TIMEOUT_MS = 15000;

async function post(url: string, body?: unknown) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), ACTION_TIMEOUT_MS);
    let response: Response;
    try {
        response = await authFetch(url, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: body === undefined ? undefined : JSON.stringify(body),
            signal: controller.signal,
        });
    } catch (error) {
        if (controller.signal.aborted) {
            throw new Error(
                "The server did not respond. Check the server terminal: if it shows " +
                "\"Select\" in its title, press Esc there, then try again.",
                { cause: error }
            );
        }
        throw error;
    } finally {
        clearTimeout(timer);
    }
    const data: Record<string, unknown> = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(String(data.detail || `HTTP ${response.status}`));
    return data;
}

const label = (s: unknown) => String(s ?? "").replaceAll("_", " ").toLowerCase();

export async function containAsset(assetId: string, name: string): Promise<ActionResult> {
    try {
        const data = await post(`/api/city/simulation/assets/${encodeURIComponent(assetId)}/contain`, { approved: true });
        return data.executed
            ? { ok: true, text: `${name} contained (${label(data.action)}).` }
            : { ok: false, text: `${name}: containment not executed (${label(data.action)}).` };
    } catch (error) {
        return { ok: false, text: (error as Error).message };
    }
}

export async function recoverAsset(assetId: string, name: string, checks: RecoveryChecks): Promise<ActionResult> {
    try {
        const data = await post(`/api/city/simulation/assets/${encodeURIComponent(assetId)}/recover`, checks) as {
            recovered?: boolean;
            reason?: string;
            missing_checks?: string[];
            dependencies?: string[];
            continuity_before?: { continuity_score: number };
            continuity_after?: { continuity_score: number };
            execution?: ExecutionStep[];
        };
        if (data.recovered) {
            return {
                ok: true,
                text: `${name} restored. Continuity ${data.continuity_before?.continuity_score}% → ${data.continuity_after?.continuity_score}%.`,
                execution: data.execution,
            };
        }
        const extra = data.missing_checks?.join(", ") || data.dependencies?.join(", ") || "";
        return { ok: false, text: `${name} not recovered: ${data.reason}${extra ? ` (${extra})` : ""}.`, execution: data.execution };
    } catch (error) {
        return { ok: false, text: (error as Error).message };
    }
}

export async function getExecutionPlan(assetId: string): Promise<ExecutionStep[]> {
    try {
        const response = await authFetch(
            `/api/city/simulation/assets/${encodeURIComponent(assetId)}/recovery-execution`,
            { signal: AbortSignal.timeout(ACTION_TIMEOUT_MS) }
        );
        if (!response.ok) return [];
        const data = await response.json();
        return data.steps ?? [];
    } catch {
        return [];
    }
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
    gated?: boolean;      // skipped: its incident is not verified yet (false-alarm gate)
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
