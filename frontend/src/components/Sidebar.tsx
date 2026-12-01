import {
    BarChart3,
    Bell,
    FolderCheck,
    FolderOpen,
    LayoutDashboard,
    MonitorSmartphone,
    Network,
    RefreshCw,
    ShieldHalf,
} from "lucide-react";

import { hrefFor } from "../app/cityData";
import type { Route } from "../app/cityData";


const ITEMS: { route: Route; label: string; icon: typeof Bell; badge?: "open" | "alerts" }[] = [
    { route: { page: "overview" }, label: "Overview", icon: LayoutDashboard },
    { route: { page: "open" }, label: "Open Incidents", icon: FolderOpen, badge: "open" },
    { route: { page: "closed" }, label: "Closed Incidents", icon: FolderCheck },
    { route: { page: "alerts" }, label: "Alerts", icon: Bell, badge: "alerts" },
    { route: { page: "assets" }, label: "City Assets", icon: Network },
    { route: { page: "recovery" }, label: "Recovery", icon: RefreshCw },
    { route: { page: "analytics" }, label: "Analytics", icon: BarChart3 },
];

const CLASSIC: { route: Route; label: string; icon: typeof Bell }[] = [
    { route: { page: "classic" }, label: "Smart City Command Center (classic)", icon: MonitorSmartphone },
    { route: { page: "soc" }, label: "SOC Dashboard (classic)", icon: ShieldHalf },
];


export default function Sidebar({ current, openCount, alertCount }: {
    current: Route;
    openCount: number;
    alertCount: number;
}) {
    const isActive = (r: Route) =>
        r.page === current.page ||
        (r.page === "open" && current.page === "incident");

    const link = (route: Route, label: string, Icon: typeof Bell, badge?: number, small = false) => (
        <a
            key={label}
            href={hrefFor(route)}
            className={`flex items-center gap-3 rounded-xl px-4 ${small ? "py-2 text-xs" : "py-3 text-sm"} font-medium transition ${
                isActive(route)
                    ? "bg-navy-light text-white shadow-inner"
                    : "text-[#cbd5e1] hover:bg-white/5 hover:text-white"
            }`}
        >
            <Icon size={small ? 15 : 18} className="shrink-0" />
            <span className="flex-1">{label}</span>
            {!!badge && (
                <span className="rounded-full bg-critical px-2 py-0.5 text-[11px] font-bold text-white">{badge}</span>
            )}
        </a>
    );

    return (
        <nav className="flex flex-row flex-wrap gap-1 rounded-2xl bg-navy p-3 shadow-lg lg:sticky lg:top-4 lg:flex-col lg:flex-nowrap">
            {ITEMS.map(i => link(
                i.route,
                i.label,
                i.icon,
                i.badge === "open" ? openCount : i.badge === "alerts" ? alertCount : undefined
            ))}
            <div className="mx-3 my-2 hidden border-t border-white/10 lg:block" />
            <p className="hidden px-4 pt-1 text-[10px] font-semibold uppercase tracking-widest text-[#94a3b8] lg:block">Previous views</p>
            {CLASSIC.map(i => link(i.route, i.label, i.icon, undefined, true))}
        </nav>
    );
}
