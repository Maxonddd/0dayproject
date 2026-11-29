import {
    ClipboardList,
    ShieldCheck,
    RefreshCw,
    CheckCircle,
    XCircle
} from "lucide-react";


interface ActionRecord {
    timestamp: string;
    asset_id: string;
    action: string;
    success: boolean;
    continuity_before: number;
    continuity_after: number;
    reason: string;
}


interface Props {
    actions: ActionRecord[];
    onAssetSelect: (assetId: string) => void;
}


export default function CityResponseHistory({
    actions,
    onAssetSelect
}: Props) {

    return (

        <section className="mt-8 rounded-xl border border-slate-800 bg-[#111827] p-6">

            <div className="mb-2 flex items-center gap-3">

                <ClipboardList className="text-cyan-400" />

                <h2 className="text-xl font-bold">
                    Response Action History
                </h2>

            </div>

            <p className="mb-6 text-sm text-slate-400">
                Recorded containment and recovery attempts
                and their operational impact.
            </p>

            {actions.length === 0 ? (

                <div className="rounded-lg bg-[#090e19] p-8 text-center text-slate-400">

                    No response actions recorded.

                </div>

            ) : (

                <div className="overflow-x-auto">

                    <table className="w-full min-w-[760px] text-left text-sm">

                        <thead className="border-b border-slate-700 text-slate-400">

                            <tr>

                                {[
                                    "Time",
                                    "Asset",
                                    "Action",
                                    "Result",
                                    "Before",
                                    "After",
                                    "Impact"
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

                            {[...actions].reverse().map(
                                (action, index) => {

                                    const delta =
                                        action.continuity_after -
                                        action.continuity_before;

                                    return (

                                        <tr
                                            key={`${action.timestamp}-${index}`}
                                            className="border-b border-slate-800"
                                        >

                                            <td className="p-3 text-slate-400">

                                                {new Date(
                                                    action.timestamp
                                                ).toLocaleTimeString()}

                                            </td>

                                            <td className="p-3">

                                                <button
                                                    onClick={() =>
                                                        onAssetSelect(
                                                            action.asset_id
                                                        )
                                                    }
                                                    className="font-bold text-cyan-400 hover:underline"
                                                >

                                                    {action.asset_id}

                                                </button>

                                            </td>

                                            <td className="p-3">

                                                <div className="flex items-center gap-2">

                                                    {action.action === "CONTAIN"
                                                        ? <ShieldCheck size={18} />
                                                        : <RefreshCw size={18} />
                                                    }

                                                    {action.action}

                                                </div>

                                            </td>

                                            <td
                                                className="p-3"
                                                title={action.reason}
                                            >

                                                <div className={`flex items-center gap-2 ${
                                                    action.success
                                                        ? "text-emerald-400"
                                                        : "text-red-400"
                                                }`}>

                                                    {action.success
                                                        ? <CheckCircle size={18} />
                                                        : <XCircle size={18} />
                                                    }

                                                    {action.success
                                                        ? "SUCCESS"
                                                        : "FAILED"
                                                    }

                                                </div>

                                            </td>

                                            <td className="p-3">

                                                {action.continuity_before}%

                                            </td>

                                            <td className="p-3">

                                                {action.continuity_after}%

                                            </td>

                                            <td className={`p-3 font-bold ${
                                                delta > 0
                                                    ? "text-emerald-400"
                                                    : delta < 0
                                                        ? "text-red-400"
                                                        : "text-slate-400"
                                            }`}>

                                                {delta > 0 ? "+" : ""}
                                                {delta.toFixed(2)} pp

                                            </td>

                                        </tr>
                                    );
                                }
                            )}

                        </tbody>

                    </table>

                </div>
            )}

        </section>
    );
}
