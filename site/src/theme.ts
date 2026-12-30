import type { Measure } from "./measures";

const COLOURS = {
  light: {
    sea: "#1d5c6b", land: "#f4f2ee", abroad: "#c9d3d1", line: "#ffffff", none: "#c3cac6", pick: "#12262b",
    skill: ["#dfbdd8", "#c993bf", "#ae69a5", "#8c4485", "#682764", "#421040"],
    error: ["#8c4a12", "#c98438", "#ebcb9a", "#c3cac6", "#a9cfe6", "#4a94c6", "#155a8f"],
    ink: "#12262b", soft: "#54666a", grid: "#e3e8e7", sim: "#b0307c", rain: "#2f7fc1",
  },
  dark: {
    sea: "#0b2a32", land: "#26373c", abroad: "#1a2c31", line: "#122226", none: "#3a4a4e", pick: "#ffffff",
    skill: ["#50304e", "#74456f", "#985f92", "#bb7cb3", "#dba7d2", "#f6dcf0"],
    error: ["#f0a85a", "#b87430", "#6e4a24", "#5c6b6f", "#2a5672", "#4a90c0", "#9ad0f2"],
    ink: "#e4eceb", soft: "#9fb0b2", grid: "#26383d", sim: "#e06cae", rain: "#4f9ddb",
  },
};

const system = matchMedia("(prefers-color-scheme: dark)");

export function isDark(): boolean {
  const set = document.documentElement.dataset.theme;
  return set ? set === "dark" : system.matches;
}

export const colours = () => COLOURS[isDark() ? "dark" : "light"];

/** Class colours, low to high. Skill colours run from poor to good, whichever way the numbers go. */
export function ramp(m: Measure): string[] {
  const c = colours();
  if (m.kind === "error") return c.error;
  return m.best === 0 ? [...c.skill].reverse() : c.skill;
}

export function onThemeChange(run: () => void): void {
  system.addEventListener("change", run);
  new MutationObserver(run).observe(document.documentElement, { attributeFilter: ["data-theme"] });
}
