import { IncidentList } from "./OpenIncidents";

export default function ClosedIncidents() {
    return <IncidentList open={false} />;
}
