import { useState } from "react";
import {
    BarChart3,
    BookOpenText,
    ChevronDown,
    Gauge,
    ListOrdered,
    ListTree,
    Bell,
    FolderCheck,
    FolderOpen,
    LayoutDashboard,
    MonitorSmartphone,
    Network,
    RefreshCw,
    ScrollText,
    ShieldHalf,
} from "lucide-react";

import { hrefFor, RECOVERY_PAGES } from "../app/cityData";
import type { Route } from "../app/cityData";


// Recovery group (our group's work): sub-tabs shown under "Recovery".
const RECOVERY_ITEMS: { route: Route; label: string; icon: typeof Bell; badge?: "open" | "alerts" }[] = [
    { route: { page: "overview" }, label: "Overview", icon: LayoutDashboard },
    { route: { page: "story" }, label: "Incident Story", icon: BookOpenText },
    { route: { page: "open" }, label: "Open Incidents", icon: FolderOpen, badge: "open" },
    { route: { page: "closed" }, label: "Closed Incidents", icon: FolderCheck },
    { route: { page: "alerts" }, label: "Alerts", icon: Bell, badge: "alerts" },
    { route: { page: "logs" }, label: "Live Logs", icon: ScrollText },
    { route: { page: "assets" }, label: "City Assets", icon: Network },
    { route: { page: "recovery" }, label: "Recovery Queue", icon: ListOrdered },
    { route: { page: "prioritization" }, label: "Prioritization", icon: ListTree },
    { route: { page: "monitoring" }, label: "Monitoring", icon: Gauge },
    { route: { page: "analytics" }, label: "Analytics", icon: BarChart3 },
];



export default function Sidebar({ current, openCount, alertCount }: {
    current: Route;
    openCount: number;
    alertCount: number;
}) {
    const inRecovery = RECOVERY_PAGES.has(current.page);
    const [expanded, setExpanded] = useState(true);
    const open = expanded || inRecovery;

    const isActive = (r: Route) =>
        r.page === current.page ||
        (r.page === "open" && current.page === "incident");

    const top = (route: Route, label: string, Icon: typeof Bell, active: boolean) => (
        <a
            href={hrefFor(route)}
            className={`flex items-center gap-3 rounded-xl px-4 py-3 text-sm font-semibold transition ${
                active ? "bg-navy-light text-white shadow-inner" : "text-[#cbd5e1] hover:bg-white/5 hover:text-white"
            }`}
        >
            <Icon size={18} className="shrink-0" />
            <span className="flex-1">{label}</span>
        </a>
    );

    return (
        <nav className="flex flex-col gap-1 rounded-2xl bg-navy p-3 shadow-lg lg:sticky lg:top-4">
            {top({ page: "soc" }, "SOC Dashboard", ShieldHalf, current.page === "soc")}
            {top({ page: "classic" }, "Smart City Command Center", MonitorSmartphone, current.page === "classic")}

            <div className={`rounded-xl ${inRecovery ? "bg-white/5" : ""}`}>
                <div className="flex items-center">
                    <a
                        href={hrefFor({ page: "overview" })}
                        className={`flex flex-1 items-center gap-3 rounded-xl px-4 py-3 text-sm font-semibold transition ${
                            inRecovery ? "text-white" : "text-[#cbd5e1] hover:bg-white/5 hover:text-white"
                        }`}
                    >
                        <RefreshCw size={18} className="shrink-0" />
                        <span className="flex-1">Recovery</span>
                        {openCount > 0 && (
                            <span className="rounded-full bg-critical px-2 py-0.5 text-[11px] font-bold text-white">{openCount}</span>
                        )}
                    </a>
                    <button
                        onClick={() => setExpanded(e => !e)}
                        disabled={inRecovery}
                        className="mr-1 rounded-lg p-2 text-[#cbd5e1] hover:bg-white/10 disabled:opacity-40"
                        title={open ? "Collapse" : "Expand"}
                    >
                        <ChevronDown size={16} className={`transition ${open ? "" : "-rotate-90"}`} />
                    </button>
                </div>

                {open && (
                    <div className="mb-1 ml-5 flex flex-col gap-0.5 border-l border-white/15 pl-2">
                        {RECOVERY_ITEMS.map(i => {
                            const badge = i.badge === "open" ? openCount : i.badge === "alerts" ? alertCount : 0;
                            return (
                                <a
                                    key={i.label}
                                    href={hrefFor(i.route)}
                                    className={`flex items-center gap-2.5 rounded-lg px-3 py-2 text-[13px] font-medium transition ${
                                        isActive(i.route)
                                            ? "bg-navy-light text-white shadow-inner"
                                            : "text-[#94a3b8] hover:bg-white/5 hover:text-white"
                                    }`}
                                >
                                    <i.icon size={15} className="shrink-0" />
                                    <span className="flex-1">{i.label}</span>
                                    {!!badge && (
                                        <span className="rounded-full bg-critical px-1.5 text-[10px] font-bold text-white">{badge}</span>
                                    )}
                                </a>
                            );
                        })}
                    </div>
                )}
            </div>
        </nav>
    );
}
