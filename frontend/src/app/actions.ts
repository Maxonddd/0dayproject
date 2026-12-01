import { authFetch } from "../auth/auth";

export interface ActionResult {
    ok: boolean;
    text: string;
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
        };
        if (data.recovered) {
            return {
                ok: true,
                text: `${name} restored. Continuity ${data.continuity_before?.continuity_score}% → ${data.continuity_after?.continuity_score}%.`,
            };
        }
        const extra = data.missing_checks?.join(", ") || data.dependencies?.join(", ") || "";
        return { ok: false, text: `${name} not recovered: ${data.reason}${extra ? ` (${extra})` : ""}.` };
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
