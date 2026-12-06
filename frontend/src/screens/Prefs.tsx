import { useState } from "react";
import { BellDot, Check, Cpu, Gauge, Languages, Layers, Lock, ShieldCheck, Trash2, Type, UserRound, Volume2 } from "lucide-react";
import type { LangCode } from "@/api/types";
import { api, errorText } from "@/api/client";
import type { Prefs } from "@/hooks/prefs";
import { ErrorBanner, Pill, SheetHeader, Toggle } from "@/components/primitives";
import { useSaathi } from "@/state/session";
import { orderLangs } from "./shared";

export function PrefsScreen({ prefs, update, resetPrefs, setLang, onBack, onClose }: {
  prefs: Prefs; update: <K extends keyof Prefs>(k: K, v: Prefs[K]) => void; resetPrefs: () => void; setLang: (l: LangCode) => void; onBack: () => void; onClose: () => void;
}) {
  const { caps, resetSession } = useSaathi();
  const langs = orderLangs(caps?.languages);
  const [cleared, setCleared] = useState<string | null>(null);
  const [clearing, setClearing] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const clear = async () => {
    setClearing(true); setErr(null);
    try {
      const r = await api.clearPrivacy();
      resetSession();
      resetPrefs();
      const n = Object.values(r).filter((v) => typeof v === "number").reduce((a, b) => a + (b as number), 0);
      setCleared(`Cleared ${n} stored item${n === 1 ? "" : "s"}`);
    } catch (e) {
      setErr(errorText(e));
    } finally {
      setClearing(false);
    }
  };
  const p = caps?.providers;
  return (
    <div className="flex h-full flex-col">
      <SheetHeader title="Preferences" sub="Saved in this browser" onBack={onBack} onClose={onClose} />
      <div className="no-scrollbar flex-1 space-y-5 overflow-y-auto px-5 pb-6">
        <section>
          <div className="mb-2 flex items-center gap-2 text-[13px] font-bold uppercase tracking-wide text-[#6750A4]"><Languages className="h-4 w-4" />Preferred language</div>
          <div className="grid grid-cols-2 gap-2">
            {langs.map((l) => (
              <button key={l.code} data-testid={`pref-lang-${l.code}`} aria-pressed={prefs.lang === l.code} onClick={() => setLang(l.code)}
                className={`flex h-16 flex-col items-start justify-center rounded-2xl border-2 px-4 text-left transition ${prefs.lang === l.code ? "border-[#6750A4] bg-[#E9E2FF]" : "border-[#E4DEF4] bg-white"}`}>
                <span className="text-[16px] font-bold">{l.native}</span><span className="text-[12px] text-[#5d5a6e]">{l.name}</span>
              </button>
            ))}
          </div>
        </section>
        <section>
          <div className="mb-2 flex items-center gap-2 text-[13px] font-bold uppercase tracking-wide text-[#6750A4]"><Gauge className="h-4 w-4" />Voice speed</div>
          <div className="flex rounded-full bg-[#EFEBF8] p-1">
            {[0.75, 1, 1.25].map((r) => (
              <button key={r} data-testid={`pref-rate-${r}`} aria-pressed={prefs.rate === r} onClick={() => update("rate", r)} className={`h-11 flex-1 rounded-full text-[14px] font-bold transition ${prefs.rate === r ? "bg-white text-[#6750A4] shadow" : "text-[#5d5a6e]"}`}>
                {r === 0.75 ? "Slow" : r === 1 ? "Normal" : "Fast"}
              </button>
            ))}
          </div>
        </section>
        <section>
          <div className="mb-2 flex items-center gap-2 text-[13px] font-bold uppercase tracking-wide text-[#6750A4]"><Type className="h-4 w-4" />Text size</div>
          <div className="flex rounded-full bg-[#EFEBF8] p-1">
            {[1, 1.15, 1.3].map((s, i) => (
              <button key={s} data-testid={`pref-text-${i}`} aria-pressed={prefs.textScale === s} aria-label={`Text size ${i + 1}`} onClick={() => update("textScale", s)} className={`h-11 flex-1 rounded-full font-bold transition ${prefs.textScale === s ? "bg-white text-[#6750A4] shadow" : "text-[#5d5a6e]"}`} style={{ fontSize: 13 + i * 3 }}>Aa</button>
            ))}
          </div>
          <p className="mt-3 rounded-2xl bg-white p-3 text-[#20202A]" style={{ fontSize: 15 * prefs.textScale }} lang="ta">டிசம்பர் 15-க்கு முன் ₹2,450 செலுத்த வேண்டும்.</p>
        </section>
        <button data-testid="pref-autoread" role="switch" aria-checked={prefs.autoRead} onClick={() => update("autoRead", !prefs.autoRead)} className="flex w-full items-center gap-3 rounded-2xl border border-[#E4DEF4] bg-white p-4 text-left">
          <Volume2 className="h-5 w-5 text-[#6750A4]" />
          <span className="flex-1"><span className="block text-[15px] font-semibold">Read explanations aloud</span><span className="block text-[12.5px] text-[#5d5a6e]">Uses your browser's voice for the chosen language</span></span>
          <Toggle on={prefs.autoRead} />
        </button>
        <section>
          <div className="mb-2 flex items-center gap-2 text-[13px] font-bold uppercase tracking-wide text-[#6750A4]"><UserRound className="h-4 w-4" />Assistant voice</div>
          <div className="flex rounded-full bg-[#EFEBF8] p-1">
            {(["Female", "Male"] as const).map((v) => (
              <button key={v} data-testid={`pref-voice-${v}`} aria-pressed={prefs.voice === v} onClick={() => update("voice", v)} className={`h-11 flex-1 rounded-full text-[14px] font-bold transition ${prefs.voice === v ? "bg-white text-[#6750A4] shadow" : "text-[#5d5a6e]"}`}>{v} · Warm</button>
            ))}
          </div>
          <div className="mt-1.5 text-[11.5px] text-[#77748a]">Used when your device has a matching voice installed.</div>
        </section>
        <section className="space-y-2">
          <div className="mb-2 flex items-center gap-2 text-[13px] font-bold uppercase tracking-wide text-[#6750A4]"><ShieldCheck className="h-4 w-4" />Permissions</div>
          {[{ icon: BellDot, t: "Notification access", d: "Reads incoming message notifications" }, { icon: Layers, t: "Overlay permission", d: "Shows the floating button over apps" }].map((x) => (
            <div key={x.t} className="flex items-center gap-3 rounded-2xl border border-[#E4DEF4] bg-white p-4" data-testid={`status-${x.t}`}>
              <x.icon className="h-5 w-5 text-[#6750A4]" />
              <span className="flex-1"><span className="block text-[15px] font-semibold">{x.t}</span><span className="block text-[12.5px] text-[#5d5a6e]">{x.d}</span></span>
              <Pill tone="green"><Check className="h-3 w-3" />Allowed (simulated)</Pill>
            </div>
          ))}
        </section>
        <section className="space-y-2">
          <div className="mb-2 flex items-center gap-2 text-[13px] font-bold uppercase tracking-wide text-[#6750A4]"><Lock className="h-4 w-4" />Privacy and data</div>
          <button data-testid="pref-history" role="switch" aria-checked={prefs.keepHistory} onClick={() => update("keepHistory", !prefs.keepHistory)} className="flex w-full items-center gap-3 rounded-2xl border border-[#E4DEF4] bg-white p-4 text-left">
            <span className="flex-1"><span className="block text-[15px] font-semibold">Keep conversation on screen</span><span className="block text-[12.5px] text-[#5d5a6e]">When off, the current conversation is forgotten when you close Saathi</span></span>
            <Toggle on={prefs.keepHistory} />
          </button>
          {err && <ErrorBanner message={err} testId="error-clear" />}
          <button data-testid="pref-clear" disabled={clearing} onClick={() => void clear()} className="flex h-14 w-full items-center justify-center gap-2 rounded-2xl border border-[#F2C9CF] bg-white text-[15px] font-bold text-[#A3283A] disabled:opacity-60">
            <Trash2 className="h-5 w-5" />{clearing ? "Clearing..." : cleared ? "History cleared" : "Clear my data"}
          </button>
          {cleared && <div className="text-center text-[12px] text-[#5d5a6e]" data-testid="text-cleared">{cleared}</div>}
        </section>
        <section className="rounded-2xl border border-[#E4DEF4] bg-white p-4 text-[12.5px] text-[#5d5a6e]">
          <div className="mb-2 flex items-center gap-2 text-[13px] font-bold uppercase tracking-wide text-[#6750A4]"><Cpu className="h-4 w-4" />AI providers</div>
          {p ? (
            <ul className="space-y-1">
              <li data-testid="text-provider-llm">Language model: <b>{p.llm.name}</b>{p.llm.model ? ` (${p.llm.model})` : ""}{p.llm.mock ? " — mock, rule-based" : ""}</li>
              <li data-testid="text-provider-url">Link reputation: <b>{p.url_reputation.name}</b>{p.url_reputation.mock ? " — mock" : ""}</li>
              <li>Delivery: <b>{p.delivery.name}</b>{p.delivery.mock ? " — simulated" : ""}</li>
              <li>Workflow memory: <b>{p.checkpointer}</b></li>
            </ul>
          ) : <span>Not loaded</span>}
        </section>
        <div className="flex gap-3 rounded-2xl bg-[#E9E2FF] p-4 text-[13px] leading-relaxed text-[#4B3A86]">
          <ShieldCheck className="h-5 w-5 shrink-0" />Saathi only reads messages you open with it, and never sends anything, opens links or creates reminders without your confirmation.
        </div>
      </div>
    </div>
  );
}
