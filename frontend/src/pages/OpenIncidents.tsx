import { useState } from "react";
import { XCircle } from "lucide-react";

import { useCityData } from "../app/cityData";
import type { IncidentView } from "../app/incidents";
import CloseIncidentDialog from "../components/CloseIncidentDialog";
import IncidentCard from "../components/IncidentCard";
import { Empty, Notice, PageTitle } from "../components/ui";
import { useNow } from "../app/useNow";
import { useCan } from "../app/user";


export function IncidentList({ open }: { open: boolean }) {
    const { incidents, refresh } = useCityData();
    const now = useNow();
    const can = useCan();
    const [closing, setClosing] = useState<IncidentView | null>(null);
    const [notice, setNotice] = useState<{ ok: boolean; text: string } | null>(null);
    const list = incidents.filter(i => i.open === open);
    return (
        <>
            <PageTitle
                title={open ? "Open Incidents" : "Closed Incidents"}
                subtitle={open
                    ? "Incidents still being investigated, contained or recovered, most severe first"
                    : "Incidents where every affected service was restored, or that an analyst closed (handled or false positive)"}
            />
            <Notice notice={notice} onClose={() => setNotice(null)} />
            {list.length === 0
                ? <div className="rounded-2xl border border-slate-200 bg-card"><Empty text={open ? "No open incidents. The city is operating normally." : "No closed incidents yet."} /></div>
                : (
                    <div className="grid grid-cols-1 gap-4 lg:grid-cols-2 2xl:grid-cols-3">
                        {list.map(i => (
                            <div key={i.incident.incident_id} className="flex flex-col">
                                <IncidentCard incident={i} now={now} />
                                {open && can("incident:close") && (
                                    <button onClick={() => setClosing(i)}
                                        className="mt-1.5 flex items-center justify-center gap-1.5 self-end rounded-lg px-3 py-1.5 text-xs font-medium text-slate-500 hover:bg-slate-100 hover:text-ink">
                                        <XCircle size={14} /> Close incident
                                    </button>
                                )}
                            </div>
                        ))}
                    </div>
                )}
            {closing && <CloseIncidentDialog incident={closing} onClose={() => setClosing(null)}
                onDone={r => { setNotice(r); refresh(); }} />}
        </>
    );
}

export default function OpenIncidents() {
    return <IncidentList open />;
}
