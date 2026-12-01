import {
    Camera,
    Droplets,
    RadioTower,
    Server,
    TrafficCone,
    Thermometer,
    Video,
    Zap
} from "lucide-react";

import { useTheme } from "../app/theme";
import { ASSET_PLACES as PLACES, isAvailable, stageOf } from "../recovery/recoveryModel";
import type { CityAsset, RecoveryStage } from "../recovery/recoveryModel";




const ICONS: Record<string, typeof Server> = {
    MUNICIPAL_IT: Server,
    TRAFFIC: TrafficCone,
    CCTV: Camera,
    IOT: RadioTower,
    WATER: Droplets,
    POWER: Zap,
};

const STAGE_COLOR: Record<RecoveryStage, { fill: string; label: string }> = {
    HEALTHY: { fill: "#16A34A", label: "Healthy" },
    RECOVERED: { fill: "#16A34A", label: "Recovered" },
    AT_RISK: { fill: "#EA580C", label: "Under attack" },
    OUTAGE: { fill: "#DC2626", label: "Service down" },
    CONTAINED: { fill: "#2563EB", label: "Contained / on backup" },
};



export default function RecoveryCityMap({
    assets,
    onSelect,
    selected,
}: {
    assets: CityAsset[];
    onSelect?: (assetId: string) => void;
    selected?: string | null;
}) {
    const { theme } = useTheme();
    const dark = theme === "dark";
    const m = dark
        ? { block: "#0d1628", lot: "#111c2e", road: "#1c2a42", river: "#16365c", street: "#4b5d78", node: "#0b1220", label: "#e2e8f0", halo: "#0b1220" }
        : { block: "#e2e8f0", lot: "#f1f5f9", road: "#ffffff", river: "#bfdbfe", street: "#94a3b8", node: "#ffffff", label: "#172E49", halo: "#f1f5f9" };
    const index = new Map(assets.map(a => [a.asset_id, a]));

    const links = assets.flatMap(a =>
        a.dependencies
            .filter(d => PLACES[d] && PLACES[a.asset_id])
            .map(d => ({ from: d, to: a.asset_id, up: isAvailable(d, index) }))
    );

    return (
        <div>
            <div className="relative overflow-hidden rounded-lg border border-slate-200 bg-slate-50">
                <svg viewBox="0 0 1000 520" className="block h-auto w-full">
                    <defs>
                        <pattern id="blocks" width="60" height="60" patternUnits="userSpaceOnUse">
                            <rect width="60" height="60" fill={m.block} />
                            <rect x="6" y="6" width="48" height="48" rx="4" fill={m.lot} />
                        </pattern>
                        <filter id="glow" x="-50%" y="-50%" width="200%" height="200%">
                            <feGaussianBlur stdDeviation="6" result="b" />
                            <feMerge><feMergeNode in="b" /><feMergeNode in="SourceGraphic" /></feMerge>
                        </filter>
                    </defs>

                    {/* City blocks, river, main roads */}
                    <rect width="1000" height="520" fill="url(#blocks)" />
                    <path d="M -10 485 C 200 450, 380 520, 560 470 S 860 500, 1010 440" stroke={m.river} strokeWidth="26" fill="none" opacity="0.9" />
                    <path d="M 0 250 H 1000" stroke={m.road} strokeWidth="14" />
                    <path d="M 500 0 V 520" stroke={m.road} strokeWidth="14" />
                    <path d="M 0 360 L 1000 120" stroke={m.road} strokeWidth="9" />
                    <path d="M 120 0 V 520" stroke={m.road} strokeWidth="8" />
                    <text x="20" y="242" fill={m.street} fontSize="12" letterSpacing="2">MAIN ST</text>
                    <text x="508" y="20" fill={m.street} fontSize="12" letterSpacing="2">HERZL AVE</text>

                    {/* Network links (dependencies) */}
                    {links.map(l => {
                        const a = PLACES[l.from];
                        const b = PLACES[l.to];
                        return (
                            <line
                                key={l.from + l.to}
                                x1={a.x} y1={a.y} x2={b.x} y2={b.y}
                                stroke={l.up ? "#2563EB" : "#DC2626"}
                                strokeOpacity={l.up ? 0.4 : 0.75}
                                strokeWidth={2}
                                strokeDasharray="6 6"
                                className={l.up ? "map-flow" : ""}
                            />
                        );
                    })}

                    {/* Assets */}
                    {assets.map(asset => {
                        const p = PLACES[asset.asset_id];
                        if (!p) return null;
                        const stage = stageOf(asset);
                        const color = STAGE_COLOR[stage].fill;
                        const alarm = stage === "AT_RISK" || stage === "OUTAGE";
                        const Icon = asset.asset_type === "CCTV" && asset.asset_id === "CAM-002"
                            ? Video
                            : asset.asset_type === "IOT" && asset.asset_id === "IOT-002"
                                ? Thermometer
                                : ICONS[asset.asset_type] ?? Server;
                        const r = 18 + asset.criticality * 2;
                        const isSel = selected === asset.asset_id;
                        return (
                            <g
                                key={asset.asset_id}
                                transform={`translate(${p.x} ${p.y})`}
                                onClick={() => onSelect?.(asset.asset_id)}
                                className="cursor-pointer"
                            >
                                {alarm && (
                                    <circle r={r} fill="none" stroke={color} strokeWidth="3" className="map-ping" />
                                )}
                                <circle r={r + 6} fill={color} opacity="0.15" filter="url(#glow)" />
                                <circle r={r} fill={m.node} stroke={color} strokeWidth={isSel ? 5 : 3} />
                                <Icon x={-11} y={-11} width={22} height={22} color={color} />
                                {asset.backup_active && (
                                    <g transform={`translate(${r - 4} ${-r + 4})`}>
                                        <circle r="9" fill="#2563EB" />
                                        <text y="4" textAnchor="middle" fontSize="11" fontWeight="700" fill="white">B</text>
                                    </g>
                                )}
                                <text y={r + 18} textAnchor="middle" fontSize="13" fontWeight="700" stroke={m.halo} strokeWidth="4" paintOrder="stroke" fill={m.label}>{asset.name}</text>
                                <text y={r + 33} textAnchor="middle" fontSize="11" fontWeight="600" fill={color} stroke={m.halo} strokeWidth="3" paintOrder="stroke">
                                    {STAGE_COLOR[stage].label}{asset.risk_score ? ` · risk ${asset.risk_score}` : ""}
                                </text>
                            </g>
                        );
                    })}
                </svg>
            </div>

            <div className="mt-3 flex flex-wrap gap-4 text-xs text-slate-500">
                {(["HEALTHY", "AT_RISK", "OUTAGE", "CONTAINED", "RECOVERED"] as RecoveryStage[]).map(s => (
                    <span key={s} className="flex items-center gap-1.5">
                        <span className="h-2.5 w-2.5 rounded-full" style={{ background: STAGE_COLOR[s].fill }} />
                        {STAGE_COLOR[s].label}
                    </span>
                ))}
                <span className="flex items-center gap-1.5">
                    <span className="inline-block w-5 border-t-2 border-dashed border-recovery/60" /> network link
                </span>
                <span className="flex items-center gap-1.5">
                    <span className="inline-block w-5 border-t-2 border-dashed border-critical" /> broken dependency
                </span>
            </div>
        </div>
    );
}
