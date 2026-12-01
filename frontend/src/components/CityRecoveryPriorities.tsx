import { ListOrdered } from "lucide-react";


export interface RecoveryPriority {
    asset_id: string;
    name: string;
    cyber_risk_score: number;
    recovery_priority_score: number;
    recovery_rank: number;
    criteria: Record<string, number>;
    breakdown: Record<string, number>;
}


interface Props {
    priorities: RecoveryPriority[];
    onAssetSelect: (assetId: string) => void;
}


// Order and colors of the score breakdown segments.
// Each criterion's max contribution = its weight * 100,
// so the full bar (all segments) is out of 100.
const CRITERIA = [
    { key: "safety", label: "Safety", color: "bg-red-400" },
    { key: "essential_needs", label: "Essential needs", color: "bg-cyan-400" },
    { key: "disruption", label: "Disruption", color: "bg-amber-400" },
    { key: "population", label: "Population", color: "bg-violet-400" },
    { key: "dependencies", label: "Dependencies", color: "bg-emerald-400" }
];


export default function CityRecoveryPriorities({
    priorities,
    onAssetSelect
}: Props) {

    return (

        <section className="mt-8 rounded-xl border border-slate-800 bg-[#111827] p-6">

            <div className="mb-2 flex items-center gap-3">

                <ListOrdered className="text-cyan-400" />

                <h2 className="text-xl font-bold">
                    Recovery Priority Queue
                </h2>

            </div>

            <p className="mb-6 text-sm text-slate-400">
                Affected services ranked by the order they should
                be restored, based on public safety, essential needs,
                disruption, population impact and dependent systems.
            </p>

            {priorities.length === 0 ? (

                <div className="rounded-lg bg-[#090e19] p-8 text-center text-slate-400">

                    No affected services. Nothing to recover.

                </div>

            ) : (

                <>

                    <div className="overflow-x-auto">

                        <table className="w-full min-w-[760px] text-left text-sm">

                            <thead className="border-b border-slate-700 text-slate-400">

                                <tr>

                                    {[
                                        "Rank",
                                        "Asset",
                                        "Service",
                                        "Priority Score",
                                        "Cyber Risk"
                                    ].map(title => (

                                        <th
                                            key={title}
                                            className="p-3"
                                        >
                                            {title}
                                        </th>
                                    ))}

                                </tr>

                            </thead>

                            <tbody>

                                {priorities.map(item => (

                                    <tr
                                        key={item.asset_id}
                                        className="border-b border-slate-800"
                                    >

                                        <td className="p-3">

                                            <span className={`inline-flex h-8 w-8 items-center justify-center rounded-full font-bold ${
                                                item.recovery_rank === 1
                                                    ? "bg-cyan-400 text-[#090e19]"
                                                    : "bg-slate-800 text-slate-200"
                                            }`}>

                                                {item.recovery_rank}

                                            </span>

                                        </td>

                                        <td className="p-3">

                                            <button
                                                onClick={() =>
                                                    onAssetSelect(
                                                        item.asset_id
                                                    )
                                                }
                                                className="font-bold text-cyan-400 hover:underline"
                                            >

                                                {item.asset_id}

                                            </button>

                                        </td>

                                        <td className="p-3">

                                            {item.name}

                                        </td>

                                        <td className="p-3">

                                            <div className="flex items-center gap-3">

                                                <div className="flex h-3 w-48 overflow-hidden rounded-full bg-slate-800">

                                                    {CRITERIA.map(criterion => (

                                                        <div
                                                            key={criterion.key}
                                                            className={criterion.color}
                                                            style={{
                                                                width: `${item.breakdown[criterion.key] ?? 0}%`
                                                            }}
                                                            title={`${criterion.label}: ${item.breakdown[criterion.key] ?? 0}`}
                                                        />
                                                    ))}

                                                </div>

                                                <span className="font-bold">

                                                    {item.recovery_priority_score}

                                                </span>

                                            </div>

                                        </td>

                                        <td className={`p-3 font-bold ${
                                            item.cyber_risk_score >= 65
                                                ? "text-red-400"
                                                : item.cyber_risk_score >= 30
                                                    ? "text-amber-400"
                                                    : "text-slate-400"
                                        }`}>

                                            {item.cyber_risk_score}

                                        </td>

                                    </tr>
                                ))}

                            </tbody>

                        </table>

                    </div>


                    {/* Legend */}

                    <div className="mt-4 flex flex-wrap gap-4 text-xs text-slate-400">

                        {CRITERIA.map(criterion => (

                            <div
                                key={criterion.key}
                                className="flex items-center gap-2"
                            >

                                <span className={`h-2.5 w-2.5 rounded-full ${criterion.color}`} />

                                {criterion.label}

                            </div>
                        ))}

                    </div>

                </>
            )}

        </section>
    );
}
