import { useEffect, useMemo, useState } from "react";
import { LoaderCircle } from "lucide-react";

import CityDashboard from "../components/CityDashboard";
import Header from "../components/Header";
import SectionTabs from "../components/SectionTabs";
import Sidebar from "../components/Sidebar";
import Alerts from "../pages/Alerts";
import Analytics from "../pages/Analytics";
import CityAssets from "../pages/CityAssets";
import ClosedIncidents from "../pages/ClosedIncidents";
import IncidentDetails from "../pages/IncidentDetails";
import LiveLogs from "../pages/LiveLogs";
import IncidentStory from "../pages/IncidentStory";
import Monitoring from "../pages/Monitoring";
import Prioritization from "../pages/prioritization/Prioritization";
import OpenIncidents from "../pages/OpenIncidents";
import Overview from "../pages/Overview";
import Recovery from "../pages/Recovery";
import CityWide from "../pages/CityWide";
import FieldTasks from "../pages/FieldTasks";
import ManagementPanel from "../components/ManagementPanel";
import type { AuthUser } from "../auth/auth";
import { ROLE_TEXT, UserContext } from "./user";

import { parseHash, useCityData } from "./cityData";
import type { Route } from "./cityData";
import CityDataProvider from "./CityDataProvider";
import { initialTheme, saveTheme, ThemeContext } from "./theme";
import type { Theme } from "./theme";


export default function AnalystShell({ user, onLogout, socView }: {
    user: AuthUser;
    onLogout: () => void;
    socView: React.ReactNode;
}) {
    return (
        <UserContext.Provider value={user}>
            <CityDataProvider>
                <Shell user={user} onLogout={onLogout} socView={socView} />
            </CityDataProvider>
        </UserContext.Provider>
    );
}

function Shell({ user, onLogout, socView }: {
    user: AuthUser;
    onLogout: () => void;
    socView: React.ReactNode;
}) {
    const userId = user.user_id;
    const role = user.role;
    const [route, setRoute] = useState<Route>(() =>
        // the city manager starts on the city-wide (macro) view
        !window.location.hash && role === "MANAGER" ? { page: "citywide" } : parseHash(window.location.hash));
    const { city, connected, updatedAt, incidents, alerts } = useCityData();
    const [theme, setTheme] = useState<Theme>(initialTheme);
    const themeValue = useMemo(() => ({
        theme,
        toggle: () => setTheme(t => {
            const next = t === "dark" ? "light" : "dark";
            saveTheme(next);
            return next;
        }),
    }), [theme]);

    useEffect(() => {
        const onHash = () => {
            setRoute(parseHash(window.location.hash));
            window.scrollTo({ top: 0 });
        };
        window.addEventListener("hashchange", onHash);
        return () => window.removeEventListener("hashchange", onHash);
    }, []);

    const openCount = incidents.filter(i => i.open).length;
    const alertCount = alerts.filter(a => a.open).length;
    const classic = route.page === "soc" || route.page === "classic" || route.page === "management";

    let page: React.ReactNode;
    switch (route.page) {
        case "open": page = <OpenIncidents />; break;
        case "closed": page = <ClosedIncidents />; break;
        case "incident": page = <IncidentDetails id={route.id} />; break;
        case "alerts": page = <Alerts />; break;
        case "assets": page = <CityAssets />; break;
        case "recovery": page = <Recovery />; break;
        case "analytics": page = <Analytics />; break;
        case "monitoring": page = <Monitoring />; break;
        case "prioritization": page = <Prioritization />; break;
        case "logs": page = <LiveLogs />; break;
        case "story": page = <IncidentStory id={route.id} />; break;
        case "soc": page = role === "ANALYST" || role === "SYSTEM_ADMIN" ? socView : <Overview />; break;
        case "citywide": page = <CityWide />; break;
        case "tasks": page = <FieldTasks />; break;
        case "classic": page = <CityDashboard />; break;
        case "management": page = <ManagementPanel user={user} />; break;
        default: page = <Overview />;
    }

    return (
        <ThemeContext.Provider value={themeValue}>
        <div className={`min-h-screen p-4 ${
            theme === "dark"
                ? classic ? "bg-[#0b1220] text-slate-200" : "theme-dark bg-page text-slate-800"
                : "bg-page text-slate-800"
        }`}>
            <Header userId={userId} roleLabel={ROLE_TEXT[role]?.label ?? role} connected={connected} updatedAt={updatedAt} alertCount={alertCount} onLogout={onLogout}
                theme={theme} onToggleTheme={themeValue.toggle} />
            <div className="mt-4 flex flex-col gap-4 lg:flex-row-reverse">
                <aside className="lg:w-64 lg:shrink-0">
                    <Sidebar current={route} openCount={openCount} alertCount={alertCount} />
                </aside>
                <main className="min-w-0 flex-1">
                    {classic
                        ? <div className="overflow-hidden rounded-2xl">{page}</div>
                        : city
                            ? <><RoleBanner role={role} /><SectionTabs current={route} />{page}</>
                            : (
                                <div className="flex flex-col items-center gap-3 rounded-2xl border border-slate-200 bg-card p-16 text-slate-500">
                                    <LoaderCircle className="animate-spin text-recovery" />
                                    {connected ? "Loading city data..." : "Waiting for the backend (is it running with SIMULATION_ENABLED=true?)"}
                                </div>
                            )}
                </main>
            </div>
        </div>
        </ThemeContext.Provider>
    );
}


// Tells an operator / city manager what their role can and cannot do here.
function RoleBanner({ role }: { role: string }) {
    const text = ROLE_TEXT[role];
    if (!text?.cannot) return null;
    return (
        <div className="mb-4 rounded-xl border border-blue-200 bg-blue-50 px-4 py-2.5 text-sm text-recovery">
            <span className="font-semibold">Signed in as {text.label}.</span> {text.can} {text.cannot}
        </div>
    );
}
