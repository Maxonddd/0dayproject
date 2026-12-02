import { createContext, useContext } from "react";

import type { AuthUser } from "../auth/auth";


// The signed-in user and what their role may do (backend/auth/permissions.py).
// The backend enforces every permission; the UI only hides what a role cannot do.
export const UserContext = createContext<AuthUser | null>(null);

export function useUser(): AuthUser | null {
    return useContext(UserContext);
}

export function useCan(): (permission: string) => boolean {
    const user = useContext(UserContext);
    return (permission: string) => !!user?.permissions?.includes(permission);
}

export const ROLE_TEXT: Record<string, { label: string; can: string; cannot?: string }> = {
    ANALYST: { label: "SOC commander", can: "Full control: verify, isolate, recover and close incidents." },
    OPERATOR: {
        label: "SOC operator",
        can: "You can investigate, confirm or flag incidents as false alarms, and send field checks.",
        cannot: "Isolating and restoring systems is done by the SOC commander.",
    },
    MANAGER: {
        label: "City manager",
        can: "City-wide view of services, residents affected, incidents and field work.",
        cannot: "Read-only: actions are taken by the SOC.",
    },
    FIELD_TECH: { label: "Field technician", can: "Your field tasks." },
    EMPLOYEE: { label: "Municipal employee", can: "Employee workspace." },
    SYSTEM_ADMIN: { label: "System administrator", can: "Full control, plus users and asset assignments." },
    ASSET_OPERATOR: { label: "Asset operator", can: "Your assigned systems: report, comment and recommend." },
    ASSET_OWNER: { label: "Asset owner", can: "Your assigned systems (read-only)." },
};
