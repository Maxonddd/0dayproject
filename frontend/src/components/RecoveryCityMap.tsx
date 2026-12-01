import {
    Camera,
    Droplets,
    RadioTower,
    Server,
    TrafficCone,
    Thermometer,
    Video
} from "lucide-react";

import { ASSET_PLACES as PLACES, isAvailable, stageOf } from "../recovery/recoveryModel";
import type { CityAsset, RecoveryStage } from "../recovery/recoveryModel";




const ICONS: Record<string, typeof Server> = {
    MUNICIPAL_IT: Server,
    TRAFFIC: TrafficCone,
    CCTV: Camera,
    IOT: RadioTower,
    WATER: Droplets,
};

const STAGE_COLOR: Record<RecoveryStage, { fill: string; label: string }> = {
    HEALTHY: { fill: "#10b981", label: "Healthy" },
    RECOVERED: { fill: "#34d399", label: "Recovered" },
    AT_RISK: { fill: "#f59e0b", label: "Under attack" },
    OUTAGE: { fill: "#ef4444", label: "Service down" },
    CONTAINED: { fill: "#38bdf8", label: "Contained / on backup" },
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
    const index = new Map(assets.map(a => [a.asset_id, a]));

    const links = assets.flatMap(a =>
        a.dependencies
            .filter(d => PLACES[d] && PLACES[a.asset_id])
            .map(d => ({ from: d, to: a.asset_id, up: isAvailable(d, index) }))
    );

    return (
        <div>
            <div className="relative overflow-hidden rounded-lg border border-slate-800 bg-[#070c16]">
                <svg viewBox="0 0 1000 520" className="block h-auto w-full">
                    <defs>
                        <pattern id="blocks" width="60" height="60" patternUnits="userSpaceOnUse">
                            <rect width="60" height="60" fill="#0a1120" />
                            <rect x="6" y="6" width="48" height="48" rx="4" fill="#0d1628" />
                        </pattern>
                        <filter id="glow" x="-50%" y="-50%" width="200%" height="200%">
                            <feGaussianBlur stdDeviation="6" result="b" />
                            <feMerge><feMergeNode in="b" /><feMergeNode in="SourceGraphic" /></feMerge>
                        </filter>
                    </defs>

                    {/* City blocks, river, main roads */}
                    <rect width="1000" height="520" fill="url(#blocks)" />
                    <path d="M -10 485 C 200 450, 380 520, 560 470 S 860 500, 1010 440" stroke="#0e3a5c" strokeWidth="26" fill="none" opacity="0.8" />
                    <path d="M 0 250 H 1000" stroke="#1a2438" strokeWidth="14" />
                    <path d="M 500 0 V 520" stroke="#1a2438" strokeWidth="14" />
                    <path d="M 0 360 L 1000 120" stroke="#162033" strokeWidth="9" />
                    <path d="M 120 0 V 520" stroke="#162033" strokeWidth="8" />
                    <text x="20" y="242" fill="#334155" fontSize="12" letterSpacing="2">MAIN ST</text>
                    <text x="508" y="20" fill="#334155" fontSize="12" letterSpacing="2">HERZL AVE</text>

                    {/* Network links (dependencies) */}
                    {links.map(l => {
                        const a = PLACES[l.from];
                        const b = PLACES[l.to];
                        return (
                            <line
                                key={l.from + l.to}
                                x1={a.x} y1={a.y} x2={b.x} y2={b.y}
                                stroke={l.up ? "#22d3ee" : "#ef4444"}
                                strokeOpacity={l.up ? 0.35 : 0.7}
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
                                <circle r={r} fill="#0b1220" stroke={color} strokeWidth={isSel ? 5 : 3} />
                                <Icon x={-11} y={-11} width={22} height={22} color={color} />
                                {asset.backup_active && (
                                    <g transform={`translate(${r - 4} ${-r + 4})`}>
                                        <circle r="9" fill="#0369a1" />
                                        <text y="4" textAnchor="middle" fontSize="11" fontWeight="700" fill="white">B</text>
                                    </g>
                                )}
                                <text y={r + 18} textAnchor="middle" fontSize="13" fontWeight="600" fill="#e2e8f0">{asset.name}</text>
                                <text y={r + 33} textAnchor="middle" fontSize="11" fill={color}>
                                    {STAGE_COLOR[stage].label}{asset.risk_score ? ` · risk ${asset.risk_score}` : ""}
                                </text>
                            </g>
                        );
                    })}
                </svg>
            </div>

            <div className="mt-3 flex flex-wrap gap-4 text-xs text-slate-400">
                {(["HEALTHY", "AT_RISK", "OUTAGE", "CONTAINED", "RECOVERED"] as RecoveryStage[]).map(s => (
                    <span key={s} className="flex items-center gap-1.5">
                        <span className="h-2.5 w-2.5 rounded-full" style={{ background: STAGE_COLOR[s].fill }} />
                        {STAGE_COLOR[s].label}
                    </span>
                ))}
                <span className="flex items-center gap-1.5">
                    <span className="inline-block w-5 border-t-2 border-dashed border-cyan-400/60" /> network link
                </span>
                <span className="flex items-center gap-1.5">
                    <span className="inline-block w-5 border-t-2 border-dashed border-red-500" /> broken dependency
                </span>
            </div>
        </div>
    );
}
