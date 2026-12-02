import { HardHat, MapPin } from "lucide-react";

import { hrefFor, useCityData } from "../app/cityData";
import { minutesAgo, TASK_KIND_TEXT } from "../app/verification";
import type { FieldTask } from "../app/verification";
import { Badge, Card, Empty, PageTitle, StatCard } from "../components/ui";


const STATUS_STYLE: Record<FieldTask["status"], string> = {
    NEW: "bg-amber-50 text-warning",
    ACKNOWLEDGED: "bg-blue-50 text-recovery",
    DONE: "bg-green-50 text-healthy",
    CANCELLED: "bg-slate-100 text-slate-500",
};

const STATUS_TEXT: Record<FieldTask["status"], string> = {
    NEW: "Waiting for a technician",
    ACKNOWLEDGED: "Technician on the way",
    DONE: "Done",
    CANCELLED: "Cancelled",
};


// The SOC's view of the field work: what was sent to the technicians,
// who took it, and what they found.
export default function FieldTasks() {
    const { city, incidents } = useCityData();
    const tasks = city?.tasks ?? [];
    const open = tasks.filter(t => t.status === "NEW" || t.status === "ACKNOWLEDGED");
    const done = tasks.filter(t => t.status === "DONE");
    const code = (id: string) => incidents.find(i => i.incident.incident_id === id)?.code ?? id.slice(0, 8);

    return (
        <>
            <PageTitle title="Field tasks" subtitle="What the technicians in the field are asked to do, and what they report back. Created automatically from the incidents." />
            <div className="mb-5 grid grid-cols-2 gap-4 lg:grid-cols-4">
                <StatCard label="Waiting for a technician" value={tasks.filter(t => t.status === "NEW").length} icon={<HardHat />} color="text-warning" />
                <StatCard label="In progress" value={tasks.filter(t => t.status === "ACKNOWLEDGED").length} icon={<HardHat />} color="text-recovery" />
                <StatCard label="Problem found on site" value={done.filter(t => t.result === "ISSUE_FOUND").length} icon={<HardHat />} color="text-critical" />
                <StatCard label="All clear on site" value={done.filter(t => t.result === "ALL_CLEAR").length} icon={<HardHat />} color="text-healthy"
                    sub="False alarms caught before anything was isolated" />
            </div>
            <Card title={`Open tasks (${open.length})`} icon={<HardHat size={18} />}>
                {open.length === 0 ? <Empty text="No open field tasks." /> : <TaskTable tasks={open} code={code} />}
            </Card>
            <Card title={`Finished (${tasks.length - open.length})`} className="mt-5">
                {tasks.length === open.length ? <Empty text="Nothing finished yet." /> : <TaskTable tasks={tasks.filter(t => !open.includes(t))} code={code} />}
            </Card>
        </>
    );
}

function TaskTable({ tasks, code }: { tasks: FieldTask[]; code: (id: string) => string }) {
    return (
        <div className="overflow-x-auto">
            <table className="w-full min-w-[720px] text-left text-sm">
                <thead className="text-xs uppercase tracking-wide text-slate-400">
                    <tr>
                        <th className="py-2 pr-3">Priority</th>
                        <th className="py-2 pr-3">Task</th>
                        <th className="py-2 pr-3">Where</th>
                        <th className="py-2 pr-3">Incident</th>
                        <th className="py-2 pr-3">Status</th>
                        <th className="py-2">Result</th>
                    </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                    {tasks.map(t => (
                        <tr key={t.task_id} className="align-top">
                            <td className="py-2.5 pr-3"><Badge className={t.priority === 1 ? "bg-red-50 text-critical" : t.priority === 2 ? "bg-orange-50 text-high" : "bg-slate-100 text-slate-600"}>P{t.priority}</Badge></td>
                            <td className="py-2.5 pr-3">
                                <p className="font-semibold text-ink">{TASK_KIND_TEXT[t.kind]}: {t.asset_name}</p>
                                <p className="text-xs text-slate-500">{t.reason}</p>
                            </td>
                            <td className="py-2.5 pr-3 text-slate-600"><span className="flex items-center gap-1"><MapPin size={13} />{t.location}</span><span className="text-xs text-slate-400">{t.district} district</span></td>
                            <td className="py-2.5 pr-3"><a className="font-semibold text-recovery hover:underline" href={hrefFor({ page: "story", id: t.incident_id })}>{code(t.incident_id)}</a></td>
                            <td className="py-2.5 pr-3">
                                <Badge className={STATUS_STYLE[t.status]}>{STATUS_TEXT[t.status]}</Badge>
                                <p className="mt-1 text-xs text-slate-400">{t.assignee ?? "any technician"} · {minutesAgo(t.created_at)}</p>
                            </td>
                            <td className="py-2.5 text-slate-600">
                                {t.result ? (
                                    <>
                                        <Badge className={t.result === "ISSUE_FOUND" ? "bg-red-50 text-critical" : "bg-green-50 text-healthy"}>
                                            {t.result === "ISSUE_FOUND" ? "Problem found" : "All clear"}
                                        </Badge>
                                        {t.note && <p className="mt-1 text-xs">{t.note}</p>}
                                    </>
                                ) : t.note ? <span className="text-xs">{t.note}</span> : "—"}
                            </td>
                        </tr>
                    ))}
                </tbody>
            </table>
        </div>
    );
}
