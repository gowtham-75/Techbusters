import { useEffect, useRef, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { Bell, ChevronRight, Forward, Info, Link2, MessageSquareText, Mic, Pause, Play, RotateCcw, Send, ShieldCheck, Sparkles, Zap } from "lucide-react";
import type { ActionType, LangCode } from "@/api/types";
import { useNarration, useRecognition } from "@/hooks/speech";
import type { Prefs } from "@/hooks/prefs";
import { AgentLog } from "@/components/AgentLog";
import { ScamAwarenessCard } from "@/components/ScamAwarenessCard";
import { CATEGORY_TAG, ErrorBanner, IconBtn, InfoNote, KindIcon, Loading, Pill, PrimaryBtn, SheetHeader, Waveform, priorityTone } from "@/components/primitives";
import { useSaathi } from "@/state/session";
import { LangSwitcher, localeFor, orderLangs } from "./shared";

export function UnderstandScreen({ prefs, setLang, onBack, onAct, onClose, onCheckLink }: {
  prefs: Prefs; setLang: (l: LangCode) => void; onBack: () => void; onAct: () => void; onClose: () => void; onCheckLink: () => void;
}) {
  const { session, busy, error, caps, openMessage, setError } = useSaathi();
  const langs = orderLangs(caps?.languages);
  const m = session.message;
  const a = session.analysis;
  const exp = session.explanation;
  const text = exp?.text ?? "";
  const n = useNarration(text, localeFor(langs, exp?.language ?? prefs.lang), prefs.rate, prefs.voice);
  const autoplayed = useRef<string | null>(null);
  useEffect(() => {
    if (!text || !prefs.autoRead || autoplayed.current === text) return;
    autoplayed.current = text;
    const t = window.setTimeout(() => n.play(), 650);
    return () => window.clearTimeout(t);
  }, [text]); // eslint-disable-line react-hooks/exhaustive-deps

  if (!m) return <Loading label="Choose a message first" />;
  if (!a || !exp) {
    if (busy === "analyze") return <Loading label="Saathi is reading the message..." testId="status-analyzing" />;
    return (
      <div className="flex h-full flex-col">
        <SheetHeader title={m.sender} sub="Explained by Sandesh Saathi" onBack={onBack} onClose={onClose} />
        <div className="px-5"><ErrorBanner message={error ?? "Could not explain this message."} onRetry={() => { setError(null); void openMessage(m, prefs.lang); }} testId="error-understand" /></div>
      </div>
    );
  }
  const secs = Math.round(n.duration);
  const mins = (s: number) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
  const translationNote = exp.notes?.length ? exp.notes.join(" ") : exp.translation_status !== "ok" ? `Translation status: ${exp.translation_status}` : null;
  return (
    <div className="flex h-full flex-col">
      <SheetHeader title={m.sender} sub={`Explained by Sandesh Saathi · ${exp.mock ? "mock AI" : exp.provider}`} onBack={onBack} onClose={onClose} />
      <div className="no-scrollbar flex-1 space-y-4 overflow-y-auto px-5 pb-4">
        <div className="rounded-[24px] bg-[#ECE8F5] p-4" data-testid="text-original-message">
          <div className="mb-1.5 flex items-center gap-2 text-[12px] font-bold uppercase tracking-wide text-[#5d5a6e]"><KindIcon m={m} size="h-7 w-7 [&>svg]:h-4 [&>svg]:w-4" />Selected message · {m.sender}</div>
          <p className="break-words text-[15px] leading-relaxed text-[#20202A]">"{m.content}"</p>
          <div className="mt-1.5 text-[11.5px] text-[#77748a]">{m.source} · {m.timestamp_label}</div>
        </div>
        <LangSwitcher langs={langs} lang={prefs.lang} setLang={setLang} disabled={busy === "language"} />
        {error && <ErrorBanner message={error} onDismiss={() => setError(null)} />}
        {a.security && <ScamAwarenessCard assessment={a.security} />}
        <div className="rounded-[28px] bg-white p-5 shadow-[0_16px_40px_-20px_rgba(103,80,164,.6)]">
          <div className="mb-3 flex items-center gap-2">
            <Pill tone={priorityTone(a.priority)}>{CATEGORY_TAG[a.category]}</Pill>
            <span className="text-[12px] text-[#77748a]">{busy === "language" ? "Translating..." : "Simple explanation"}</span>
          </div>
          <AnimatePresence mode="wait">
            <motion.p key={text} initial={{ opacity: 0, y: 8 }} animate={{ opacity: busy === "language" ? 0.5 : 1, y: 0 }} exit={{ opacity: 0, y: -8 }} transition={{ duration: 0.25 }}
              data-testid="text-explanation" lang={exp.language} className="font-medium leading-[1.65] text-[#20202A]" style={{ fontSize: 17 * prefs.textScale }}>
              {text}
            </motion.p>
          </AnimatePresence>
          {translationNote && <div className="mt-3"><InfoNote testId="text-translation-note">{translationNote}</InfoNote></div>}
          <div className="mt-5 rounded-3xl bg-[#F4F1FD] p-3">
            <Waveform playing={n.playing} progress={n.progress} />
            <div className="mt-2 flex items-center gap-3">
              <motion.button whileTap={{ scale: 0.9 }} data-testid="button-play-pause" aria-label={n.playing ? "Pause" : "Play"} onClick={n.playing ? n.pause : n.play}
                className="ss-grad grid h-14 w-14 place-items-center rounded-full text-white shadow-lg">
                {n.playing ? <Pause className="h-6 w-6" fill="white" /> : <Play className="ml-0.5 h-6 w-6" fill="white" />}
              </motion.button>
              <div className="flex-1">
                <div className="text-[14px] font-bold text-[#4B3A86]" data-testid="status-narration">{n.playing ? "Speaking..." : n.progress >= 1 ? "Finished" : n.progress > 0 ? "Paused" : "Listen"}</div>
                <div className="font-mono text-[12px] text-[#77748a]">{mins(n.progress * secs)} / {mins(secs)} · {prefs.rate}x</div>
              </div>
              <IconBtn label="Replay" testId="button-replay" onClick={n.replay}><RotateCcw className="h-5 w-5 text-[#6750A4]" /></IconBtn>
            </div>
            {!n.supported && <div className="mt-2 text-[11.5px] text-[#7A4B00]" data-testid="text-voice-unsupported">Voice playback isn't available in this browser — the text above is the full explanation.</div>}
            {n.supported && !n.voiceAvailable && <div className="mt-2 text-[11.5px] text-[#7A4B00]" data-testid="text-voice-missing">No voice for this language is installed on this device; your browser may use a default voice.</div>}
          </div>
        </div>
        {a.urls.length > 0 && (
          <div className="rounded-[24px] border border-[#F2D9A8] bg-[#FFFAF0] p-4" data-testid="card-link-warning">
            <div className="mb-1 flex items-center gap-2 text-[12px] font-bold uppercase tracking-wide text-[#7A4B00]"><Link2 className="h-4 w-4" />This message contains a link</div>
            {a.urls.map((url) => <div key={url} className="break-all font-mono text-[12.5px] text-[#3c3a4a]">{url}</div>)}
            <button data-testid="button-check-link" onClick={onCheckLink} disabled={busy === "url"} className="mt-3 flex h-11 w-full items-center justify-center gap-2 rounded-full bg-white text-[14px] font-bold text-[#6750A4] shadow-sm disabled:opacity-60">
              <ShieldCheck className="h-4 w-4" />{busy === "url" ? "Checking..." : "Check link safety"}
            </button>
          </div>
        )}
        <div className="rounded-[24px] border border-[#E4DEF4] bg-white/70 p-4">
          <div className="mb-3 flex items-center gap-2 text-[12px] font-bold uppercase tracking-wide text-[#6750A4]"><Sparkles className="h-3.5 w-3.5" />AI Understanding</div>
          <dl className="space-y-2.5">
            {a.understanding.map((f) => (
              <div key={f.label} className="flex items-baseline justify-between gap-3 border-b border-dashed border-[#E4DEF4] pb-2 last:border-0 last:pb-0">
                <dt className="text-[13px] text-[#5d5a6e]">{f.label}</dt>
                <dd className="text-right text-[14.5px] font-bold text-[#20202A]" data-testid={`text-understanding-${f.label}`}>{f.value}</dd>
              </div>
            ))}
          </dl>
          {a.unknowns.length > 0 && (
            <div className="mt-3 text-[12.5px] text-[#5d5a6e]" data-testid="text-unknowns"><span className="font-semibold">Not mentioned: </span>{a.unknowns.join(" · ")}</div>
          )}
        </div>
        {a.caution && <div className="flex gap-2 rounded-2xl bg-[#FFF4E0] p-3 text-[13.5px] text-[#7A4B00]"><ShieldCheck className="h-5 w-5 shrink-0" />{a.caution}</div>}
        {session.userWarning && <InfoNote testId="text-user-warning">{session.userWarning}</InfoNote>}
      </div>
      <div className="px-5 pb-3 pt-2">
        <PrimaryBtn testId="button-what-next" onClick={onAct}><Zap className="h-5 w-5" />What can I do?</PrimaryBtn>
      </div>
    </div>
  );
}

const ACTION_META: Record<ActionType, { id: string; icon: typeof Info }> = {
  MORE_DETAILS: { id: "details", icon: Info },
  REPLY: { id: "reply", icon: MessageSquareText },
  SET_REMINDER: { id: "reminder", icon: Bell },
  FORWARD: { id: "forward", icon: Forward },
  ASK: { id: "ask", icon: Sparkles },
  CHECK_LINK_SAFETY: { id: "link", icon: ShieldCheck },
};

export function ActionsScreen({ prefs, onBack, onClose, onSelect, onFreeform }: {
  prefs: Prefs; onBack: () => void; onClose: () => void; onSelect: (t: ActionType) => void; onFreeform: (text: string, channel: "text" | "voice_transcript") => void;
}) {
  const { session, busy, error, setError, caps } = useSaathi();
  const langs = orderLangs(caps?.languages);
  const rec = useRecognition(localeFor(langs, prefs.lang));
  const [typed, setTyped] = useState("");
  const [showInput, setShowInput] = useState(false);
  const m = session.message;
  const mic = () => {
    if (rec.listening) { rec.stop(); return; }
    if (!rec.supported) { setShowInput(true); rec.setError("Voice input is not supported in this browser. Please type instead."); return; }
    rec.start((t) => onFreeform(t, "voice_transcript"));
  };
  return (
    <div className="flex h-full flex-col">
      <SheetHeader title="What would you like me to do?" sub={session.analysis?.summary ?? m?.sender} onBack={onBack} onClose={onClose} />
      <div className="no-scrollbar flex-1 space-y-2.5 overflow-y-auto px-5 pb-3 pt-1">
        {error && <ErrorBanner message={error} onDismiss={() => setError(null)} />}
        {session.lastWorkflow === "action" && session.assistant?.text && !busy && (
          <div className="rounded-2xl bg-[#E9E2FF] p-3 text-[13.5px] text-[#4B3A86]" data-testid="text-action-reply">{session.clarification ?? session.assistant.text}</div>
        )}
        {session.actions.map((it, i) => {
          const meta = ACTION_META[it.action_type] ?? { id: it.action_type.toLowerCase(), icon: Info };
          const sub = it.enabled ? it.description : it.disabled_reason ?? it.description;
          return (
            <motion.button key={it.action_type} initial={{ opacity: 0, x: 20 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: i * 0.05 }}
              whileTap={{ scale: 0.97 }} disabled={!it.enabled || !!busy} data-testid={`action-${meta.id}`} onClick={() => onSelect(it.action_type)}
              aria-describedby={`action-desc-${meta.id}`}
              className={`flex w-full items-center gap-3 rounded-[24px] p-3.5 text-left disabled:opacity-45 ${it.primary && it.enabled ? "ss-grad text-white shadow-[0_16px_30px_-14px_rgba(82,101,216,.9)]" : "border border-[#E4DEF4] bg-white"}`}>
              <span className={`w-6 text-center font-mono text-[18px] font-bold ${it.primary && it.enabled ? "text-white/80" : "text-[#a39dbb]"}`}>{it.number}</span>
              <span className={`grid h-12 w-12 shrink-0 place-items-center rounded-2xl ${it.primary && it.enabled ? "bg-white/20" : "bg-[#E9E2FF] text-[#6750A4]"}`}><meta.icon className="h-6 w-6" /></span>
              <span className="flex-1">
                <span className="block text-[16.5px] font-bold">{it.label}</span>
                <span id={`action-desc-${meta.id}`} className={`block text-[12.5px] ${it.primary && it.enabled ? "text-white/85" : "text-[#5d5a6e]"}`}>{sub}</span>
                {it.requires_approval && it.enabled && <span className={`mt-0.5 block text-[10.5px] font-semibold uppercase tracking-wide ${it.primary ? "text-white/75" : "text-[#6750A4]"}`}>Needs your confirmation</span>}
              </span>
              <ChevronRight className="h-5 w-5 opacity-70" />
            </motion.button>
          );
        })}
      </div>
      {(showInput || rec.error) && (
        <form className="flex gap-2 px-5 pb-1" onSubmit={(e) => { e.preventDefault(); if (typed.trim()) { onFreeform(typed.trim(), "text"); setTyped(""); } }}>
          <input data-testid="input-action-text" value={typed} onChange={(e) => setTyped(e.target.value)} maxLength={500} placeholder='Type a number, like "3", or what you want'
            className="h-11 min-w-0 flex-1 rounded-full border border-[#CFC6EC] bg-white px-4 text-[14px] outline-none focus:border-[#6750A4]" />
          <button type="submit" data-testid="button-action-submit" aria-label="Send" disabled={!typed.trim() || !!busy} className="ss-grad grid h-11 w-11 place-items-center rounded-full text-white disabled:opacity-50"><Send className="h-4 w-4" /></button>
        </form>
      )}
      {rec.error && <div className="px-5 text-[11.5px] text-[#7A4B00]" data-testid="text-mic-error">{rec.error}</div>}
      <div className="flex items-center gap-3 border-t border-[#ECE7F7] px-5 pb-3 pt-3">
        <motion.button whileTap={{ scale: 0.9 }} data-testid="button-action-mic" aria-label={rec.listening ? "Stop listening" : "Speak"} onClick={mic} className="ss-grad relative grid h-14 w-14 shrink-0 place-items-center rounded-full shadow-lg">
          <span className="ss-grad ss-ring absolute inset-0 rounded-full" /><Mic className="relative h-6 w-6 text-white" />
        </motion.button>
        <button className="text-left" onClick={() => setShowInput((v) => !v)} data-testid="button-action-type">
          <div className="text-[15px] font-bold text-[#4B3A86]">{rec.listening ? "Listening..." : "Or simply tell me what you want."}</div>
          <div className="text-[12px] text-[#77748a]">Say a number, like "three" — or tap here to type</div>
        </button>
      </div>
    </div>
  );
}

export function DetailsScreen({ onBack, onClose, onActions }: { onBack: () => void; onClose: () => void; onActions: () => void }) {
  const { session } = useSaathi();
  const m = session.message;
  const a = session.analysis;
  if (!m || !a) return <Loading label="Choose a message first" />;
  return (
    <div className="flex h-full flex-col">
      <SheetHeader title="More details" sub={m.sender} onBack={onBack} onClose={onClose} />
      <div className="no-scrollbar flex-1 space-y-3 overflow-y-auto px-5 pb-4">
        <div className="break-words rounded-[24px] bg-[#ECE8F5] p-4 text-[15px] leading-relaxed">"{m.content}"</div>
        {a.details.map((d, i) => (
          <motion.div key={i} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.08 }} className="flex gap-3 rounded-2xl border border-[#E4DEF4] bg-white p-4" data-testid={`text-detail-${i}`}>
            <span className="grid h-7 w-7 shrink-0 place-items-center rounded-full bg-[#E9E2FF] text-[13px] font-bold text-[#6750A4]">{i + 1}</span>
            <span className="break-words text-[15px] leading-snug">{d}</span>
          </motion.div>
        ))}
        {a.entities.length > 0 && (
          <div className="rounded-2xl border border-[#E4DEF4] bg-white p-4">
            <div className="mb-2 text-[12px] font-bold uppercase tracking-wide text-[#6750A4]">Evidence from the message</div>
            <ul className="space-y-2">
              {a.entities.map((e, i) => (
                <li key={i} className="text-[13px] leading-snug" data-testid={`text-entity-${e.type}`}>
                  <span className="font-bold">{e.value}</span> <Pill tone={e.certainty === "explicit" ? "green" : "amber"}>{e.certainty}</Pill>
                  <div className="text-[12px] text-[#5d5a6e]">"{e.evidence}"</div>
                  {e.note && <div className="text-[12px] text-[#7A4B00]">{e.note}</div>}
                </li>
              ))}
            </ul>
          </div>
        )}
        {a.caution && <div className="flex gap-2 rounded-2xl bg-[#FFF4E0] p-3 text-[13.5px] text-[#7A4B00]"><ShieldCheck className="h-5 w-5 shrink-0" />{a.caution}</div>}
        <div className="rounded-2xl border border-dashed border-[#CFC6EC] p-4"><AgentLog events={session.events} compact /></div>
        <div className="text-[11.5px] text-[#77748a]">Analysed by {a.analyzed_by}</div>
      </div>
      <div className="px-5 pb-3 pt-2"><PrimaryBtn testId="button-details-actions" onClick={onActions}>Back to actions</PrimaryBtn></div>
    </div>
  );
}
