import { Activity, BarChart3, PieChart, Timer } from "lucide-react";
import {
    Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";

import { useCityData } from "../app/cityData";
import { chartColors, useTheme } from "../app/theme";
import { titleCase } from "../app/incidents";
import { Card, Empty, PageTitle } from "../components/ui";
import { average, formatDuration, SEVERITY_ORDER } from "../recovery/recoveryModel";


const SEV_COLOR = { CRITICAL: "#DC2626", HIGH: "#EA580C", MEDIUM: "#D97706", LOW: "#94a3b8" };

export default function Analytics() {
    const { city, incidents, alerts } = useCityData();
    const c = chartColors(useTheme().theme);
    const tooltip = {
        contentStyle: { borderRadius: 10, border: `1px solid ${c.tooltipBorder}`, background: c.tooltipBg, color: c.text, fontSize: 12 },
        itemStyle: { color: c.text },
        labelStyle: { color: c.text },
    };
    if (!city) return null;

    const continuity = (city.continuity_history || []).map(r => ({
        time: new Date(r.timestamp).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" }),
        score: r.continuity_score,
        reason: r.reason,
    }));
    const bySeverity = SEVERITY_ORDER.map(s => ({ name: s, value: alerts.filter(a => a.severity === s).length }));
    const typeCounts = new Map<string, number>();
    alerts.forEach(a => typeCounts.set(a.event_type, (typeCounts.get(a.event_type) || 0) + 1));
    const byType = [...typeCounts.entries()].map(([k, v]) => ({ name: titleCase(k), value: v })).sort((a, b) => b.value - a.value);
    const actions = city.action_history || [];
    const ok = actions.filter(a => a.success).length;

    const kpis = [
        ["Mean time to detect", formatDuration(average(incidents.map(i => i.timeToDetect)))],
        ["Mean time to contain", formatDuration(average(incidents.map(i => i.timeToContain)))],
        ["Mean time to recover", formatDuration(average(incidents.map(i => i.timeToRecover)))],
        ["Response actions OK", actions.length ? `${ok}/${actions.length}` : "—"],
        ["Total events", city.total_events],
    ];

    return (
        <>
            <PageTitle title="Analytics" subtitle="Success metrics: speed and accuracy of detect, contain and recover" />
            <div className="grid grid-cols-2 gap-4 lg:grid-cols-5">
                {kpis.map(([label, value]) => (
                    <div key={label as string} className="rounded-2xl border border-slate-200 bg-card p-4 shadow-sm">
                        <Timer size={16} className="text-recovery" />
                        <p className="mt-2 text-2xl font-bold text-ink">{value}</p>
                        <p className="text-xs text-slate-500">{label}</p>
                    </div>
                ))}
            </div>

            <Card className="mt-5" title="City continuity over time" icon={<Activity size={18} />}>
                {continuity.length < 2 ? <Empty text="Not enough history yet." /> : (
                    <div className="h-64">
                        <ResponsiveContainer width="100%" height="100%">
                            <AreaChart data={continuity} margin={{ top: 5, right: 10, left: -20, bottom: 0 }}>
                                <defs>
                                    <linearGradient id="cont" x1="0" y1="0" x2="0" y2="1">
                                        <stop offset="0%" stopColor={c.line} stopOpacity={0.25} />
                                        <stop offset="100%" stopColor={c.line} stopOpacity={0} />
                                    </linearGradient>
                                </defs>
                                <CartesianGrid stroke={c.grid} vertical={false} />
                                <XAxis dataKey="time" stroke={c.axis} fontSize={11} minTickGap={30} />
                                <YAxis domain={[0, 100]} stroke={c.axis} fontSize={11} unit="%" />
                                <Tooltip {...tooltip} formatter={v => [`${v}%`, "Continuity"]}
                                    labelFormatter={(l, p) => `${l} · ${p?.[0]?.payload?.reason ?? ""}`} />
                                <Area type="stepAfter" dataKey="score" stroke={c.line} strokeWidth={2} fill="url(#cont)" isAnimationActive={false} />
                            </AreaChart>
                        </ResponsiveContainer>
                    </div>
                )}
            </Card>

            <div className="mt-5 grid grid-cols-1 gap-5 xl:grid-cols-2">
                <Card title="Alerts by severity" icon={<PieChart size={18} />}>
                    <div className="h-56">
                        <ResponsiveContainer width="100%" height="100%">
                            <BarChart data={bySeverity} margin={{ top: 5, right: 10, left: -20, bottom: 0 }}>
                                <CartesianGrid stroke={c.grid} vertical={false} />
                                <XAxis dataKey="name" stroke={c.axis} fontSize={11} />
                                <YAxis allowDecimals={false} stroke={c.axis} fontSize={11} />
                                <Tooltip {...tooltip} cursor={{ fill: c.cursor }} />
                                <Bar dataKey="value" name="Alerts" radius={[6, 6, 0, 0]}>
                                    {bySeverity.map(d => <Cell key={d.name} fill={SEV_COLOR[d.name]} />)}
                                </Bar>
                            </BarChart>
                        </ResponsiveContainer>
                    </div>
                </Card>
                <Card title="Alerts by type" icon={<BarChart3 size={18} />}>
                    {byType.length === 0 ? <Empty text="No alerts yet." /> : (
                        <div className="h-56">
                            <ResponsiveContainer width="100%" height="100%">
                                <BarChart data={byType} layout="vertical" margin={{ top: 5, right: 10, left: 40, bottom: 0 }}>
                                    <CartesianGrid stroke={c.grid} horizontal={false} />
                                    <XAxis type="number" allowDecimals={false} stroke={c.axis} fontSize={11} />
                                    <YAxis type="category" dataKey="name" stroke={c.axis} fontSize={11} width={120} />
                                    <Tooltip {...tooltip} cursor={{ fill: c.cursor }} />
                                    <Bar dataKey="value" name="Alerts" fill={c.bar} radius={[0, 6, 6, 0]} />
                                </BarChart>
                            </ResponsiveContainer>
                        </div>
                    )}
                </Card>
            </div>
        </>
    );
}
