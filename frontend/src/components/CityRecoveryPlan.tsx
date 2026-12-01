import {
    Route,
    ArrowRight,
    Link2,
    AlertOctagon
} from "lucide-react";


export interface RecoveryPlanStep {
    step: number;
    asset_id: string;
    name: string;
    priority_score: number;
    priority_rank: number;
    action: string;
    after: string[];
    also_restores: string[];
    continuity_before: number;
    continuity_after: number;
    continuity_gain: number;
}


export interface RecoveryPlan {
    current_continuity: number;
    projected_continuity: number;
    steps: RecoveryPlanStep[];
    blocked_assets: string[];
}


interface Props {
    plan: RecoveryPlan | undefined;
    onAssetSelect: (assetId: string) => void;
}


export default function CityRecoveryPlan({
    plan,
    onAssetSelect
}: Props) {

    const steps = plan?.steps ?? [];

    return (

        <section className="mt-8 rounded-xl border border-slate-800 bg-[#111827] p-6">

            <div className="mb-2 flex flex-wrap items-center justify-between gap-4">

                <div className="flex items-center gap-3">

                    <Route className="text-cyan-400" />

                    <h2 className="text-xl font-bold">
                        Suggested Recovery Plan
                    </h2>

                </div>

                {plan && steps.length > 0 && (

                    <div className="flex items-center gap-3 text-sm">

                        <span className="text-slate-400">
                            Continuity
                        </span>

                        <span className="font-bold text-amber-400">
                            {plan.current_continuity}%
                        </span>

                        <ArrowRight
                            size={16}
                            className="text-slate-500"
                        />

                        <span className="font-bold text-emerald-400">
                            {plan.projected_continuity}%
                        </span>

                    </div>
                )}

            </div>

            <p className="mb-6 text-sm text-slate-400">
                Recommended restore order. Each system is restored only
                after the systems it depends on; among ready systems,
                the highest recovery priority goes first.
            </p>

            {steps.length === 0 ? (

                <div className="rounded-lg bg-[#090e19] p-8 text-center text-slate-400">

                    No recovery actions needed.

                </div>

            ) : (

                <ol className="space-y-3">

                    {steps.map(step => (

                        <li
                            key={step.asset_id}
                            className="flex gap-4 rounded-lg border border-slate-800 bg-[#090e19] p-4"
                        >

                            {/* Step number */}

                            <span className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-full font-bold ${
                                step.step === 1
                                    ? "bg-cyan-400 text-[#090e19]"
                                    : "bg-slate-800 text-slate-200"
                            }`}>

                                {step.step}

                            </span>


                            <div className="min-w-0 flex-1">

                                {/* Title row */}

                                <div className="flex flex-wrap items-center gap-x-3 gap-y-1">

                                    <button
                                        onClick={() =>
                                            onAssetSelect(step.asset_id)
                                        }
                                        className="font-bold text-cyan-400 hover:underline"
                                    >
                                        {step.asset_id}
                                    </button>

                                    <span className="font-semibold">
                                        {step.name}
                                    </span>

                                    <span className="text-xs text-slate-500">
                                        priority {step.priority_score}
                                    </span>

                                </div>


                                {/* Recommended action */}

                                <p className="mt-1 text-sm text-slate-300">
                                    {step.action}
                                </p>


                                {/* Dependencies + side effects */}

                                {(step.after.length > 0 ||
                                    step.also_restores.length > 0) && (

                                    <div className="mt-2 flex flex-wrap gap-x-5 gap-y-1 text-xs text-slate-400">

                                        {step.after.length > 0 && (

                                            <span className="flex items-center gap-1">

                                                <Link2 size={13} />

                                                After {step.after.join(", ")}

                                            </span>
                                        )}

                                        {step.also_restores.length > 0 && (

                                            <span className="text-emerald-400">

                                                Also restores{" "}
                                                {step.also_restores.join(", ")}

                                            </span>
                                        )}

                                    </div>
                                )}

                            </div>


                            {/* Continuity impact */}

                            <div className="shrink-0 text-right">

                                <div className="text-sm font-bold text-emerald-400">

                                    +{step.continuity_gain.toFixed(2)} pp

                                </div>

                                <div className="text-xs text-slate-500">

                                    → {step.continuity_after}%

                                </div>

                            </div>

                        </li>
                    ))}

                </ol>
            )}


            {plan && plan.blocked_assets.length > 0 && (

                <div className="mt-4 flex items-center gap-2 rounded-lg border border-red-800 bg-red-950/40 p-3 text-sm text-red-400">

                    <AlertOctagon size={16} />

                    Circular dependency, cannot order automatically:{" "}
                    {plan.blocked_assets.join(", ")}

                </div>
            )}

        </section>
    );
}
