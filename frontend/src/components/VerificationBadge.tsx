import { useCityData } from "../app/cityData";
import { VERIFICATION_STYLE } from "../app/verification";
import { Badge } from "./ui";


// Small "Confirmed / Needs verification / Likely false alarm" badge for an incident.
export default function VerificationBadge({ incidentId }: { incidentId: string }) {
    const { city } = useCityData();
    const v = city?.verifications?.find(x => x.incident_id === incidentId);
    if (!v) return null;
    const style = VERIFICATION_STYLE[v.status];
    return (
        <Badge className={style.badge}>
            <span className={`mr-1.5 h-1.5 w-1.5 rounded-full ${style.dot}`} />{style.short}
        </Badge>
    );
}
