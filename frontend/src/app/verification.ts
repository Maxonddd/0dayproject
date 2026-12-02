import { authFetch } from "../auth/auth";


// backend/city/city_verification.py
export type VerificationStatus = "CONFIRMED" | "NEEDS_VERIFICATION" | "LIKELY_FALSE_POSITIVE" | "FALSE_POSITIVE";

export interface VerificationCheck {
    key: string;
    label: string;
    passed: boolean | null;
    points: number;
    detail: string;
}

export interface Verification {
    incident_id: string;
    status: VerificationStatus;
    status_text: string;
    why: string;
    score: number;
    confirm_at: number;
    checks: VerificationCheck[];
    decision: { status: string; by: string; note: string; at: string } | null;
    confirmed_at: string | null;
    can_act: boolean;
    next_step: string;
}

// backend/city/city_tasks.py
export type TaskKind = "VERIFY_ON_SITE" | "REPAIR_ON_SITE" | "CONFIRM_RESTORED";
export type TaskStatus = "NEW" | "ACKNOWLEDGED" | "DONE" | "CANCELLED";

export interface FieldTask {
    task_id: string;
    incident_id: string;
    asset_id: string;
    asset_name: string;
    asset_type: string;
    district: string;
    location: string;
    kind: TaskKind;
    title: string;
    reason: string;
    steps: string[];
    priority: number;
    assignee: string | null;
    status: TaskStatus;
    result: "ISSUE_FOUND" | "ALL_CLEAR" | null;
    note: string;
    created_by: string;
    created_at: string;
    acknowledged_at: string | null;
    acknowledged_by: string | null;
    completed_at: string | null;
    completed_by: string | null;
}

export const VERIFICATION_STYLE: Record<VerificationStatus, { badge: string; dot: string; short: string }> = {
    CONFIRMED: { badge: "bg-red-50 text-critical", dot: "bg-critical", short: "Confirmed" },
    NEEDS_VERIFICATION: { badge: "bg-amber-50 text-warning", dot: "bg-warning", short: "Needs verification" },
    LIKELY_FALSE_POSITIVE: { badge: "bg-slate-100 text-slate-600", dot: "bg-slate-400", short: "Likely false alarm" },
    FALSE_POSITIVE: { badge: "bg-slate-100 text-slate-500", dot: "bg-slate-300", short: "False alarm" },
};

export const TASK_KIND_TEXT: Record<TaskKind, string> = {
    VERIFY_ON_SITE: "Check on site",
    REPAIR_ON_SITE: "Repair on site",
    CONFIRM_RESTORED: "Confirm restored",
};

async function send(url: string, body?: unknown) {
    const response = await authFetch(url, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: body === undefined ? undefined : JSON.stringify(body),
        signal: AbortSignal.timeout(15000),
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(String((data as { detail?: string }).detail || `HTTP ${response.status}`));
    return data;
}

export const decideVerification = (incidentId: string, status: "CONFIRMED" | "LIKELY_FALSE_POSITIVE", note: string) =>
    send(`/api/integration/incidents/${encodeURIComponent(incidentId)}/verify?mode=simulation`, { status, note });

export const requestFieldCheck = (incidentId: string, assetId: string, reason: string) =>
    send("/api/integration/tasks?mode=simulation", { incident_id: incidentId, asset_id: assetId, kind: "VERIFY_ON_SITE", reason });

export const acknowledgeTask = (taskId: string) =>
    send(`/api/integration/tasks/${encodeURIComponent(taskId)}/ack?mode=simulation`);

export const completeTask = (taskId: string, result: "ISSUE_FOUND" | "ALL_CLEAR", note: string) =>
    send(`/api/integration/tasks/${encodeURIComponent(taskId)}/complete?mode=simulation`, { result, note });

export const setMaintenance = (assetId: string, minutes: number, note: string) =>
    send("/api/integration/maintenance?mode=simulation", { asset_id: assetId, minutes, note });

export function minutesAgo(iso: string | null): string {
    if (!iso) return "";
    const s = Math.max(0, (Date.now() - new Date(iso).getTime()) / 1000);
    if (s < 60) return "just now";
    if (s < 3600) return `${Math.round(s / 60)} min ago`;
    return `${Math.round(s / 3600)} h ago`;
}
