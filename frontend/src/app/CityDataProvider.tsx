import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { authFetch } from "../auth/auth";
import type { CityStatus } from "../recovery/recoveryModel";

import { CityDataContext } from "./cityData";
import { buildAlerts, buildIncidentViews } from "./incidents";


// One poller for the whole app: every page reads the same snapshot.
export default function CityDataProvider({ children }: { children: React.ReactNode }) {

    const [city, setCity] = useState<CityStatus | null>(null);
    const [connected, setConnected] = useState(false);
    const [updatedAt, setUpdatedAt] = useState<Date | null>(null);
    const [backendOrder, setBackendOrder] = useState<string[] | null>(null);
    const kick = useRef<() => void>(() => {});

    useEffect(() => {
        let active = true;
        let timer: ReturnType<typeof setTimeout>;
        const controller = new AbortController();

        async function load() {
            clearTimeout(timer);
            try {
                const response = await authFetch("/api/city/simulation/status", { signal: controller.signal });
                if (!response.ok) throw new Error("status " + response.status);
                const data = await response.json();
                let order: string[] | null = null;
                try {
                    const q = await authFetch("/api/integration/recovery-queue?mode=simulation", { signal: controller.signal });
                    if (q.ok) order = (await q.json()).map((i: { asset_id: string }) => i.asset_id);
                } catch {
                    order = null;
                }
                if (active) {
                    setCity(data);
                    setBackendOrder(order);
                    setConnected(true);
                    setUpdatedAt(new Date());
                }
            } catch {
                if (active) setConnected(false);
            } finally {
                if (active) timer = setTimeout(load, 1500);
            }
        }

        kick.current = load;
        load();

        return () => {
            active = false;
            clearTimeout(timer);
            controller.abort();
        };
    }, []);

    const refresh = useCallback(() => kick.current(), []);

    const incidents = useMemo(() => city ? buildIncidentViews(city) : [], [city]);
    const alerts = useMemo(() => city ? buildAlerts(city, incidents) : [], [city, incidents]);

    const value = useMemo(
        () => ({ city, connected, updatedAt, incidents, alerts, backendOrder, refresh }),
        [city, connected, updatedAt, incidents, alerts, backendOrder, refresh]
    );

    return <CityDataContext.Provider value={value}>{children}</CityDataContext.Provider>;
}
