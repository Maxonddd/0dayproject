import { Building2, Database, Filter, Gauge, HardHat, Layers, MapPinned, Users } from "lucide-react";

import { useIntegration } from "../app/useIntegration";
import { Badge, Card, PageTitle, StatCard } from "../components/ui";


interface Group {
    name: string;
    systems: number;
    healthy: number;
    at_risk: number;
    down: number;
    residents_served: number;
    residents_affected: number;
    status: "healthy" | "at_risk" | "down";
    assets: { asset_id: string; name: string; state: "healthy" | "at_risk" | "down" }[];
}

interface Overview {
    continuity_score: number;
    residents_total: number;
    residents_affected: number;
    systems: { total: number; down: number; at_risk: number };
    districts: Group[];
    sectors: Group[];
    incidents: { open: number; total: number; false_alarms_filtered: number; by_verification: Record<string, number> };
    field_tasks: { open: number; done: number };
    ingest: {
        lines_received?: number;
        detections?: number;
        lines_per_second_now?: number;
        capacity_lines_per_second?: number | null;
        hosts?: number;
        events: number;
    };
}

const STATE = {
    healthy: { box: "border-green-200 bg-green-50", text: "text-healthy", dot: "bg-healthy", label: "Normal" },
    at_risk: { box: "border-amber-200 bg-amber-50", text: "text-warning", dot: "bg-warning", label: "At risk" },
    down: { box: "border-red-200 bg-red-50", text: "text-critical", dot: "bg-critical", label: "Service down" },
};

const fmt = (n: number | null | undefined) => n === null || n === undefined ? "—" : n.toLocaleString("en-US");


// Macro view for the city manager: the whole city by district and service,
// how many residents are affected, how much data flows in, and how many
// alarms were filtered out as false before anyone acted on them.
export default function CityWide() {
    const { data, error } = useIntegration<[Overview]>(["city-overview?mode=simulation"]);
    const o = data?.[0];

    return (
        <>
            <PageTitle title="City-wide view" subtitle="The whole city at a glance: districts, services, residents affected, and the data flowing in" />
            {error && <div className="mb-4 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-warning">{error}</div>}
            {o && (
                <>
                    <div className="grid grid-cols-2 gap-4 xl:grid-cols-4">
                        <StatCard label="Residents affected now" value={fmt(o.residents_affected)} icon={<Users size={22} />}
                            color={o.residents_affected ? "text-critical" : "text-healthy"} sub={`of ~${fmt(o.residents_total)} residents`} />
                        <StatCard label="City continuity" value={`${o.continuity_score}%`} icon={<Gauge size={22} />}
                            color={o.continuity_score >= 100 ? "text-healthy" : "text-recovery"}
                            sub={`${o.systems.down} down · ${o.systems.at_risk} at risk · ${o.systems.total} systems`} />
                        <StatCard label="Open incidents" value={o.incidents.open} icon={<Layers size={22} />}
                            color={o.incidents.open ? "text-critical" : "text-healthy"}
                            sub={Object.entries(o.incidents.by_verification).map(([k, v]) => `${v} ${k.replaceAll("_", " ").toLowerCase()}`).join(" · ") || "none"} />
                        <StatCard label="False alarms filtered" value={o.incidents.false_alarms_filtered} icon={<Filter size={22} />}
                            color="text-slate-600" sub="Not acted on: verified as false first" />
                    </div>

                    <div className="mt-5 grid gap-5 xl:grid-cols-2">
                        <Card title="Districts" icon={<MapPinned size={18} />}>
                            <GroupGrid groups={o.districts} suffix="district" />
                        </Card>
                        <Card title="City services" icon={<Building2 size={18} />}>
                            <GroupGrid groups={o.sectors} />
                        </Card>
                    </div>

                    <div className="mt-5 grid gap-5 xl:grid-cols-2">
                        <Card title="Data flowing in" icon={<Database size={18} />}>
                            <div className="grid grid-cols-2 gap-3 text-sm sm:grid-cols-3">
                                <Metric label="Log lines received" value={fmt(o.ingest.lines_received)} />
                                <Metric label="Lines / second now" value={fmt(o.ingest.lines_per_second_now)} />
                                <Metric label="Pipeline capacity" value={o.ingest.capacity_lines_per_second ? `${fmt(o.ingest.capacity_lines_per_second)}/s` : "—"} />
                                <Metric label="Detections" value={fmt(o.ingest.detections)} />
                                <Metric label="Security events" value={fmt(o.ingest.events)} />
                                <Metric label="Devices reporting" value={fmt(o.ingest.hosts)} />
                            </div>
                            <p className="mt-3 text-xs text-slate-500">
                                Capacity is measured on this machine (one process). The pipeline is stateless per district, so a real
                                city runs one pipeline per district behind a message queue and only the incidents reach the SOC
                                (see docs/SCALE.md and scripts/scale_benchmark.py).
                            </p>
                        </Card>
                        <Card title="Field work" icon={<HardHat size={18} />}>
                            <div className="grid grid-cols-2 gap-3 text-sm">
                                <Metric label="Open field tasks" value={fmt(o.field_tasks.open)} />
                                <Metric label="Finished field tasks" value={fmt(o.field_tasks.done)} />
                            </div>
                            <a href="#/tasks" className="mt-3 inline-block text-sm font-medium text-recovery hover:underline">Field tasks →</a>
                        </Card>
                    </div>
                </>
            )}
        </>
    );
}

function Metric({ label, value }: { label: string; value: React.ReactNode }) {
    return (
        <div className="rounded-xl border border-slate-200 px-3 py-2">
            <p className="text-xl font-bold text-ink">{value}</p>
            <p className="text-xs text-slate-500">{label}</p>
        </div>
    );
}

function GroupGrid({ groups, suffix }: { groups: Group[]; suffix?: string }) {
    return (
        <div className="grid gap-3 sm:grid-cols-2">
            {groups.map(g => {
                const st = STATE[g.status];
                return (
                    <div key={g.name} className={`rounded-xl border p-3 ${st.box}`}>
                        <div className="flex items-center justify-between gap-2">
                            <p className="font-semibold text-ink">{g.name}{suffix ? ` ${suffix}` : ""}</p>
                            <Badge className={`bg-card ${st.text}`}>{st.label}</Badge>
                        </div>
                        <p className="mt-1 text-xs text-slate-500">
                            {g.healthy}/{g.systems} systems normal{g.residents_affected ? ` · ~${fmt(g.residents_affected)} residents affected` : ` · serves ~${fmt(g.residents_served)}`}
                        </p>
                        <div className="mt-2 flex flex-wrap gap-1">
                            {g.assets.map(a => (
                                <span key={a.asset_id} title={a.name} className="flex items-center gap-1 rounded-md bg-card px-1.5 py-0.5 text-[11px] text-slate-600">
                                    <span className={`h-1.5 w-1.5 rounded-full ${STATE[a.state].dot}`} />{a.asset_id}
                                </span>
                            ))}
                        </div>
                    </div>
                );
            })}
        </div>
    );
}
