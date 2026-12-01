import { useEffect, useState } from "react";

import { authFetch } from "../auth/auth";
import type { RecoveryStage } from "../recovery/recoveryModel";


export interface PluginInfo {
    env_var: string;
    active: string;
    class: string;
    custom: boolean;
    error: string | null;
}

export interface QueueRow {
    rank: number;
    asset_id: string;
    priority: number;
    stage: RecoveryStage;
    blocked_by: string[];
    recommendation: string;
    next_step: string;
}

export interface HealthRow {
    asset_id: string;
    available: boolean;
    operational_status: string;
    security_status: string;
    checks: Record<string, boolean>;
    notes: string;
}

// Polls several endpoints together every 2 s. Bare paths are under /api/integration/.
export function useIntegration<T extends unknown[]>(paths: string[]): { data: T | null; error: string } {
    const [data, setData] = useState<T | null>(null);
    const [error, setError] = useState("");
    const key = paths.join("|");

    useEffect(() => {
        let active = true;
        let timer: ReturnType<typeof setTimeout>;
        async function load() {
            try {
                const responses = await Promise.all(key.split("|").map(p => authFetch(p.startsWith("/") ? p : `/api/integration/${p}`)));
                if (responses.some(r => !r.ok)) throw new Error("Integration API unavailable");
                const json = await Promise.all(responses.map(r => r.json()));
                if (active) {
                    setData(json as T);
                    setError("");
                }
            } catch (e) {
                if (active) setError((e as Error).message);
            } finally {
                if (active) timer = setTimeout(load, 2000);
            }
        }
        load();
        return () => {
            active = false;
            clearTimeout(timer);
        };
    }, [key]);

    return { data, error };
}
