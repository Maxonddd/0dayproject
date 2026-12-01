// Small shared building blocks for the light "Command Center" theme.

export function Card({ title, icon, right, className = "", children }: {
    title?: React.ReactNode;
    icon?: React.ReactNode;
    right?: React.ReactNode;
    className?: string;
    children: React.ReactNode;
}) {
    return (
        <section className={`rounded-2xl border border-slate-200 bg-card p-5 shadow-sm ${className}`}>
            {(title || right) && (
                <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
                    <h2 className="flex items-center gap-2 text-lg font-bold text-navy">{icon}{title}</h2>
                    {right}
                </div>
            )}
            {children}
        </section>
    );
}

export function StatCard({ label, value, icon, color, sub, onClick }: {
    label: string;
    value: React.ReactNode;
    icon: React.ReactNode;
    color: string;          // e.g. "text-healthy"
    sub?: React.ReactNode;
    onClick?: () => void;
}) {
    return (
        <button
            type="button"
            onClick={onClick}
            disabled={!onClick}
            className="group rounded-2xl border border-slate-200 bg-card p-5 text-left shadow-sm transition enabled:hover:-translate-y-0.5 enabled:hover:shadow-md disabled:cursor-default"
        >
            <div className={`mb-3 ${color}`}>{icon}</div>
            <p className={`text-4xl font-bold ${color}`}>{value}</p>
            <p className="mt-2 text-sm text-slate-500">{label}</p>
            {sub && <p className="mt-1 text-xs text-slate-400">{sub}</p>}
        </button>
    );
}

export function PageTitle({ title, subtitle, right }: {
    title: string;
    subtitle?: React.ReactNode;
    right?: React.ReactNode;
}) {
    return (
        <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
            <div>
                <h1 className="text-2xl font-bold text-navy">{title}</h1>
                {subtitle && <p className="mt-1 text-sm text-slate-500">{subtitle}</p>}
            </div>
            {right}
        </div>
    );
}

export function Badge({ className, children }: { className: string; children: React.ReactNode }) {
    return (
        <span className={`inline-flex items-center whitespace-nowrap rounded-full px-2.5 py-0.5 text-xs font-semibold ${className}`}>
            {children}
        </span>
    );
}

export function Empty({ text }: { text: string }) {
    return <p className="py-8 text-center text-sm text-slate-400">{text}</p>;
}

export function ProgressBar({ percent, bar }: { percent: number; bar: string }) {
    return (
        <div className="h-2.5 overflow-hidden rounded-full bg-slate-200">
            <div className={`h-full rounded-full transition-all duration-700 ${bar}`} style={{ width: `${Math.max(0, Math.min(100, percent))}%` }} />
        </div>
    );
}

export function Notice({ notice, onClose }: { notice: { ok: boolean; text: string } | null; onClose: () => void }) {
    if (!notice) return null;
    return (
        <div className={`mb-4 flex items-center justify-between rounded-xl border px-4 py-3 text-sm ${
            notice.ok ? "border-green-200 bg-green-50 text-healthy" : "border-amber-200 bg-amber-50 text-warning"
        }`}>
            <span>{notice.text}</span>
            <button onClick={onClose} className="ml-4 opacity-60 hover:opacity-100">✕</button>
        </div>
    );
}

export function CityStateBanner({ state, title, sub, continuity }: {
    state: "attack" | "recovery" | "ok";
    title: string;
    sub: string;
    continuity: number;
}) {
    const cls = state === "attack"
        ? "border-red-200 bg-red-50 text-critical"
        : state === "recovery"
            ? "border-blue-200 bg-blue-50 text-recovery"
            : "border-green-200 bg-green-50 text-healthy";
    return (
        <div className={`mb-5 flex flex-wrap items-center justify-between gap-4 rounded-2xl border px-6 py-4 ${cls}`}>
            <div className="flex items-center gap-4">
                <span className="relative flex h-3.5 w-3.5">
                    <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-current opacity-50" />
                    <span className="relative inline-flex h-3.5 w-3.5 rounded-full bg-current" />
                </span>
                <div>
                    <p className="text-lg font-black tracking-wide">{title}</p>
                    <p className="text-sm opacity-80">{sub}</p>
                </div>
            </div>
            <div className="text-right">
                <p className="text-xs uppercase tracking-widest opacity-70">City continuity</p>
                <p className="text-3xl font-black">{continuity}%</p>
            </div>
        </div>
    );
}
