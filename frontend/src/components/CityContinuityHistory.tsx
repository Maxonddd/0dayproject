import {
    AreaChart,
    Area,
    XAxis,
    YAxis,
    CartesianGrid,
    Tooltip,
    ResponsiveContainer
} from "recharts";

import {
    Activity,
    TrendingUp,
    TrendingDown
} from "lucide-react";


interface ContinuityRecord {
    timestamp: string;
    continuity_score: number;
    unavailable_assets: string[];
    reason: string;
}


interface Props {
    history: ContinuityRecord[];
}


export default function CityContinuityHistory({
    history
}: Props) {

    if (!history.length) return null;

    const initial = history[0].continuity_score;

    const current =
        history[history.length - 1].continuity_score;

    const lowest = Math.min(
        ...history.map(
            record => record.continuity_score
        )
    );

    const improvement = current - lowest;

    const chartData = history.map((record, index) => ({
        ...record,
        index,
        time: new Date(
            record.timestamp
        ).toLocaleTimeString()
    }));

    return (

        <section className="mt-8 rounded-xl border border-slate-800 bg-[#111827] p-6">

            <div className="mb-2 flex items-center gap-3">

                <Activity className="text-cyan-400" />

                <h2 className="text-xl font-bold">
                    Operational Continuity History
                </h2>

            </div>

            <p className="mb-6 text-sm text-slate-400">
                Measured service availability throughout
                detection, containment and recovery.
            </p>

            <div className="mb-6 grid grid-cols-2 gap-4 xl:grid-cols-4">

                <Metric
                    title="Initial Continuity"
                    value={`${initial}%`}
                    color="text-cyan-400"
                />

                <Metric
                    title="Lowest Continuity"
                    value={`${lowest}%`}
                    color="text-red-400"
                />

                <Metric
                    title="Current Continuity"
                    value={`${current}%`}
                    color="text-emerald-400"
                />

                <Metric
                    title="Recovery Improvement"
                    value={`+${improvement.toFixed(2)} pp`}
                    color="text-emerald-400"
                />

            </div>

            <div className="h-[320px] w-full">

                <ResponsiveContainer
                    width="100%"
                    height="100%"
                >

                    <AreaChart data={chartData}>

                        <defs>

                            <linearGradient
                                id="continuityGradient"
                                x1="0"
                                y1="0"
                                x2="0"
                                y2="1"
                            >

                                <stop
                                    offset="0%"
                                    stopColor="#22d3ee"
                                    stopOpacity={0.35}
                                />

                                <stop
                                    offset="100%"
                                    stopColor="#22d3ee"
                                    stopOpacity={0}
                                />

                            </linearGradient>

                        </defs>

                        <CartesianGrid
                            stroke="#1e293b"
                            strokeDasharray="4 4"
                        />

                        <XAxis
                            dataKey="time"
                            stroke="#94a3b8"
                            tick={{ fontSize: 11 }}
                        />

                        <YAxis
                            domain={[0, 100]}
                            stroke="#94a3b8"
                            tickFormatter={value => `${value}%`}
                        />

                        <Tooltip
                            content={({ active, payload }) => {

                                if (
                                    !active ||
                                    !payload?.length
                                ) return null;

                                const record =
                                    payload[0].payload as ContinuityRecord;

                                return (

                                    <div className="rounded-lg border border-slate-700 bg-[#090e19] p-4 text-sm">

                                        <p className="font-bold text-cyan-400">

                                            {record.continuity_score}%

                                        </p>

                                        <p className="mt-2 text-white">

                                            {record.reason}

                                        </p>

                                        <p className="mt-2 text-slate-400">

                                            Unavailable: {
                                                record.unavailable_assets.length
                                            }

                                        </p>

                                    </div>
                                );
                            }}
                        />

                        <Area
                            type="stepAfter"
                            dataKey="continuity_score"
                            stroke="#22d3ee"
                            strokeWidth={3}
                            fill="url(#continuityGradient)"
                            isAnimationActive={false}
                        />

                    </AreaChart>

                </ResponsiveContainer>

            </div>

            <div className="mt-6 grid grid-cols-1 gap-4 md:grid-cols-2">

                <div className="flex items-center gap-3 rounded-lg bg-[#090e19] p-4">

                    <TrendingDown className="text-red-400" />

                    <div>

                        <p className="text-xs text-slate-400">
                            Peak Service Loss
                        </p>

                        <p className="font-bold text-red-400">
                            {(initial - lowest).toFixed(2)} pp
                        </p>

                    </div>

                </div>

                <div className="flex items-center gap-3 rounded-lg bg-[#090e19] p-4">

                    <TrendingUp className="text-emerald-400" />

                    <div>

                        <p className="text-xs text-slate-400">
                            Service Availability Restored
                        </p>

                        <p className="font-bold text-emerald-400">
                            {improvement.toFixed(2)} pp
                        </p>

                    </div>

                </div>

            </div>

        </section>
    );
}


function Metric({
    title,
    value,
    color
}: {
    title: string;
    value: string;
    color: string;
}) {

    return (

        <div className="rounded-xl border border-slate-800 bg-[#090e19] p-4">

            <p className="mb-2 text-xs text-slate-400">
                {title}
            </p>

            <p className={`text-2xl font-bold ${color}`}>
                {value}
            </p>

        </div>
    );
}
