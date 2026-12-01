import { createContext, useContext } from "react";

export type Theme = "light" | "dark";

const KEY = "sentinelflow-theme";

export function initialTheme(): Theme {
    try {
        const saved = localStorage.getItem(KEY);
        if (saved === "light" || saved === "dark") return saved;
    } catch {
        // storage blocked: fall back to default
    }
    return "dark";
}

export function saveTheme(theme: Theme) {
    try {
        localStorage.setItem(KEY, theme);
    } catch {
        // ignore
    }
}

export const ThemeContext = createContext<{ theme: Theme; toggle: () => void }>({
    theme: "dark",
    toggle: () => {},
});

export function useTheme() {
    return useContext(ThemeContext);
}

// Colors for SVG / chart code, which can't use Tailwind classes.
export function chartColors(theme: Theme) {
    return theme === "dark"
        ? { grid: "#263650", axis: "#8392a8", tooltipBg: "#111c2e", tooltipBorder: "#263650", text: "#e2e8f0", cursor: "#162236", bar: "#3b82f6", line: "#3b82f6" }
        : { grid: "#e2e8f0", axis: "#94a3b8", tooltipBg: "#ffffff", tooltipBorder: "#e2e8f0", text: "#172E49", cursor: "#f1f5f9", bar: "#172E49", line: "#2563EB" };
}
