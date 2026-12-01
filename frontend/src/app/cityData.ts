import { createContext, useContext } from "react";

import type { CityStatus } from "../recovery/recoveryModel";
import type { AlertView, IncidentView } from "./incidents";


export interface CityData {
    city: CityStatus | null;
    connected: boolean;
    updatedAt: Date | null;
    incidents: IncidentView[];
    alerts: AlertView[];
    backendOrder: string[] | null;
    refresh: () => void;
}

export const CityDataContext = createContext<CityData | null>(null);

export function useCityData(): CityData {
    const value = useContext(CityDataContext);
    if (!value) throw new Error("useCityData must be used inside <CityDataProvider>");
    return value;
}


// Minimal hash router: #/overview, #/incidents/open, #/incident/<id>, ...

export type Route =
    | { page: "overview" }
    | { page: "open" }
    | { page: "closed" }
    | { page: "incident"; id: string }
    | { page: "alerts" }
    | { page: "assets" }
    | { page: "recovery" }
    | { page: "analytics" }
    | { page: "monitoring" }
    | { page: "prioritization" }
    | { page: "logs" }
    | { page: "story"; id?: string }
    | { page: "soc" }
    | { page: "classic" };

export function parseHash(hash: string): Route {
    const parts = hash.replace(/^#\/?/, "").split("/").filter(Boolean);
    switch (parts[0]) {
        case "incidents": return parts[1] === "closed" ? { page: "closed" } : { page: "open" };
        case "incident": return parts[1] ? { page: "incident", id: decodeURIComponent(parts[1]) } : { page: "open" };
        case "alerts": return { page: "alerts" };
        case "assets": return { page: "assets" };
        case "recovery": return { page: "recovery" };
        case "analytics": return { page: "analytics" };
        case "monitoring": return { page: "monitoring" };
        case "prioritization": return { page: "prioritization" };
        case "logs": return { page: "logs" };
        case "story": return parts[1] ? { page: "story", id: decodeURIComponent(parts[1]) } : { page: "story" };
        case "soc": return { page: "soc" };
        case "classic": return { page: "classic" };
        default: return { page: "overview" };
    }
}

export function hrefFor(route: Route): string {
    switch (route.page) {
        case "open": return "#/incidents/open";
        case "closed": return "#/incidents/closed";
        case "incident": return `#/incident/${encodeURIComponent(route.id)}`;
        case "story": return route.id ? `#/story/${encodeURIComponent(route.id)}` : "#/story";
        default: return `#/${route.page}`;
    }
}

export function navigate(route: Route) {
    window.location.hash = hrefFor(route);
}

// Pages that live under the "Recovery" group in the sidebar.
export const RECOVERY_PAGES = new Set(["overview", "open", "closed", "incident", "alerts", "assets", "recovery", "analytics", "monitoring", "prioritization", "logs", "story"]);
