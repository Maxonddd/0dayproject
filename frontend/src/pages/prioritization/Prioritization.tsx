import { Calculator } from "lucide-react";

import { useIntegration } from "../../app/useIntegration";
import type { PluginInfo, QueueRow } from "../../app/useIntegration";
import RecoveryOrderTable from "../../components/RecoveryOrderTable";
import { Card, PageTitle } from "../../components/ui";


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
    const { data, error } = useIntegration<[{ plugins: Record<string, PluginInfo> }, QueueRow[]]>(["status", "recovery-queue?mode=simulation"]);
    const prioritizer = data?.[0].plugins.recovery_prioritizer;
    const queue = data?.[1] ?? [];

    return (
        <>
            <PageTitle title="Prioritization" subtitle="Recovery order from the recovery group's dependency-aware algorithm (role 1)" />
            {error && <div className="mb-4 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-warning">{error}</div>}
            {prioritizer?.error && <div className="mb-4 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-critical">Algorithm failed to load, using the built-in order: {prioritizer.error}</div>}

            <RecoveryOrderTable queue={queue} prioritizer={prioritizer} />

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
