import { hrefFor, sectionOf } from "../app/cityData";
import type { Route } from "../app/cityData";


// Tabs of the current section (e.g. Assess: Open incidents | Incident story | Closed incidents),
// plus a "next step" link so the operator always knows where to go next.
export default function SectionTabs({ current }: { current: Route }) {
    const section = sectionOf(current.page);
    if (!section || section.tabs.length === 0) return null;
    const activePage = current.page === "incident" ? "open" : current.page;
    return (
        <div className="mb-5 flex flex-wrap items-center gap-1 rounded-xl border border-slate-200 bg-card p-1">
            {section.step && (
                <span className="px-3 text-xs font-bold uppercase tracking-wide text-slate-400">
                    Step {section.step} · {section.label}
                </span>
            )}
            {section.tabs.map(t => (
                <a key={t.label} href={hrefFor(t.route)}
                    className={`rounded-lg px-3 py-1.5 text-sm font-medium transition ${
                        t.route.page === activePage ? "bg-recovery text-white" : "text-slate-600 hover:bg-slate-100"
                    }`}>
                    {t.label}
                </a>
            ))}
        </div>
    );
}
