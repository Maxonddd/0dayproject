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
    | { page: "citywide" }
    | { page: "tasks" }
    | { page: "classic" }
    | { page: "management" };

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
        case "citywide": return { page: "citywide" };
        case "tasks": return { page: "tasks" };
        case "classic": return { page: "classic" };
        case "management": return { page: "management" };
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

// Navigation: one flow for the operator, Detect -> Assess -> Contain & Recover -> Results.
// Each section groups related pages; the pages of a section are shown as tabs.
export type Page = Route["page"];

export interface NavSection {
    key: string;
    step?: number;
    label: string;
    hint: string;
    home: Route;
    tabs: { route: Route; label: string }[];
    pages: Page[];
}

export const NAV_SECTIONS: NavSection[] = [
    {
        key: "overview", label: "Overview", hint: "The city right now",
        home: { page: "overview" },
        tabs: [{ route: { page: "overview" }, label: "Live situation" }, { route: { page: "citywide" }, label: "City-wide view" }],
        pages: ["overview", "citywide"],
    },
    {
        key: "detect", step: 1, label: "Detect", hint: "Alerts and live logs",
        home: { page: "alerts" },
        tabs: [{ route: { page: "alerts" }, label: "Alerts" }, { route: { page: "logs" }, label: "Live logs" }],
        pages: ["alerts", "logs"],
    },
    {
        key: "assess", step: 2, label: "Verify & Assess", hint: "Real or false alarm? Attack or fault?",
        home: { page: "open" },
        tabs: [
            { route: { page: "open" }, label: "Open incidents" },
            { route: { page: "story" }, label: "Incident story" },
            { route: { page: "closed" }, label: "Closed incidents" },
        ],
        pages: ["open", "story", "incident", "closed"],
    },
    {
        key: "recover", step: 3, label: "Contain & Recover", hint: "Isolate, restore in priority order",
        home: { page: "recovery" },
        tabs: [
            { route: { page: "recovery" }, label: "Recovery queue" },
            { route: { page: "prioritization" }, label: "Recovery plan" },
            { route: { page: "tasks" }, label: "Field tasks" },
            { route: { page: "monitoring" }, label: "System health" },
        ],
        pages: ["recovery", "prioritization", "tasks", "monitoring"],
    },
    {
        key: "results", step: 4, label: "Results", hint: "Detect, contain and recover times",
        home: { page: "analytics" }, tabs: [], pages: ["analytics"],
    },
];

// Secondary views, kept under "More" in the sidebar.
export const MORE_LINKS: { route: Route; label: string }[] = [
    { route: { page: "assets" }, label: "City Assets" },
    { route: { page: "soc" }, label: "SOC dashboard (classic)" },
    { route: { page: "classic" }, label: "Smart City Command Center" },
    { route: { page: "management" }, label: "Users & operator reports" },
];

export function sectionOf(page: Page): NavSection | undefined {
    return NAV_SECTIONS.find(s => s.pages.includes(page));
}
