import { useState } from "react";
import { Activity, AlertCircle, Bell, CheckCircle2, Map as MapIcon, Server } from "lucide-react";

import { navigate, useCityData } from "../app/cityData";
import { useNow } from "../app/useNow";
import { cityState, percentColor } from "../app/incidents";
import IncidentCard from "../components/IncidentCard";
import AssetDetailPanel from "../components/AssetDetailPanel";
import RecoveryCityMap from "../components/RecoveryCityMap";
import { Card, CityStateBanner, Empty, PageTitle, ProgressBar, StatCard } from "../components/ui";
import { serviceRestoration } from "../recovery/recoveryModel";


export default function Overview() {
    const { city, incidents, alerts } = useCityData();
    const now = useNow();
    const [selected, setSelected] = useState<string | null>(null);
    if (!city) return null;

    const open = incidents.filter(i => i.open);
    const closed = incidents.filter(i => !i.open);
    const newAlerts = alerts.filter(a => a.open);
    const continuity = city.continuity.continuity_score;
    const services = serviceRestoration(city);
    const state = cityState(city, incidents);

    return (
        <>
            <PageTitle title="City Overview" subtitle="Live situation picture of the smart city's critical services" />
            <CityStateBanner {...state} continuity={continuity} />

            <div className="grid grid-cols-2 gap-4 xl:grid-cols-4">
                <StatCard label="Closed Incidents" value={closed.length} color="text-healthy"
                    icon={<CheckCircle2 size={22} />} onClick={() => navigate({ page: "closed" })} />
                <StatCard label="Open Incidents" value={open.length} color={open.length ? "text-critical" : "text-healthy"}
                    icon={<AlertCircle size={22} />} onClick={() => navigate({ page: "open" })} />
                <StatCard label="City Continuity" value={`${continuity}%`}
                    color={continuity >= 100 ? "text-healthy" : "text-recovery"}
                    icon={<Activity size={22} />} onClick={() => navigate({ page: "recovery" })} />
                <StatCard label="New Alerts" value={newAlerts.length} color={newAlerts.length ? "text-warning" : "text-healthy"}
                    icon={<Bell size={22} />} onClick={() => navigate({ page: "alerts" })} />
            </div>

            <div className="mt-5 grid grid-cols-1 gap-5 xl:grid-cols-5">
                <Card title="Infrastructure Status" icon={<Server size={18} />} className="xl:col-span-2">
                    <div className="space-y-4">
                        {services.map(s => {
                            const c = percentColor(s.percent);
                            return (
                                <div key={s.service}>
                                    <div className="mb-1 flex justify-between text-sm">
                                        <span className="font-medium text-slate-700">{s.label}</span>
                                        <span className={`font-semibold ${c.text}`}>{s.percent}%</span>
                                    </div>
                                    <ProgressBar percent={s.percent} bar={c.bar} />
                                    <p className="mt-0.5 text-xs text-slate-400">
                                        {s.available}/{s.total} systems up{s.onBackup ? ` · ${s.onBackup} on backup` : ""}
                                    </p>
                                </div>
                            );
                        })}
                    </div>
                </Card>

                <Card title="City Map" icon={<MapIcon size={18} />} className="xl:col-span-3"
                    right={<a href="#/assets" className="text-sm font-medium text-recovery hover:underline">All assets →</a>}>
                    <RecoveryCityMap assets={city.assets} selected={selected} onSelect={setSelected} />
                </Card>
            </div>

            <Card title="Recent Incidents" className="mt-5"
                right={<a href="#/incidents/open" className="text-sm font-medium text-recovery hover:underline">View all →</a>}>
                {incidents.length === 0
                    ? <Empty text="No incidents detected yet." />
                    : incidents.slice(0, 5).map(i => <IncidentCard key={i.incident.incident_id} incident={i} compact now={now} />)}
            </Card>

            {selected && (
                <AssetDetailPanel
                    city={city}
                    assetId={selected}
                    onSelect={setSelected}
                    onClose={() => setSelected(null)}
                />
            )}
        </>
    );
}
