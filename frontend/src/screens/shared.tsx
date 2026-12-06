import { motion } from "framer-motion";
import type { Language, LangCode, WorkflowResponse } from "@/api/types";

export const TAGLINE = "Sandesh Saathi – Understand Every Message. Take Every Action. In Your Own Language.";

export type Screen = "messages" | "inbox" | "understand" | "actions" | "reminder" | "reply" | "voice" | "prefs" | "details" | "forward" | "link";

/** Used until /config/capabilities has loaded. */
export const FALLBACK_LANGS: Language[] = [
  { code: "ta", name: "Tamil", native: "தமிழ்", speech_locale: "ta-IN" },
  { code: "hi", name: "Hindi", native: "हिन्दी", speech_locale: "hi-IN" },
  { code: "en", name: "English", native: "English", speech_locale: "en-IN" },
  { code: "te", name: "Telugu", native: "తెలుగు", speech_locale: "te-IN" },
  { code: "kn", name: "Kannada", native: "ಕನ್ನಡ", speech_locale: "kn-IN" },
  { code: "ml", name: "Malayalam", native: "മലയാളം", speech_locale: "ml-IN" },
  { code: "hinglish", name: "Hinglish", native: "Hinglish", speech_locale: "hi-IN" },
  { code: "tanglish", name: "Tanglish", native: "Tanglish", speech_locale: "ta-IN" },
];

const ORDER: LangCode[] = ["ta", "hi", "en", "te", "kn", "ml", "hinglish", "tanglish"];
export function orderLangs(langs: Language[] | undefined) {
  const list = langs?.length ? langs : FALLBACK_LANGS;
  return [...list].sort((a, b) => ORDER.indexOf(a.code) - ORDER.indexOf(b.code));
}

export function localeFor(langs: Language[], code: string) {
  return langs.find((l) => l.code === code)?.speech_locale ?? "en-IN";
}

export const SCREEN_FOR: Record<string, Screen> = {
  understand: "understand", voice: "voice", reminder: "reminder", reply: "reply", forward: "forward", link: "link", details: "details",
};

export function screenFor(r: WorkflowResponse | null): Screen | null {
  return r?.next_screen ? SCREEN_FOR[r.next_screen] ?? null : null;
}

export function LangSwitcher({ langs, lang, setLang, disabled }: { langs: Language[]; lang: LangCode; setLang: (l: LangCode) => void; disabled?: boolean }) {
  return (
    <div className="no-scrollbar -mx-5 flex gap-2 overflow-x-auto px-5 pb-1" role="tablist" aria-label="Explanation language">
      {langs.map((l) => (
        <button key={l.code} role="tab" aria-selected={lang === l.code} data-testid={`lang-${l.code}`} disabled={disabled} onClick={() => setLang(l.code)}
          className={`relative h-10 shrink-0 rounded-full px-4 text-[14px] font-semibold transition disabled:opacity-60 ${lang === l.code ? "text-white" : "bg-[#EFEBF8] text-[#4B3A86]"}`}>
          {lang === l.code && <motion.span layoutId="lang-pill" className="ss-grad absolute inset-0 rounded-full" transition={{ type: "spring", stiffness: 500, damping: 35 }} />}
          <span className="relative">{l.native}</span>
        </button>
      ))}
    </div>
  );
}
