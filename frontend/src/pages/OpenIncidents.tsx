import { useCityData } from "../app/cityData";
import IncidentCard from "../components/IncidentCard";
import { Empty, PageTitle } from "../components/ui";
import { useNow } from "../app/useNow";


export function IncidentList({ open }: { open: boolean }) {
    const { incidents } = useCityData();
    const now = useNow();
    const list = incidents.filter(i => i.open === open);
    return (
        <>
            <PageTitle
                title={open ? "Open Incidents" : "Closed Incidents"}
                subtitle={open
                    ? "Incidents still being investigated, contained or recovered, most severe first"
                    : "Incidents where every affected service was restored and verified"}
            />
            {list.length === 0
                ? <div className="rounded-2xl border border-slate-200 bg-card"><Empty text={open ? "No open incidents. The city is operating normally." : "No closed incidents yet."} /></div>
                : (
                    <div className="grid grid-cols-1 gap-4 lg:grid-cols-2 2xl:grid-cols-3">
                        {list.map(i => <IncidentCard key={i.incident.incident_id} incident={i} now={now} />)}
                    </div>
                )}
        </>
    );
}

export default function OpenIncidents() {
    return <IncidentList open />;
}
