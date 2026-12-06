import { useEffect, useRef, useState } from "react";
import { motion } from "framer-motion";
import { Mic, Send } from "lucide-react";
import type { Message } from "@/api/types";
import { speak, useRecognition } from "@/hooks/speech";
import type { Prefs } from "@/hooks/prefs";
import { ErrorBanner, KindIcon, SheetHeader, WaveGlyph, Waveform, preview } from "@/components/primitives";
import { noteFor, useSaathi } from "@/state/session";
import { localeFor, orderLangs, type Screen } from "./shared";

const OPENABLE: Partial<Record<string, { screen: Screen; label: string }>> = {
  reminder: { screen: "reminder", label: "View reminder" },
  reply: { screen: "reply", label: "View reply" },
  forward: { screen: "forward", label: "Choose contact" },
  link: { screen: "link", label: "View link check" },
  details: { screen: "details", label: "View details" },
};

export function VoiceScreen({ prefs, onBack, onClose, onOpen, onPick }: {
  prefs: Prefs; onBack: () => void; onClose: () => void; onOpen: (s: Screen) => void; onPick: (m: Message) => void;
}) {
  const { session, busy, error, setError, ask, seedBubble, caps, messages } = useSaathi();
  const langs = orderLangs(caps?.languages);
  const locale = localeFor(langs, session.explanation?.language ?? prefs.lang);
  const rec = useRecognition(locale);
  const [typed, setTyped] = useState("");
  const [suggest, setSuggest] = useState<Screen | null>(null);
  const scroller = useRef<HTMLDivElement>(null);
  const input = useRef<HTMLInputElement>(null);
  const seeded = useRef(false);

  useEffect(() => {
    if (!seeded.current && session.explanation && session.bubbles.length === 0) {
      seeded.current = true;
      seedBubble({ from: "saathi", text: session.explanation.text, note: noteFor(session.explanation) });
    }
  }, [session.explanation, session.bubbles.length, seedBubble]);
  useEffect(() => { scroller.current?.scrollTo?.({ top: 99999, behavior: "smooth" }); }, [session.bubbles.length, busy]);

  const send = async (text: string, channel: "text" | "voice_transcript") => {
    if (!text.trim()) return;
    setSuggest(null);
    const r = await ask(text.trim(), channel);
    if (!r) return;
    const target = r.next_screen ? OPENABLE[r.next_screen]?.screen ?? null : null;
    setSuggest(target);
    const reply = r.clarification ?? r.assistant?.text;
    if (reply && prefs.autoRead) speak(reply, localeFor(langs, r.assistant?.language ?? prefs.lang), prefs.rate, prefs.voice);
  };
  const mic = () => {
    if (rec.listening) { rec.stop(); return; }
    if (!rec.supported) { input.current?.focus(); rec.setError("Voice input isn't supported in this browser — please type your question."); return; }
    rec.start((t) => void send(t, "voice_transcript"));
  };

  if (!session.threadId) {
    return (
      <div className="flex h-full flex-col">
        <SheetHeader title="Talk to Saathi" sub="Pick a message to talk about" onBack={onBack} onClose={onClose} />
        <div className="no-scrollbar flex-1 space-y-2 overflow-y-auto px-5 pb-4" data-testid="list-voice-pick">
          {messages.map((m) => (
            <button key={m.id} data-testid={`voice-pick-${m.id}`} onClick={() => onPick(m)} className="flex w-full items-center gap-3 rounded-2xl border border-[#E4DEF4] bg-white p-3 text-left">
              <KindIcon m={m} />
              <span className="min-w-0 flex-1"><span className="block text-[15px] font-bold">{m.sender}</span><span className="block truncate text-[12.5px] text-[#5d5a6e]">{preview(m.content, 60)}</span></span>
            </button>
          ))}
        </div>
      </div>
    );
  }

  const lastSaathi = [...session.bubbles].reverse().find((b) => b.from === "saathi");
  const sub = `${langs.find((l) => l.code === (session.explanation?.language ?? prefs.lang))?.name ?? ""} · ${session.message?.sender ?? ""}`;
  const thinking = busy === "turn";
  const open = suggest ? Object.values(OPENABLE).find((o) => o?.screen === suggest) : undefined;
  return (
    <div className="flex h-full flex-col">
      <SheetHeader title="Talk to Saathi" sub={sub} onBack={onBack} onClose={onClose} />
      <div className="mx-5 mb-3 flex items-center gap-3 rounded-[22px] bg-white p-3 shadow-[0_10px_26px_-16px_rgba(103,80,164,.6)]">
        <div className="ss-grad relative grid h-12 w-12 shrink-0 place-items-center rounded-full">{(rec.listening || thinking) && <span className="ss-grad ss-ring absolute inset-0 rounded-full" />}<WaveGlyph bars={4} active={rec.listening || thinking} className="relative scale-75" /></div>
        <div className="min-w-0 flex-1"><div className="text-[11px] font-bold uppercase tracking-wide text-[#6750A4]">Latest from Saathi</div>
          <div className="line-clamp-2 text-[13.5px] font-medium" data-testid="text-current-spoken">{lastSaathi?.text ?? "..."}</div></div>
      </div>
      <div ref={scroller} className="no-scrollbar flex-1 space-y-3 overflow-y-auto px-5 pb-4" aria-live="polite">
        {session.bubbles.map((b, i) => (
          <motion.div key={b.id} initial={{ opacity: 0, y: 12, scale: 0.96 }} animate={{ opacity: 1, y: 0, scale: 1 }} className={`flex ${b.from === "user" ? "justify-end" : "justify-start"}`} data-testid={`bubble-voice-${i}`}>
            <div className={`max-w-[82%] rounded-3xl px-4 py-3 ${b.from === "user" ? "rounded-br-md bg-[#5265D8] text-white" : "rounded-bl-md bg-white text-[#20202A] shadow-[0_8px_24px_-16px_rgba(103,80,164,.7)]"}`}>
              {b.from === "saathi" && <div className="mb-1 flex items-center gap-1.5 text-[11px] font-bold text-[#6750A4]"><span className="ss-grad grid h-5 w-5 place-items-center rounded-full"><WaveGlyph bars={3} active={false} className="scale-[.45]" /></span>Saathi</div>}
              <div className="break-words font-medium leading-relaxed" style={{ fontSize: 16 * prefs.textScale }}>{b.text}</div>
              {b.channel === "voice_transcript" && <div className="mt-1 text-[11px] text-white/75">🎙 voice</div>}
              {b.note && <div className="mt-1 text-[11.5px] text-[#7A4B00]" data-testid="text-bubble-note">{b.note}</div>}
            </div>
          </motion.div>
        ))}
        {thinking && <div className="text-[13px] font-semibold text-[#6750A4]" data-testid="status-thinking">Saathi is thinking...</div>}
        {open && !busy && (
          <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="flex gap-2 pt-1">
            <button data-testid="button-voice-open" onClick={() => onOpen(open.screen)} className="ss-grad h-11 flex-1 rounded-full text-[14px] font-bold text-white">{open.label}</button>
          </motion.div>
        )}
        {error && <ErrorBanner message={error} onDismiss={() => setError(null)} testId="error-voice" />}
      </div>
      <form className="flex gap-2 px-5 pb-1" onSubmit={(e) => { e.preventDefault(); const t = typed; setTyped(""); void send(t, "text"); }}>
        <input ref={input} data-testid="input-voice-text" value={typed} maxLength={500} onChange={(e) => setTyped(e.target.value)} placeholder="Type a question, e.g. When is it due?" aria-label="Question"
          className="h-11 min-w-0 flex-1 rounded-full border border-[#CFC6EC] bg-white px-4 text-[14px] outline-none focus:border-[#6750A4]" />
        <button type="submit" data-testid="button-voice-send" aria-label="Send question" disabled={!typed.trim() || !!busy} className="ss-grad grid h-11 w-11 place-items-center rounded-full text-white disabled:opacity-50"><Send className="h-4 w-4" /></button>
      </form>
      <div className="flex flex-col items-center gap-2 pb-4 pt-2">
        <div className="w-full px-5"><Waveform playing={rec.listening || thinking} progress={0} /></div>
        <div className="h-5 text-[13px] font-semibold text-[#6750A4]" data-testid="status-mic">
          {rec.listening ? "Listening..." : thinking ? "Saathi is answering..." : rec.supported ? "Tap the mic to speak" : "Type your question above"}
        </div>
        <div className="relative grid h-20 w-20 place-items-center">
          {rec.listening && [0, 1, 2].map((i) => (
            <motion.span key={i} className="absolute inset-0 rounded-full bg-[#6750A4]" initial={{ scale: 0.8, opacity: 0.35 }} animate={{ scale: 1.7, opacity: 0 }} transition={{ duration: 1.8, repeat: Infinity, delay: i * 0.6 }} />
          ))}
          <motion.button whileTap={{ scale: 0.9 }} data-testid="button-mic" aria-label={rec.listening ? "Stop listening" : "Microphone"} onClick={mic} disabled={thinking} className="ss-grad relative grid h-[72px] w-[72px] place-items-center rounded-full shadow-xl disabled:opacity-70">
            {thinking ? <WaveGlyph /> : <Mic className="h-8 w-8 text-white" />}
          </motion.button>
        </div>
        {rec.error && <div className="px-5 text-center text-[11.5px] text-[#7A4B00]" data-testid="text-mic-error">{rec.error}</div>}
        <div className="text-[11px] text-[#77748a]">Speech is recognised by your browser; only the text is sent to Saathi.</div>
      </div>
    </div>
  );
}
