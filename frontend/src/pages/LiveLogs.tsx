import { useEffect, useState } from "react";
import { Radar, ScrollText } from "lucide-react";

import { authFetch } from "../auth/auth";
import { navigate } from "../app/cityData";
import { Badge, Card, Empty, PageTitle, StatCard } from "../components/ui";


// Raw city logs shipped by simulator/city_log_attack.py and the detections
// the backend's log pipeline (backend/city/city_log_pipeline.py) derived
// from them. Nothing here is pre-labelled: lines are raw syslog.

type LogLine = {
    received_at: string;
    raw: string;
    host: string | null;
    asset_id: string | null;
    program: string | null;
    detections: string[];
};

type Detection = {
    rule: string;
    title: string;
    mitre: string | null;
    asset_id: string;
    event_type: string;
    source_ip: string | null;
    risk_score: number;
    risk_level: string;
    incident_id: string | null;
    evidence: string;
    timestamp: string;
};

type LogFeed = {
    stats: { lines_received: number; lines_parsed: number; lines_unparsed: number; detections: number; by_host: Record<string, number> };
    recent_lines: LogLine[];
    detections: Detection[];
};

const LEVEL: Record<string, string> = {
    CRITICAL: "bg-red-100 text-red-700",
    HIGH: "bg-orange-100 text-orange-700",
    MEDIUM: "bg-amber-100 text-amber-700",
    LOW: "bg-slate-100 text-slate-600",
};


export default function LiveLogs() {
    const [feed, setFeed] = useState<LogFeed | null>(null);
    const [error, setError] = useState<string | null>(null);
    const [onlyHits, setOnlyHits] = useState(false);

    useEffect(() => {
        let alive = true;
        async function load() {
            try {
                const r = await authFetch("/api/city/simulation/logs?limit=250");
                if (!r.ok) throw new Error(`HTTP ${r.status}`);
                const data = await r.json();
                if (alive) { setFeed(data); setError(null); }
            } catch (e) {
                if (alive) setError(String(e));
            }
        }
        load();
        const id = window.setInterval(load, 2000);
        return () => { alive = false; window.clearInterval(id); };
    }, []);

    const lines = (feed?.recent_lines || []).slice().reverse()
        .filter(l => !onlyHits || l.detections.length > 0);
    const detections = (feed?.detections || []).slice().reverse();

    return (
        <>
            <PageTitle title="Live Logs"
                subtitle="Raw logs from city systems and what SentinelFlow detected in them. Run simulator/city_log_attack.py to start the feed." />

            {error && <p className="mb-4 rounded-lg bg-red-50 p-3 text-sm text-red-700">Could not load the log feed: {error}</p>}

            <div className="mb-5 grid grid-cols-2 gap-4 lg:grid-cols-4">
                <StatCard label="Raw lines received" value={feed?.stats.lines_received ?? 0} icon={<ScrollText />} color="text-ink" />
                <StatCard label="Parsed" value={feed?.stats.lines_parsed ?? 0} icon={<ScrollText />} color="text-healthy" />
                <StatCard label="City systems logging" value={Object.keys(feed?.stats.by_host || {}).length} icon={<ScrollText />} color="text-recovery" />
                <StatCard label="Detections" value={feed?.stats.detections ?? 0} icon={<Radar />} color="text-red-600" />
            </div>

            <div className="grid grid-cols-1 gap-5 xl:grid-cols-5">
                <Card title="Detections from logs" icon={<Radar size={18} />} className="xl:col-span-2">
                    {detections.length === 0 ? <Empty text="No detections yet." /> : (
                        <div className="flex max-h-[640px] flex-col gap-3 overflow-y-auto pr-1">
                            {detections.map((d, i) => (
                                <div key={i} className="rounded-xl border border-slate-200 p-3">
                                    <div className="mb-1 flex flex-wrap items-center gap-2">
                                        <Badge className={LEVEL[d.risk_level] || LEVEL.LOW}>{d.risk_level} {d.risk_score}</Badge>
                                        <span className="font-mono text-xs text-slate-500">{d.rule}</span>
                                        <span className="font-mono text-xs text-slate-400">{d.asset_id}</span>
                                        <span className="ml-auto font-mono text-xs text-slate-400">{new Date(d.timestamp).toLocaleTimeString()}</span>
                                    </div>
                                    <p className="text-sm font-medium text-ink">{d.title}</p>
                                    {d.mitre && <p className="mt-1 text-xs text-slate-500">MITRE {d.mitre}</p>}
                                    <p className="mt-2 break-all rounded bg-slate-50 p-2 font-mono text-[11px] text-slate-500">{d.evidence}</p>
                                    {d.incident_id && (
                                        <button onClick={() => navigate({ page: "incident", id: d.incident_id! })}
                                            className="mt-2 text-xs font-semibold text-recovery hover:underline">
                                            Open incident {d.incident_id.slice(0, 8)}
                                        </button>
                                    )}
                                </div>
                            ))}
                        </div>
                    )}
                </Card>

                <Card title="Raw log stream" icon={<ScrollText size={18} />} className="xl:col-span-3"
                    right={<label className="flex items-center gap-2 text-sm text-slate-600">
                        <input type="checkbox" checked={onlyHits} onChange={e => setOnlyHits(e.target.checked)} className="accent-recovery" />
                        Only lines that triggered a rule
                    </label>}>
                    {lines.length === 0 ? <Empty text="No logs received yet." /> : (
                        <div className="max-h-[640px] overflow-y-auto rounded-lg bg-[#0b1220] p-3 font-mono text-[11px] leading-5">
                            {lines.map((l, i) => (
                                <div key={i} className={l.detections.length ? "text-red-300" : "text-slate-400"}>
                                    {l.detections.length > 0 && <span className="mr-2 rounded bg-red-500/20 px-1 text-red-300">{l.detections.join(",")}</span>}
                                    {l.raw}
                                </div>
                            ))}
                        </div>
                    )}
                </Card>
            </div>
        </>
    );
}
