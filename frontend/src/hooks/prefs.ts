import { useEffect, useState } from "react";
import type { LangCode } from "@/api/types";

export interface Prefs {
  lang: LangCode;
  rate: number;
  textScale: number;
  autoRead: boolean;
  voice: "Female" | "Male";
  keepHistory: boolean;
}

export const DEFAULT_PREFS: Prefs = { lang: "ta", rate: 1, textScale: 1, autoRead: true, voice: "Female", keepHistory: true };
const KEY = "sandesh-saathi-prefs";

function load(): Prefs {
  try {
    const raw = window.localStorage.getItem(KEY);
    if (!raw) return DEFAULT_PREFS;
    return { ...DEFAULT_PREFS, ...(JSON.parse(raw) as Partial<Prefs>) };
  } catch {
    return DEFAULT_PREFS;
  }
}

export function usePrefs() {
  const [prefs, setPrefs] = useState<Prefs>(load);
  useEffect(() => {
    try { window.localStorage.setItem(KEY, JSON.stringify(prefs)); } catch { /* storage unavailable */ }
  }, [prefs]);
  const update = <K extends keyof Prefs>(k: K, v: Prefs[K]) => setPrefs((p) => ({ ...p, [k]: v }));
  const reset = () => {
    try { window.localStorage.removeItem(KEY); } catch { /* ignore */ }
    setPrefs(DEFAULT_PREFS);
  };
  return { prefs, update, reset };
}
