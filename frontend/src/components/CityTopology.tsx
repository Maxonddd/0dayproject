import {
    Network,
    Server,
    Camera,
    RadioTower,
    TrafficCone,
    Droplets,
    Zap
} from "lucide-react";


interface CityAsset {
    asset_id: string;
    name: string;
    asset_type: string;
    criticality: number;
    dependencies: string[];
    operational_status: string;
    security_status: string;
    risk_score: number;
    isolated: boolean;
    backup_available: boolean;
    backup_active: boolean;
}


interface CityTopologyProps {
    unavailableAssets: string[];
    assets: CityAsset[];
    onAssetSelect: (assetId: string) => void;
}


const positions: Record<string, { x: number; y: number }> = {
    "IT-001":  { x: 500, y: 65 },

    "TRF-001": { x: 125, y: 245 },
    "CAM-001": { x: 375, y: 245 },
    "IOT-001": { x: 625, y: 245 },
    "WTR-001": { x: 875, y: 245 },

    "TRF-002": { x: 125, y: 425 },
    "CAM-002": { x: 375, y: 425 },
    "IOT-002": { x: 625, y: 425 },
    "PWR-001": { x: 875, y: 425 }
};


function getRiskColor(score: number) {

    if (score >= 85) return "#ef4444";

    if (score >= 65) return "#f87171";

    if (score >= 30) return "#fbbf24";

    return "#34d399";
}


function getRiskLevel(score: number) {

    if (score >= 85) return "CRITICAL";

    if (score >= 65) return "HIGH";

    if (score >= 30) return "MEDIUM";

    return "LOW";
}


function getAssetIcon(type: string) {

    switch (type) {

        case "TRAFFIC":
            return TrafficCone;

        case "CCTV":
            return Camera;

        case "IOT":
            return RadioTower;

        case "WATER":
            return Droplets;

        case "POWER":
            return Zap;

        default:
            return Server;
    }
}


export default function CityTopology({
    assets,
    onAssetSelect,
    unavailableAssets
}: CityTopologyProps) {

    return (

        <section className="mt-8 rounded-xl border border-slate-800 bg-[#111827] p-6">

            <div className="mb-2 flex items-center gap-3">

                <Network
                    size={25}
                    className="text-cyan-400"
                />

                <h2 className="text-xl font-bold">
                    City Infrastructure Topology
                </h2>

            </div>

            <p className="mb-6 text-sm text-slate-400">
                Real-time infrastructure risk and dependency visualization.
                Select an asset to investigate.
            </p>


            <div className="overflow-x-auto">

                <svg
                    viewBox="0 0 1000 500"
                    className="w-full min-w-[800px]"
                >

                    {/* Dependency Connections */}

                    {assets.map(asset => {

                        const target =
                            positions[asset.asset_id];

                        if (!target) return null;

                        return asset.dependencies.map(
                            dependency => {

                                const source =
                                    positions[dependency];

                                if (!source) return null;

                                if (!assets.some(
                                    item =>
                                        item.asset_id === dependency
                                )) return null;

                                const middleY =
                                    (source.y + target.y) / 2;

                                return (

                                    <path
                                        key={`${dependency}-${asset.asset_id}`}
                                        d={`
                                            M ${source.x} ${source.y + 58}
                                            V ${middleY}
                                            H ${target.x}
                                            V ${target.y - 58}
                                        `}
                                        stroke="#475569"
                                        strokeWidth={2}
                                        fill="none"
                                    />

                                );
                            }
                        );
                    })}


                    {/* Infrastructure Nodes */}

                    {assets.map(asset => {

                        const position =
                            positions[asset.asset_id];

                        if (!position) return null;

                        const color =
                            getRiskColor(asset.risk_score);

                        const unavailable =
                            unavailableAssets.includes(asset.asset_id);

                        const AssetIcon =
                            getAssetIcon(asset.asset_type);

                        return (

                            <g
                                key={asset.asset_id}
                                transform={`translate(${position.x}, ${position.y})`}
                                className="cursor-pointer hover:opacity-80 transition"
                                role="button"
                                tabIndex={0}
                                aria-label={`Investigate ${asset.name}`}
                                onClick={() =>
                                    onAssetSelect(asset.asset_id)
                                }
                                onKeyDown={event => {

                                    if (
                                        event.key === "Enter" ||
                                        event.key === " "
                                    ) {

                                        event.preventDefault();

                                        onAssetSelect(asset.asset_id);
                                    }
                                }}
                            >

                                <rect
                                    x={-112}
                                    y={-58}
                                    width={224}
                                    height={116}
                                    rx={12}
                                    fill="#090e19"
                                    stroke={color}
                                    strokeWidth={2}
                                />

                                <AssetIcon
                                    x={-12}
                                    y={-49}
                                    width={24}
                                    height={24}
                                    color={color}
                                />

                                <text
                                    y={-10}
                                    textAnchor="middle"
                                    fontSize={11}
                                    fill="#94a3b8"
                                >
                                    {asset.asset_id}
                                </text>

                                <text
                                    y={9}
                                    textAnchor="middle"
                                    fontSize={12}
                                    fontWeight="bold"
                                    fill="#f1f5f9"
                                >
                                    {asset.name}
                                </text>

                                <text
                                    y={28}
                                    textAnchor="middle"
                                    fontSize={12}
                                    fontWeight="bold"
                                    fill={color}
                                >
                                    {getRiskLevel(asset.risk_score)}
                                    {" · "}
                                    {asset.risk_score}/100
                                </text>

                                <text
                                    y={45}
                                    textAnchor="middle"
                                    fontSize={10}
                                    fill={
                                        unavailable
                                            ? "#f87171"
                                            : asset.backup_active
                                            ? "#38bdf8"
                                            : asset.operational_status === "ONLINE"
                                                ? "#34d399"
                                                : "#f87171"
                                    }
                                >
                                    {unavailable && asset.operational_status !== "OFFLINE"
                                        ? "DEPENDENCY DOWN"
                                        : asset.operational_status}
                                    {asset.isolated
                                        ? " · ISOLATED"
                                        : ""}
                                </text>

                            </g>
                        );
                    })}

                </svg>

            </div>


            {/* Risk Legend */}

            <div className="mt-6 flex flex-wrap justify-center gap-6">

                <Legend
                    color="#34d399"
                    label="Low Risk"
                />

                <Legend
                    color="#fbbf24"
                    label="Medium Risk"
                />

                <Legend
                    color="#f87171"
                    label="High Risk"
                />

                <Legend
                    color="#ef4444"
                    label="Critical Risk"
                />

                <Legend
                    color="#38bdf8"
                    label="Backup Active"
                />

            </div>

        </section>
    );
}


function Legend({
    color,
    label
}: {
    color: string;
    label: string;
}) {

    return (

        <div className="flex items-center gap-2">

            <span
                className="h-3 w-3 rounded-full"
                style={{ backgroundColor: color }}
            />

            <span className="text-sm text-slate-400">
                {label}
            </span>

        </div>
    );
}