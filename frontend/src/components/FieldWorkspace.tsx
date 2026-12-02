import { useEffect, useRef, useState } from "react";
import { BellRing, CheckCircle2, HardHat, LogOut, MapPin, Navigation, TriangleAlert } from "lucide-react";

import { authFetch } from "../auth/auth";
import type { AuthUser } from "../auth/auth";
import { acknowledgeTask, completeTask, minutesAgo, TASK_KIND_TEXT } from "../app/verification";
import type { FieldTask } from "../app/verification";


// The field technician's app (phone-sized): new tasks pop up as alerts,
// each task says exactly what to do on site, and the report goes straight
// back to the SOC (and into the incident's false-alarm check).
export default function FieldWorkspace({ user, onLogout }: { user: AuthUser; onLogout: () => void }) {
    const [tasks, setTasks] = useState<FieldTask[]>([]);
    const [connected, setConnected] = useState(true);
    const [fresh, setFresh] = useState<FieldTask[]>([]);
    const [showDone, setShowDone] = useState(false);
    const known = useRef<Set<string> | null>(null);

    useEffect(() => {
        let active = true;
        let timer: ReturnType<typeof setTimeout>;
        async function load() {
            try {
                const response = await authFetch("/api/integration/tasks?mode=simulation");
                if (!response.ok) throw new Error();
                const data: { tasks: FieldTask[] } = await response.json();
                if (!active) return;
                setTasks(data.tasks);
                setConnected(true);
                const ids = new Set(data.tasks.map(t => t.task_id));
                if (known.current) {
                    const added = data.tasks.filter(t => !known.current!.has(t.task_id) && t.status === "NEW");
                    if (added.length) {
                        setFresh(f => [...added, ...f]);
                        beep();
                        if ("vibrate" in navigator) navigator.vibrate?.([200, 100, 200]);
                    }
                }
                known.current = ids;
            } catch {
                if (active) setConnected(false);
            } finally {
                if (active) timer = setTimeout(load, 2500);
            }
        }
        load();
        return () => { active = false; clearTimeout(timer); };
    }, []);

    const open = tasks.filter(t => t.status === "NEW" || t.status === "ACKNOWLEDGED")
        .sort((a, b) => a.priority - b.priority || a.created_at.localeCompare(b.created_at));
    const done = tasks.filter(t => t.status === "DONE" || t.status === "CANCELLED");

    function updated(task: FieldTask) {
        setTasks(ts => ts.map(t => t.task_id === task.task_id ? task : t));
        setFresh(f => f.filter(t => t.task_id !== task.task_id));
    }

    return (
        <div className="min-h-screen bg-[#0b1220] text-slate-100">
            <header className="sticky top-0 z-10 flex items-center justify-between gap-3 border-b border-slate-800 bg-[#0f1a2c] px-4 py-3">
                <div className="flex items-center gap-2">
                    <HardHat className="text-amber-400" />
                    <div>
                        <p className="font-semibold leading-tight">{user.user_id}</p>
                        <p className="text-xs text-slate-400">Field technician · <span className={connected ? "text-green-400" : "text-red-400"}>{connected ? "online" : "offline"}</span></p>
                    </div>
                </div>
                <button onClick={onLogout} className="flex items-center gap-1.5 rounded-lg border border-slate-700 px-3 py-1.5 text-sm hover:bg-slate-800">
                    <LogOut size={16} /> Logout
                </button>
            </header>

            <main className="mx-auto max-w-xl space-y-4 p-4">
                {fresh.length > 0 && (
                    <div className="animate-pulse rounded-2xl border border-amber-500 bg-amber-500/15 p-4">
                        <p className="flex items-center gap-2 font-bold text-amber-300"><BellRing size={18} /> New task{fresh.length > 1 ? "s" : ""} from the SOC</p>
                        {fresh.map(t => <p key={t.task_id} className="mt-1 text-sm text-amber-100">{t.title} · {t.location}</p>)}
                    </div>
                )}

                <div className="flex items-end justify-between">
                    <h1 className="text-xl font-bold">My tasks</h1>
                    <span className="text-sm text-slate-400">{open.length} open</span>
                </div>

                {open.length === 0 && (
                    <div className="rounded-2xl border border-slate-800 bg-[#111c2e] p-8 text-center text-slate-400">
                        <CheckCircle2 className="mx-auto mb-2 text-green-400" size={32} />
                        No open tasks. New ones appear here with an alert.
                    </div>
                )}

                {open.map(t => <TaskCard key={t.task_id} task={t} onUpdated={updated} />)}

                {done.length > 0 && (
                    <button onClick={() => setShowDone(s => !s)} className="w-full rounded-xl border border-slate-800 py-2 text-sm text-slate-400 hover:bg-slate-800/50">
                        {showDone ? "Hide" : "Show"} finished tasks ({done.length})
                    </button>
                )}
                {showDone && done.map(t => (
                    <div key={t.task_id} className="rounded-xl border border-slate-800 bg-[#111c2e] px-4 py-3 text-sm">
                        <p className="font-semibold">{t.title}</p>
                        <p className="text-slate-400">
                            {t.status === "CANCELLED" ? "Cancelled" : t.result === "ISSUE_FOUND" ? "Problem found" : "All clear"}
                            {t.note ? ` · ${t.note}` : ""} · {minutesAgo(t.completed_at ?? t.created_at)}
                        </p>
                    </div>
                ))}
            </main>
        </div>
    );
}


function TaskCard({ task, onUpdated }: { task: FieldTask; onUpdated: (t: FieldTask) => void }) {
    const [note, setNote] = useState("");
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState("");
    const [checked, setChecked] = useState<boolean[]>(() => task.steps.map(() => false));
    const started = task.status === "ACKNOWLEDGED";
    const verify = task.kind === "VERIFY_ON_SITE";
    const confirm = task.kind === "CONFIRM_RESTORED";

    async function act(fn: () => Promise<unknown>) {
        setBusy(true);
        setError("");
        try {
            const data = await fn() as FieldTask | { task: FieldTask };
            onUpdated("task" in data ? data.task : data);
        } catch (e) {
            setError((e as Error).message);
        } finally {
            setBusy(false);
        }
    }

    return (
        <article className={`rounded-2xl border p-4 ${task.priority === 1 ? "border-red-500/60" : "border-slate-700"} bg-[#111c2e]`}>
            <div className="flex items-start justify-between gap-3">
                <div>
                    <p className="text-xs font-semibold uppercase tracking-wide text-amber-300">{TASK_KIND_TEXT[task.kind]} · P{task.priority}</p>
                    <h2 className="mt-0.5 text-lg font-bold">{task.asset_name}</h2>
                    <p className="flex items-center gap-1 text-sm text-slate-300"><MapPin size={14} /> {task.location} · {task.district} district</p>
                </div>
                <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${started ? "bg-blue-500/20 text-blue-300" : "bg-amber-500/20 text-amber-300"}`}>
                    {started ? "On my way" : "New"}
                </span>
            </div>

            {task.reason && (
                <p className="mt-3 flex gap-2 rounded-xl bg-slate-800/60 px-3 py-2 text-sm text-slate-300">
                    <TriangleAlert size={16} className="mt-0.5 shrink-0 text-amber-400" /> {task.reason}
                </p>
            )}

            <p className="mt-3 text-sm font-semibold text-slate-200">What to do</p>
            <ol className="mt-1 space-y-1.5">
                {task.steps.map((s, i) => (
                    <li key={i}>
                        <label className="flex cursor-pointer gap-2 text-sm text-slate-300">
                            <input type="checkbox" className="mt-1 h-4 w-4 shrink-0 accent-amber-400" checked={checked[i]}
                                onChange={() => setChecked(c => c.map((v, j) => j === i ? !v : v))} />
                            <span className={checked[i] ? "text-slate-500 line-through" : ""}>{i + 1}. {s}</span>
                        </label>
                    </li>
                ))}
            </ol>

            {!started ? (
                <button disabled={busy} onClick={() => act(() => acknowledgeTask(task.task_id))}
                    className="mt-4 flex w-full items-center justify-center gap-2 rounded-xl bg-amber-500 py-3 font-bold text-slate-900 hover:bg-amber-400 disabled:opacity-50">
                    <Navigation size={18} /> Accept, I'm on my way
                </button>
            ) : (
                <div className="mt-4 space-y-2">
                    <textarea value={note} onChange={e => setNote(e.target.value)} rows={2}
                        placeholder="What did you find? (e.g. camera cable cut, reading matches the meter)"
                        className="w-full rounded-xl border border-slate-700 bg-[#0b1220] px-3 py-2 text-sm" />
                    <div className="grid grid-cols-2 gap-2">
                        <button disabled={busy} onClick={() => act(() => completeTask(task.task_id, "ISSUE_FOUND", note))}
                            className="rounded-xl bg-red-600 py-3 text-sm font-bold text-white hover:bg-red-500 disabled:opacity-50">
                            {confirm ? "Still not working" : verify ? "Real problem" : "Could not fix"}
                        </button>
                        <button disabled={busy} onClick={() => act(() => completeTask(task.task_id, "ALL_CLEAR", note))}
                            className="rounded-xl bg-green-600 py-3 text-sm font-bold text-white hover:bg-green-500 disabled:opacity-50">
                            {confirm ? "Working again" : verify ? "All clear, nothing wrong" : "Fixed"}
                        </button>
                    </div>
                </div>
            )}
            {error && <p className="mt-2 text-sm text-red-400">{error}</p>}
            <p className="mt-2 text-xs text-slate-500">Task {task.task_id} · sent {minutesAgo(task.created_at)} by {task.created_by}</p>
        </article>
    );
}

function beep() {
    try {
        const ctx = new AudioContext();
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();
        osc.frequency.value = 880;
        gain.gain.value = 0.08;
        osc.connect(gain).connect(ctx.destination);
        osc.start();
        osc.stop(ctx.currentTime + 0.25);
    } catch {
        // audio blocked until the user interacts with the page: the banner still shows
    }
}
