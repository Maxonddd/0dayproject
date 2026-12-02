import { useState } from "react";
import { Wrench } from "lucide-react";

import { useCityData } from "../app/cityData";
import { useCan } from "../app/user";
import { useNow } from "../app/useNow";
import { setMaintenance } from "../app/verification";


// Declare planned work on a system: alarms from it during the window are
// treated as suspect by the false-alarm gate instead of triggering isolation.
export default function MaintenanceControl({ assetId }: { assetId: string }) {
    const { city, refresh } = useCityData();
    const can = useCan();
    const [note, setNote] = useState("");
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState("");
    const planned = city?.maintenance_windows?.[assetId];
    const now = useNow();
    const active = planned && new Date(planned.until).getTime() > now;

    if (!active && !can("maintenance:manage")) return null;

    async function set(minutes: number) {
        setBusy(true);
        setError("");
        try {
            await setMaintenance(assetId, minutes, note || "Planned maintenance");
            setNote("");
            refresh();
        } catch (e) {
            setError((e as Error).message);
        } finally {
            setBusy(false);
        }
    }

    return (
        <div className="mt-3 rounded-xl border border-slate-200 bg-card px-4 py-3 text-sm">
            <p className="flex items-center gap-2 font-semibold text-ink"><Wrench size={15} /> Planned maintenance</p>
            {active ? (
                <div className="mt-1 flex flex-wrap items-center gap-2 text-slate-600">
                    <span>{planned!.note} · until {new Date(planned!.until).toLocaleTimeString()} · by {planned!.by}. Alarms here count as likely false.</span>
                    {can("maintenance:manage") && (
                        <button disabled={busy} onClick={() => set(0)} className="ml-auto rounded-lg border border-slate-300 px-2.5 py-1 text-xs font-semibold hover:bg-slate-50">End now</button>
                    )}
                </div>
            ) : (
                <div className="mt-2 flex flex-wrap gap-2">
                    <input value={note} onChange={e => setNote(e.target.value)} placeholder="What work? (e.g. firmware upgrade)"
                        className="min-w-0 flex-1 rounded-lg border border-slate-300 bg-card px-3 py-1.5 text-sm text-ink" />
                    <button disabled={busy} onClick={() => set(60)}
                        className="rounded-lg border border-recovery px-3 py-1.5 text-xs font-semibold text-recovery hover:bg-blue-50 disabled:opacity-50">
                        Start 60 min window
                    </button>
                </div>
            )}
            {error && <p className="mt-1 text-xs text-critical">{error}</p>}
        </div>
    );
}
