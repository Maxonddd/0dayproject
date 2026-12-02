import { Bell, LogOut, Maximize2, Moon, ShieldCheck, Sun, UserRound } from "lucide-react";

import { hrefFor } from "../app/cityData";
import type { Theme } from "../app/theme";


export default function Header({ userId, roleLabel, connected, updatedAt, alertCount, onLogout, theme, onToggleTheme }: {
    userId: string;
    roleLabel?: string;
    connected: boolean;
    updatedAt: Date | null;
    alertCount: number;
    onLogout: () => void;
    theme: Theme;
    onToggleTheme: () => void;
}) {
    return (
        <header className="flex flex-wrap items-center justify-between gap-4 rounded-2xl bg-gradient-to-b from-navy-light to-navy px-6 py-4 text-white shadow-lg">
            <div className="flex items-center gap-3">
                <ShieldCheck size={34} className="text-sky-300" />
                <div>
                    <p className="text-xl font-bold leading-tight">SentinelFlow</p>
                    <p className="text-sm text-[#cbd5e1]">Smart City Command Center</p>
                </div>
            </div>

            <div className="flex flex-wrap items-center gap-3 text-sm">
                <span className="hidden items-center gap-2 rounded-full bg-white/10 px-3 py-1 sm:flex">
                    <span className={`h-2 w-2 rounded-full ${connected ? "animate-pulse bg-green-400" : "bg-red-400"}`} />
                    {connected ? "Live" : "Disconnected"}
                    {updatedAt && <span className="text-[#94a3b8]">· {updatedAt.toLocaleTimeString()}</span>}
                </span>
                <span className="rounded-full bg-purple-400/20 px-3 py-1 text-xs font-semibold text-purple-200">SIMULATION</span>
                <a href={hrefFor({ page: "alerts" })} className="relative rounded-lg p-2 hover:bg-white/10" title="Alerts">
                    <Bell size={20} />
                    {alertCount > 0 && (
                        <span className="absolute -right-1 -top-1 rounded-full bg-critical px-1.5 text-[10px] font-bold">{alertCount}</span>
                    )}
                </a>
                <button
                    onClick={onToggleTheme}
                    className="flex items-center gap-1.5 rounded-lg border border-white/20 px-3 py-1.5 hover:bg-white/10"
                    title={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"}
                >
                    {theme === "dark" ? <Sun size={16} /> : <Moon size={16} />}
                    {theme === "dark" ? "Light" : "Dark"}
                </button>
                <button
                    onClick={() => document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen()}
                    className="rounded-lg p-2 hover:bg-white/10"
                    title="Presentation mode"
                >
                    <Maximize2 size={18} />
                </button>
                <span className="flex items-center gap-2 border-l border-white/15 pl-3">
                    <UserRound size={18} className="text-sky-300" />
                    <span className="leading-tight">
                        <span className="block">{userId}</span>
                        {roleLabel && <span className="block text-[11px] text-sky-300">{roleLabel}</span>}
                    </span>
                </span>
                <button onClick={onLogout} className="flex items-center gap-1.5 rounded-lg border border-white/20 px-3 py-1.5 hover:bg-white/10">
                    <LogOut size={16} /> Logout
                </button>
            </div>
        </header>
    );
}
