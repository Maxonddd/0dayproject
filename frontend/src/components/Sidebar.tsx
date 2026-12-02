import { useState } from "react";
import { BarChart3, Bell, ChevronDown, LayoutDashboard, Search, ShieldCheck } from "lucide-react";

import { hrefFor, MORE_LINKS, NAV_SECTIONS } from "../app/cityData";
import type { Route } from "../app/cityData";
import { useUser } from "../app/user";


const ICONS: Record<string, typeof Bell> = {
    overview: LayoutDashboard,
    detect: Bell,
    assess: Search,
    recover: ShieldCheck,
    results: BarChart3,
};


// One numbered flow: Overview, 1 Detect, 2 Assess, 3 Contain & Recover, 4 Results.
// Everything else lives under "More".
export default function Sidebar({ current, openCount, alertCount }: {
    current: Route;
    openCount: number;
    alertCount: number;
}) {
    const user = useUser();
    const role = user?.role;
    const can = (p: string) => !!user?.permissions?.includes(p);
    // the classic SOC dashboard is the commander's (user restrictions, audit log);
    // users & operator reports need the admin or the SOC inbox permission
    const links = MORE_LINKS.filter(l =>
        l.route.page === "soc" ? role === "ANALYST" || role === "SYSTEM_ADMIN"
            : l.route.page === "management" ? can("users:manage") || can("assistance:inbox")
                : true);
    const inMore = links.some(l => l.route.page === current.page);
    const [moreOpen, setMoreOpen] = useState(false);
    const showMore = moreOpen || inMore;

    return (
        <nav className="flex flex-col gap-1 rounded-2xl bg-navy p-3 shadow-lg lg:sticky lg:top-4">
            {NAV_SECTIONS.map(section => {
                const Icon = ICONS[section.key];
                const active = section.pages.includes(current.page);
                const badge = section.key === "detect" ? alertCount : section.key === "assess" ? openCount : 0;
                return (
                    <a key={section.key} href={hrefFor(section.home)}
                        className={`flex items-center gap-3 rounded-xl px-3 py-2.5 transition ${
                            active ? "bg-navy-light text-white shadow-inner" : "text-[#cbd5e1] hover:bg-white/5 hover:text-white"
                        }`}>
                        <span className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-lg ${active ? "bg-recovery text-white" : "bg-white/10"}`}>
                            {section.step ? <span className="text-sm font-bold">{section.step}</span> : <Icon size={16} />}
                        </span>
                        <span className="min-w-0 flex-1">
                            <span className="block text-sm font-semibold">{section.label}</span>
                            <span className="block truncate text-[11px] text-[#94a3b8]">{section.hint}</span>
                        </span>
                        {badge > 0 && <span className="rounded-full bg-critical px-2 py-0.5 text-[11px] font-bold text-white">{badge}</span>}
                    </a>
                );
            })}

            <div className="mt-2 border-t border-white/10 pt-2">
                <button onClick={() => setMoreOpen(o => !o)} disabled={inMore}
                    className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-xs font-semibold uppercase tracking-wide text-[#94a3b8] hover:text-white disabled:hover:text-[#94a3b8]">
                    <span className="flex-1 text-left">More</span>
                    <ChevronDown size={14} className={`transition ${showMore ? "" : "-rotate-90"}`} />
                </button>
                {showMore && links.map(l => (
                    <a key={l.label} href={hrefFor(l.route)}
                        className={`block rounded-lg px-3 py-2 text-[13px] transition ${
                            current.page === l.route.page ? "bg-navy-light text-white" : "text-[#94a3b8] hover:bg-white/5 hover:text-white"
                        }`}>
                        {l.label}
                    </a>
                ))}
            </div>
        </nav>
    );
}
