import { ArrowRight, Calculator, Route } from "lucide-react";

import { useIntegration } from "../../app/useIntegration";
import type { PluginInfo, QueueRow } from "../../app/useIntegration";
import RecoveryOrderTable from "../../components/RecoveryOrderTable";
import { Badge, Card, Empty, PageTitle } from "../../components/ui";


interface PlanStep {
    step: number;
    asset_id: string;
    name: string;
    priority_score: number;
    action: string;
    after: string[];
    also_restores: string[];
    continuity_before: number;
    continuity_after: number;
    continuity_gain: number;
}

interface Plan {
    current_continuity: number;
    projected_continuity: number;
    steps: PlanStep[];
    blocked_assets: string[];
}


// Weights mirror backend/recovery_group/recovery_prioritizer.py.
const FACTORS = [
    { name: "Criticality", formula: "3 × criticality (1-5)", why: "More important city services first." },
    { name: "Cascade", formula: "1.5 × number of dependent assets", why: "Recovering it unblocks more of the queue." },
    { name: "Safety risk", formula: "2 × type weight × risk / 100", why: "Water and power (1.0) outrank traffic (0.9), IT and comms (0.7), IoT (0.4), cameras (0.3)." },
    { name: "Waiting time", formula: "up to +1 over 15 minutes", why: "Nothing waits forever behind newer failures." },
    { name: "Backup", formula: "+5 if a backup exists", why: "Failover brings it back fastest." },
];


// Recovery role 1: the dependency-aware recovery order, in its own folder so
// it can be moved elsewhere later without touching the other pages.
export default function Prioritization() {
    const { data, error } = useIntegration<[{ plugins: Record<string, PluginInfo> }, QueueRow[], Plan]>(["status", "recovery-queue?mode=simulation", "/api/city/simulation/recovery-plan"]);
    const prioritizer = data?.[0].plugins.recovery_prioritizer;
    const queue = data?.[1] ?? [];
    const plan = data?.[2];

    return (
        <>
            <PageTitle title="Prioritization" subtitle="Recovery order from the recovery group's dependency-aware algorithm (role 1)" />
            {error && <div className="mb-4 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-warning">{error}</div>}
            {prioritizer?.error && <div className="mb-4 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-critical">Algorithm failed to load, using the built-in order: {prioritizer.error}</div>}

            <RecoveryOrderTable queue={queue} prioritizer={prioritizer} />

            <Card className="mt-5" title="Suggested step-by-step plan" icon={<Route size={18} />}
                right={plan && plan.steps.length > 0 && (
                    <span className="text-xs text-slate-400">continuity <span className="font-semibold text-ink">{plan.current_continuity}%</span> → <span className="font-semibold text-healthy">{plan.projected_continuity}%</span></span>
                )}>
                {!plan || plan.steps.length === 0 ? <Empty text="No recovery steps needed right now." /> : (
                    <ol className="space-y-2">
                        {plan.steps.map(s => (
                            <li key={s.asset_id} className="flex flex-wrap items-start gap-3 rounded-xl border border-slate-200 p-3">
                                <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-recovery text-sm font-bold text-white">{s.step}</span>
                                <div className="min-w-0 flex-1">
                                    <p className="font-semibold text-ink">{s.name} <span className="font-mono text-xs text-slate-400">{s.asset_id}</span></p>
                                    <p className="text-sm text-slate-500">{s.action}</p>
                                    <div className="mt-1 flex flex-wrap gap-1.5 text-xs">
                                        {s.after.length > 0 && <Badge className="bg-slate-100 text-slate-600">after {s.after.join(", ")}</Badge>}
                                        {s.also_restores.length > 0 && <Badge className="bg-green-50 text-healthy">also restores {s.also_restores.join(", ")}</Badge>}
                                    </div>
                                </div>
                                <span className="flex items-center gap-1 text-xs text-slate-500">
                                    {s.continuity_before}% <ArrowRight size={12} /> <span className="font-semibold text-healthy">{s.continuity_after}%</span>
                                </span>
                            </li>
                        ))}
                    </ol>
                )}
                {plan && plan.blocked_assets.length > 0 && (
                    <p className="mt-3 text-xs text-critical">Cannot be ordered (circular dependency): {plan.blocked_assets.join(", ")}</p>
                )}
                <p className="mt-3 text-xs text-slate-400">From the city recovery planner (backend/city/city_recovery_planner.py). Projects how continuity climbs after each step.</p>
            </Card>

            <Card className="mt-5" title="How the score works" icon={<Calculator size={18} />}>
                <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-5">
                    {FACTORS.map(f => (
                        <div key={f.name} className="rounded-xl border border-slate-200 p-4">
                            <p className="font-semibold text-ink">{f.name}</p>
                            <p className="mt-1 font-mono text-xs text-recovery">{f.formula}</p>
                            <p className="mt-2 text-xs text-slate-500">{f.why}</p>
                        </div>
                    ))}
                </div>
                <p className="mt-3 text-xs text-slate-500">An asset that is blocked by a dependency that is still down always comes after that dependency, whatever its score.</p>
            </Card>
        </>
    );
}
