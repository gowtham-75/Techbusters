import { useEffect, useState, type ReactNode } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { Bell, BellRing, Calendar, Check, Clock, Edit3, ExternalLink, Forward, Link2, Mic, Search, Send, ShieldCheck, Sparkles, Volume2, Wand2, X } from "lucide-react";
import type { LangCode, Tone } from "@/api/types";
import { api } from "@/api/client";
import { speechSynthesisSupported, speak, useRecognition } from "@/hooks/speech";
import type { Prefs } from "@/hooks/prefs";
import { ApprovalDialog } from "@/components/ApprovalDialog";
import { UrlSafetyCard } from "@/components/UrlSafetyCard";
import { ErrorBanner, GhostBtn, InfoNote, Loading, PrimaryBtn, SheetHeader, SimTag, WaveGlyph, fmtDate, fmtTime } from "@/components/primitives";
import { noteFor, useSaathi } from "@/state/session";
import { localeFor, orderLangs } from "./shared";

function Done({ testId, title, children, onDone, doneTestId, doneLabel = "Back to messages" }: { testId: string; title: string; children?: ReactNode; onDone: () => void; doneTestId: string; doneLabel?: string }) {
  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="absolute inset-0 z-20 grid place-items-center bg-[#F8F7FC]/95 p-6 text-center" data-testid={testId}>
      <div>
        <motion.div initial={{ scale: 0, rotate: -40 }} animate={{ scale: 1, rotate: 0 }} transition={{ type: "spring", stiffness: 300, damping: 14 }} className="ss-grad mx-auto grid h-16 w-16 place-items-center rounded-full"><Check className="h-9 w-9 text-white" strokeWidth={3} /></motion.div>
        <div className="mt-4 text-[20px] font-extrabold">{title}</div>
        {children}
        <div className="mt-3 flex justify-center"><SimTag /></div>
        <PrimaryBtn testId={doneTestId} onClick={onDone} className="mt-6 h-12">{doneLabel}</PrimaryBtn>
      </div>
    </motion.div>
  );
}

/** The approved side-effect result for this screen's tool, if the last decision executed it. */
function useCompletion(tool: string) {
  const { session } = useSaathi();
  const r = session.result;
  return session.lastStatus === "COMPLETED" && r?.status === "success" && r.tool_name === tool ? r : null;
}

function withinOneTypo(left: string, right: string) {
  if (Math.abs(left.length - right.length) > 1) return false;
  let i = 0;
  let j = 0;
  let edits = 0;
  while (i < left.length && j < right.length) {
    if (left[i] === right[j]) { i += 1; j += 1; continue; }
    edits += 1;
    if (edits > 1) return false;
    if (left.length === right.length) {
      if (left[i] === right[j + 1] && left[i + 1] === right[j]) { i += 2; j += 2; continue; }
      i += 1; j += 1;
    } else if (left.length > right.length) i += 1;
    else j += 1;
  }
  return edits + (i < left.length || j < right.length ? 1 : 0) <= 1;
}

function contactMatches(name: string, query: string) {
  const normalizedName = name.toLocaleLowerCase().replace(/[^a-z0-9]/g, "");
  const normalizedQuery = query.toLocaleLowerCase().replace(/[^a-z0-9]/g, "");
  if (!normalizedQuery || normalizedName.includes(normalizedQuery)) return true;
  if (normalizedQuery.length < 4) return false;
  return name.toLocaleLowerCase().split(/[^a-z0-9]+/).some((part) =>
    withinOneTypo(part, normalizedQuery));
}

export function ReminderScreen({ prefs, onBack, onClose, onDone }: { prefs: Prefs; onBack: () => void; onClose: () => void; onDone: () => void }) {
  const { session, busy, error, setError, run, decide, caps } = useSaathi();
  const r = session.reminderDraft;
  const [title, setTitle] = useState(r?.title ?? "");
  const [date, setDate] = useState(r?.date ?? "");
  const [time, setTime] = useState(r?.time ?? "09:00");
  const [speakAloud, setSpeakAloud] = useState(r?.speak_aloud ?? true);
  const langs = orderLangs(caps?.languages);
  const locale = localeFor(langs, prefs.lang);
  const rec = useRecognition(locale);
  useEffect(() => {
    if (!r) return;
    setTitle(r.title); setDate(r.date ?? ""); setTime(r.time ?? "09:00"); setSpeakAloud(r.speak_aloud);
  }, [r]);
  const done = useCompletion("reminder_creation");
  const tid = session.threadId;
  useEffect(() => {
    if (!r?.date || !r.time || !r.title) return;
    const announcement = `Your reminder is to ${r.title} on ${fmtDate(r.date)} at ${fmtTime(r.time)}. Would you like to confirm this reminder?`;
    speak(announcement, locale, prefs.rate, prefs.voice);
  }, [r?.title, r?.date, r?.time, locale, prefs.rate, prefs.voice]);
  if (!tid) return <Loading label="Choose a message first" />;
  if (!r) {
    if (busy) return <Loading label="Preparing the reminder..." />;
    return (
      <div className="flex h-full flex-col">
        <SheetHeader title="Set reminder" onBack={onBack} onClose={onClose} />
        <div className="px-5"><ErrorBanner message={error ?? "No reminder draft yet."} onRetry={() => void run("reminder-draft", () => api.reminderDraft(tid))} /></div>
      </div>
    );
  }
  const save = () => void run("reminder", () => api.reminderCreate(tid, { title: title.trim(), date, time, speak_aloud: speakAloud }));
  const voiceCommand = () => {
    if (rec.listening) { rec.stop(); return; }
    rec.start(async (transcript) => {
      const command = transcript.trim();
      if (/^(yes|yeah|yep|confirm|confirmed|proceed|create reminder|save reminder)[.! ]*$/i.test(command)) {
        const proposal = await run("reminder", () => api.reminderCreate(tid, { title: title.trim(), date, time, speak_aloud: speakAloud }));
        const approval = proposal?.approval;
        if (approval) {
          await run("reminder-confirm", () => api.decide(approval.id, tid, approval.payload_hash, "approve"));
        }
        return;
      }
      if (/^(no|nope|cancel|don't|do not)[.! ]*$/i.test(command)) {
        speak("Okay, I won't create the reminder. You can change the details or confirm when ready.", locale, prefs.rate, prefs.voice);
        return;
      }
      if (!command) return;
      const revised = await run("reminder-revise", () => api.turn(tid, command, "voice_transcript", "reminder"));
      if (revised?.edit_understood === false) {
        speak("I couldn't identify the change. Please say a new title, date, or time.", locale, prefs.rate, prefs.voice);
      }
    });
  };
  const lang = langs.find((l) => l.code === session.explanation?.language)?.name ?? "your language";
  return (
    <div className="relative flex h-full flex-col">
      <SheetHeader title="Set reminder" sub={r.due_phrase ? `Due ${r.due_phrase}` : "No due date in the message"} onBack={onBack} onClose={onClose} />
      <div className="no-scrollbar flex-1 space-y-4 overflow-y-auto px-5 pb-4">
        <div className="flex items-start gap-2 rounded-2xl bg-[#E9E2FF] p-3 text-[13.5px] font-medium text-[#4B3A86]" data-testid="text-reminder-suggestion">
          <Sparkles className="mt-0.5 h-4 w-4 shrink-0" />
          <span>
            {r.due_phrase ? `Due ${r.due_phrase}. ` : ""}
            {r.date ? `I suggest a reminder on ${fmtDate(r.date)}${r.time ? ` at ${fmtTime(r.time)}` : ""}.` : "Please choose a date for the reminder."}
            {r.revision_note && <span className="block pt-1 text-[12.5px]">{r.revision_note}</span>}
          </span>
        </div>
        {r.needs_clarification && r.clarification_question && <InfoNote testId="text-reminder-clarify">{r.clarification_question}</InfoNote>}
        {(r.assumptions.length > 0 || r.ambiguities.length > 0) && (
          <ul className="space-y-1 rounded-2xl border border-[#F2D9A8] bg-[#FFFAF0] p-3 text-[12.5px] text-[#7A4B00]" data-testid="list-reminder-assumptions">
            {[...r.assumptions, ...r.ambiguities].map((x, i) => <li key={i}>• {x}</li>)}
          </ul>
        )}
        {session.message && <div className="break-words rounded-2xl bg-[#ECE8F5] p-3 text-[14px] leading-relaxed text-[#3c3a4a]" data-testid="text-reminder-original"><span className="font-semibold text-[#20202A]">{session.message.sender}: </span>"{session.message.content}"</div>}
        {error && <ErrorBanner message={error} onDismiss={() => setError(null)} testId="error-reminder" />}
        <label className="block">
          <span className="mb-1.5 block text-[13px] font-semibold text-[#5d5a6e]">Remind me to</span>
          <input data-testid="input-reminder-title" value={title} maxLength={200} onChange={(e) => setTitle(e.target.value)} className="h-14 w-full rounded-2xl border border-[#CFC6EC] bg-white px-4 text-[16px] font-semibold outline-none focus:border-[#6750A4] focus:ring-4 focus:ring-[#E9E2FF]" />
        </label>
        <div className="grid grid-cols-2 gap-3">
          <label className="block">
            <span className="mb-1.5 flex items-center gap-1 text-[13px] font-semibold text-[#5d5a6e]"><Calendar className="h-3.5 w-3.5" />Date</span>
            <input type="date" data-testid="input-reminder-date" value={date} onChange={(e) => setDate(e.target.value)} className="h-14 w-full rounded-2xl border border-[#CFC6EC] bg-white px-3 text-[15px] font-semibold outline-none focus:border-[#6750A4]" />
          </label>
          <label className="block">
            <span className="mb-1.5 flex items-center gap-1 text-[13px] font-semibold text-[#5d5a6e]"><Clock className="h-3.5 w-3.5" />Time</span>
            <input type="time" data-testid="input-reminder-time" value={time} onChange={(e) => setTime(e.target.value)} className="h-14 w-full rounded-2xl border border-[#CFC6EC] bg-white px-3 text-[15px] font-semibold outline-none focus:border-[#6750A4]" />
          </label>
        </div>
        <button data-testid="toggle-voice-alert" role="switch" aria-checked={speakAloud} onClick={() => setSpeakAloud((v) => !v)} className="flex w-full items-center gap-3 rounded-2xl border border-[#E4DEF4] bg-white p-4 text-left">
          <Volume2 className="h-5 w-5 text-[#6750A4]" />
          <span className="flex-1"><span className="block text-[15px] font-semibold">Speak the reminder aloud</span><span className="block text-[12.5px] text-[#5d5a6e]">In {lang}, at the set time</span></span>
          <span className={`relative h-8 w-14 rounded-full transition ${speakAloud ? "bg-[#6750A4]" : "bg-[#CFC6EC]"}`}>
            <motion.span layout className={`absolute top-1 h-6 w-6 rounded-full bg-white shadow ${speakAloud ? "right-1" : "left-1"}`} />
          </span>
        </button>
        <div className="rounded-2xl border border-[#E4DEF4] bg-white p-3">
          <div className="text-[13px] font-semibold text-[#4B3A86]">Voice confirmation</div>
          <p className="mt-1 text-[12px] text-[#5d5a6e]">Say “confirm” to create it, or describe a title, date, or time change.</p>
          <button type="button" data-testid="button-reminder-voice" aria-label={rec.listening ? "Stop reminder voice input" : "Confirm or change reminder by voice"} onClick={voiceCommand} disabled={!rec.supported || !!busy}
            className={`mt-2 flex h-11 w-full items-center justify-center gap-2 rounded-full font-semibold ${rec.listening ? "ss-grad text-white" : "bg-[#E9E2FF] text-[#6750A4]"} disabled:opacity-50`}>
            <Mic className="h-4 w-4" />{rec.listening ? "Listening…" : "Speak confirmation or change"}
          </button>
          {!rec.supported && <div className="mt-2 text-[11.5px] text-[#77748a]">Voice input isn't supported in this browser.</div>}
          {rec.error && <div className="mt-2 text-[11.5px] text-[#7A4B00]" role="alert">{rec.error}</div>}
          {speechSynthesisSupported() && <div className="mt-1 text-[11.5px] text-[#77748a]">Reminder details are read aloud when they change.</div>}
          {!speechSynthesisSupported() && <div className="mt-1 text-[11.5px] text-[#7A4B00]">Voice playback isn't supported in this browser. Review the reminder details on screen.</div>}
        </div>
        <div className="rounded-2xl border border-dashed border-[#CFC6EC] p-3 text-[12px] leading-relaxed text-[#5d5a6e]">
          Simulated: the reminder is stored by Sandesh Saathi only. No phone clock or calendar entry is created.
        </div>
      </div>
      <div className="px-5 pb-3 pt-2"><PrimaryBtn testId="button-save-reminder" busy={busy === "reminder"} disabled={!title.trim() || !date || !time || !!busy} onClick={save}><Bell className="h-5 w-5" />Save reminder</PrimaryBtn></div>
      <AnimatePresence>
        {session.approval && (
          <ApprovalDialog key={session.approval.id} approval={session.approval} title="Should I set this reminder?" icon={<BellRing className="h-7 w-7 text-[#6750A4]" />}
            approveLabel="Confirm Reminder" rejectLabel="Edit Details" busy={!!busy} error={error}
            testIds={{ dialog: "dialog-reminder-confirm", approve: "button-confirm-reminder", reject: "button-cancel-reminder" }} onDecide={(d) => void decide(d)}>
            <div className="text-[15px] font-bold">{String(session.approval.payload.title ?? title)}</div>
            <div className="mt-1 text-[14px] text-[#5d5a6e]">{fmtDate(String(session.approval.payload.date ?? date))} at {fmtTime(String(session.approval.payload.time ?? time))}</div>
          </ApprovalDialog>
        )}
        {done && (
          <Done testId="dialog-reminder-done" title="Your reminder has been successfully created!" doneTestId="button-reminder-done" doneLabel="Done" onDone={onDone}>
            <div className="mt-2 text-[14px] text-[#5d5a6e]" data-testid="text-reminder-success">{done.summary}</div>
          </Done>
        )}
      </AnimatePresence>
    </div>
  );
}

const TONES: Tone[] = ["polite", "professional", "friendly", "casual", "short"];

export function ReplyScreen({ prefs, onBack, onClose, onDone }: { prefs: Prefs; onBack: () => void; onClose: () => void; onDone: () => void }) {
  const { session, busy, error, setError, run, decide, caps } = useSaathi();
  const langs = orderLangs(caps?.languages);
  const d = session.replyDraft;
  const [text, setText] = useState(d?.text ?? "");
  const [editing, setEditing] = useState(false);
  const [instruction, setInstruction] = useState("");
  const rec = useRecognition(localeFor(langs, prefs.lang));
  const voiceMessage = () => {
    if (rec.listening) { rec.stop(); return; }
    setEditing(true);
    rec.start((transcript) => setText(transcript));
  };
  useEffect(() => { if (d) setText(d.text); }, [d]);
  const done = useCompletion("simulated_send");
  const tid = session.threadId;
  if (!tid) return <Loading label="Choose a message first" />;
  if (!d) {
    if (busy) return <Loading label="Writing a reply..." />;
    return (
      <div className="flex h-full flex-col">
        <SheetHeader title="Reply to Message" onBack={onBack} onClose={onClose} />
        <div className="px-5"><ErrorBanner message={error ?? "No reply draft yet."} onRetry={() => void run("reply-draft", () => api.replyDraft(tid))} /></div>
      </div>
    );
  }
  const edit = (body: { text?: string; instruction?: string; tone?: Tone; target_language?: LangCode }) => run("reply-edit", () => api.replyEdit(tid, d.id, body));
  const toggleEdit = async () => {
    if (editing && text.trim() && text !== d.text) await edit({ text: text.trim() });
    setEditing((e) => !e);
  };
  const applyInstruction = async () => {
    if (!instruction.trim()) return;
    const r = await edit({ instruction: instruction.trim() });
    if (r) setInstruction("");
  };
  const dictate = () => {
    if (rec.listening) { rec.stop(); return; }
    rec.start((t) => setInstruction((x) => (x ? `${x} ${t}` : t)));
  };
  const send = async () => {
    if (editing && text.trim() !== d.text) {
      const r = await edit({ text: text.trim() });
      if (!r) return;
    }
    setEditing(false);
    await run("reply-send", () => api.replySend(tid, d.id));
  };
  const note = noteFor(session.assistant);
  return (
    <div className="relative flex h-full flex-col">
      <SheetHeader title="Reply to Message" sub={`To ${d.recipient}`} onBack={onBack} onClose={onClose} />
      <div className="no-scrollbar flex-1 space-y-4 overflow-y-auto px-5 pb-4">
        {session.message && (
          <div className="rounded-[22px] bg-[#ECE8F5] p-4" data-testid="text-reply-original">
            <div className="mb-1 text-[11.5px] font-bold uppercase tracking-wide text-[#5d5a6e]">Original message</div>
            <p className="break-words text-[14.5px] leading-relaxed">"{session.message.content}"</p>
          </div>
        )}
        <div className="no-scrollbar -mx-5 flex gap-2 overflow-x-auto px-5" role="radiogroup" aria-label="Reply tone">
          {TONES.map((t) => (
            <button key={t} role="radio" aria-checked={d.tone === t} data-testid={`tone-${t}`} disabled={!!busy} onClick={() => void edit({ tone: t })}
              className={`h-9 shrink-0 rounded-full px-3.5 text-[13px] font-semibold capitalize disabled:opacity-60 ${d.tone === t ? "ss-grad text-white" : "bg-[#EFEBF8] text-[#4B3A86]"}`}>{t}</button>
          ))}
        </div>
        {error && <ErrorBanner message={error} onDismiss={() => setError(null)} testId="error-reply" />}
        <div className={`rounded-[26px] border-2 bg-white p-4 transition ${editing ? "border-[#6750A4]" : "border-transparent shadow-[0_14px_34px_-18px_rgba(103,80,164,.6)]"}`}>
          <div className="mb-2 flex items-center justify-between">
            <span className="flex items-center gap-1.5 text-[12px] font-bold uppercase tracking-wide text-[#6750A4]"><Sparkles className="h-3.5 w-3.5" />AI-generated reply · v{d.version}</span>
            <span className="text-[11px] text-[#77748a]">{d.mock ? "mock AI (rule-based)" : d.provider}</span>
          </div>
          <textarea data-testid="input-reply" value={text} readOnly={!editing} maxLength={2000} onChange={(e) => setText(e.target.value)} rows={4} aria-label="Reply text"
            className={`w-full resize-none bg-transparent text-[17px] leading-relaxed outline-none ${editing ? "" : "cursor-default"}`} style={{ fontSize: 17 * prefs.textScale }} />
          <div className="mt-2 flex flex-wrap gap-2">
            <button type="button" data-testid="button-reply-message-voice" onClick={voiceMessage} disabled={!rec.supported || !!busy}
              className="flex h-10 items-center gap-2 rounded-full bg-[#E9E2FF] px-4 text-[13px] font-semibold text-[#6750A4] disabled:opacity-50">
              <Mic className="h-4 w-4" />{rec.listening ? "Listening…" : "Speak message"}
            </button>
            <button type="button" data-testid="button-replay-message" disabled={!text.trim() || !!busy || !speechSynthesisSupported()}
              onClick={() => speak(text, localeFor(langs, prefs.lang), prefs.rate, prefs.voice)}
              className="flex h-10 items-center gap-2 rounded-full border border-[#CFC6EC] px-4 text-[13px] font-semibold text-[#4B3A86] disabled:opacity-50">
              <Volume2 className="h-4 w-4" />Replay Message to Send
            </button>
          </div>
          {!speechSynthesisSupported() && <div className="mt-1 text-[11.5px] text-[#77748a]">Voice playback isn't supported in this browser.</div>}
          {rec.error && <div className="mt-1 text-[11.5px] text-[#7A4B00]" role="alert">{rec.error}</div>}
          {busy === "reply-edit" && <div className="text-[12.5px] font-semibold text-[#6750A4]">Updating reply...</div>}
          {d.edit_explanation && <div className="mt-1 text-[12px] text-[#5d5a6e]" data-testid="text-reply-edit-explanation">{d.edit_explanation}</div>}
          {session.lastWorkflow === "reply_edit" && session.assistant?.text && session.assistant.text !== d.text && (
            <div className="mt-1 text-[12px] text-[#7A4B00]" data-testid="text-reply-assistant">{session.assistant.text}</div>
          )}
          {note && <div className="mt-1 text-[11.5px] text-[#7A4B00]">{note}</div>}
        </div>
        <div className="rounded-[22px] border border-[#E4DEF4] bg-white p-3">
          <div className="mb-2 flex items-center gap-1.5 text-[12px] font-bold uppercase tracking-wide text-[#6750A4]"><Wand2 className="h-3.5 w-3.5" />Ask Saathi to change it</div>
          <div className="flex gap-2">
            <input data-testid="input-reply-instruction" value={instruction} maxLength={500} onChange={(e) => setInstruction(e.target.value)} placeholder='e.g. "add that I will pay tomorrow"'
              onKeyDown={(e) => { if (e.key === "Enter") void applyInstruction(); }}
              className="h-11 min-w-0 flex-1 rounded-full border border-[#CFC6EC] bg-white px-4 text-[14px] outline-none focus:border-[#6750A4]" />
            <motion.button whileTap={{ scale: 0.9 }} data-testid="button-reply-voice" aria-label={rec.listening ? "Stop dictation" : "Dictate change"} onClick={dictate} disabled={!rec.supported}
              className={`relative grid h-11 w-11 place-items-center rounded-full disabled:opacity-40 ${rec.listening ? "ss-grad text-white" : "bg-[#E9E2FF] text-[#6750A4]"}`}>
              {rec.listening && <span className="ss-grad ss-ring absolute inset-0 rounded-full" />}
              {rec.listening ? <WaveGlyph bars={3} className="relative scale-75" /> : <Mic className="h-5 w-5" />}
            </motion.button>
            <button data-testid="button-apply-instruction" disabled={!instruction.trim() || !!busy} onClick={() => void applyInstruction()} className="h-11 rounded-full bg-[#6750A4] px-4 text-[13px] font-bold text-white disabled:opacity-50">Apply</button>
          </div>
          {!rec.supported && <div className="mt-1.5 text-[11.5px] text-[#77748a]" data-testid="text-dictation-unsupported">Voice dictation isn't supported in this browser — type the change instead.</div>}
          {rec.error && <div className="mt-1.5 text-[11.5px] text-[#7A4B00]">{rec.error}</div>}
          <label className="mt-3 flex items-center gap-2 text-[13px] text-[#5d5a6e]">
            Reply language
            <select data-testid="select-reply-language" value={d.language} disabled={!!busy} onChange={(e) => void edit({ target_language: e.target.value as LangCode })}
              className="h-9 rounded-full border border-[#CFC6EC] bg-white px-3 text-[13px] font-semibold text-[#4B3A86]">
              {langs.map((l) => <option key={l.code} value={l.code}>{l.native}</option>)}
            </select>
          </label>
        </div>
        <div className="rounded-2xl border border-dashed border-[#CFC6EC] p-3 text-[12px] leading-relaxed text-[#5d5a6e]">
          Simulated: sending is recorded by Sandesh Saathi only. No real SMS or WhatsApp message leaves this device.
        </div>
      </div>
      <div className="grid grid-cols-2 gap-2 px-5 pb-3 pt-2">
        <GhostBtn testId="button-edit-reply" disabled={!!busy} onClick={() => void toggleEdit()} className="text-[15px]">
          {editing ? <><Check className="h-5 w-5" />Done</> : <><Edit3 className="h-5 w-5" />Edit Reply</>}
        </GhostBtn>
        <PrimaryBtn testId="button-send-reply" busy={busy === "reply-send"} disabled={!text.trim() || !!busy} onClick={() => void send()} className="text-[15px]"><Send className="h-5 w-5" />Confirm & Send</PrimaryBtn>
      </div>
      <AnimatePresence>
        {session.approval && (
          <ApprovalDialog key={session.approval.id} approval={session.approval} title="Send this reply?" icon={<Send className="h-7 w-7 text-[#6750A4]" />}
            approveLabel="Send" rejectLabel="Edit Reply" busy={!!busy} error={error}
            testIds={{ dialog: "dialog-reply-confirm", approve: "button-reply-confirm", reject: "button-reply-cancel" }} onDecide={(x) => void decide(x)}>
            <div className="break-words text-[15px]" data-testid="text-reply-confirm">{String(session.approval.payload.text ?? d.text)}</div>
            <div className="mt-1 text-[12px] text-[#77748a]">To {String(session.approval.payload.recipient ?? d.recipient)}</div>
          </ApprovalDialog>
        )}
        {done && (
          <Done testId="status-reply-sent" title="Reply sent – simulated" doneTestId="button-reply-done" onDone={onDone}>
            <div className="mx-auto mt-3 max-w-[250px] break-words rounded-3xl rounded-br-md bg-[#5265D8] px-4 py-3 text-left text-[15px] text-white">{d.text}</div>
            <div className="mt-3 text-[12.5px] text-[#5d5a6e]" data-testid="text-reply-result">{done.summary}</div>
          </Done>
        )}
      </AnimatePresence>
    </div>
  );
}

export function ForwardScreen({ onBack, onClose, onDone }: { onBack: () => void; onClose: () => void; onDone: () => void }) {
  const { session, busy, error, setError, run, decide, contacts, caps } = useSaathi();
  const f = session.forwardDraft;
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState<string[]>([]);
  const [note, setNote] = useState("");
  const langs = orderLangs(caps?.languages);
  const rec = useRecognition(localeFor(langs, session.explanation?.language ?? "en"));
  const done = useCompletion("forwarding");
  const tid = session.threadId;
  if (!tid) return <Loading label="Choose a message first" />;
  if (!f) {
    if (busy) return <Loading label="Preparing to forward..." />;
    return (
      <div className="flex h-full flex-col">
        <SheetHeader title="Forward to family" onBack={onBack} onClose={onClose} />
        <div className="px-5"><ErrorBanner message={error ?? "No forward draft yet."} onRetry={() => void run("forward-draft", () => api.forwardDraft(tid))} /></div>
      </div>
    );
  }
  const people = f.available_contacts.length ? f.available_contacts : contacts;
  const selectedContacts = selected.flatMap((id) => {
    const contact = people.find((person) => person.id === id);
    return contact ? [contact] : [];
  });
  const normalizedQuery = query.trim().toLocaleLowerCase();
  const visiblePeople = people.filter((c) => contactMatches(c.name, normalizedQuery));
  const toggleContact = (id: string) => setSelected((current) => current.includes(id) ? current.filter((x) => x !== id) : [...current, id]);
  const finalMessage = note.trim() ? `${note.trim()}\n\n${f.preview_text}` : f.preview_text;
  const voiceSearch = () => {
    if (rec.listening) { rec.stop(); return; }
    rec.start((transcript) => setQuery(transcript.trim()));
  };
  return (
    <div className="relative flex h-full flex-col">
      <SheetHeader title="Forward to family" sub="Choose who should see this" onBack={onBack} onClose={onClose} />
      <div className="no-scrollbar flex-1 space-y-3 overflow-y-auto px-5 pb-4">
        <div className="break-words rounded-[22px] bg-[#ECE8F5] p-4 text-[14px] leading-relaxed whitespace-pre-wrap" data-testid="text-forward-preview">{finalMessage}</div>
        {error && <ErrorBanner message={error} onDismiss={() => setError(null)} testId="error-forward" />}
        <div className="flex gap-2">
          <label className="relative flex-1">
            <Search className="absolute left-3 top-3 h-4 w-4 text-[#77748a]" />
            <input data-testid="input-contact-search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search contacts" aria-label="Search contacts"
              className="h-10 w-full rounded-full border border-[#CFC6EC] bg-white pl-9 pr-3 text-[14px] outline-none focus:border-[#6750A4]" />
          </label>
          <button type="button" data-testid="button-contact-voice" aria-label={rec.listening ? "Stop contact voice search" : "Search contacts by voice"} onClick={voiceSearch} disabled={!rec.supported}
            className={`grid h-10 w-10 place-items-center rounded-full disabled:opacity-50 ${rec.listening ? "ss-grad text-white" : "bg-[#E9E2FF] text-[#6750A4]"}`}><Mic className="h-4 w-4" /></button>
        </div>
        {rec.error && <div className="text-[11.5px] text-[#7A4B00]" role="alert">{rec.error}</div>}
        {selectedContacts.length > 0 && <div className="rounded-2xl border border-[#CFC6EC] bg-white p-3" data-testid="selected-contacts">
          <div className="mb-2 text-[12px] font-bold uppercase tracking-wide text-[#6750A4]">Selected contacts</div>
          <div className="flex flex-wrap gap-2">{selectedContacts.map((c) => <button key={c.id} type="button" data-testid={`remove-contact-${c.id}`} onClick={() => toggleContact(c.id)}
            className="flex items-center gap-1 rounded-full bg-[#E9E2FF] px-3 py-1.5 text-[12px] font-semibold text-[#4B3A86]">{c.name}<X className="h-3.5 w-3.5" /></button>)}</div>
        </div>}
        <div role="group" aria-label="Recipients" className="space-y-3">
          {visiblePeople.map((c) => (
            <button key={c.id} type="button" aria-pressed={selected.includes(c.id)} data-testid={`contact-${c.id}`} onClick={() => toggleContact(c.id)}
              className={`flex w-full items-center gap-3 rounded-2xl border-2 bg-white p-3 text-left transition ${selected.includes(c.id) ? "border-[#6750A4]" : "border-[#E4DEF4]"}`}>
              <span className="ss-grad grid h-11 w-11 place-items-center rounded-full font-bold text-white">{c.initials}</span>
              <span className="flex-1 text-[16px] font-semibold">{c.name}</span>
              <span className={`grid h-6 w-6 place-items-center rounded-md border-2 ${selected.includes(c.id) ? "border-[#6750A4] bg-[#6750A4]" : "border-[#CFC6EC]"}`}>{selected.includes(c.id) && <Check className="h-4 w-4 text-white" />}</span>
            </button>
          ))}
          {!visiblePeople.length && <div className="rounded-2xl bg-white p-3 text-[13px] text-[#5d5a6e]">No matching contacts.</div>}
        </div>
        <label className="block">
          <span className="mb-1.5 block text-[13px] font-semibold text-[#5d5a6e]">Add a note (optional)</span>
          <input data-testid="input-forward-note" value={note} maxLength={300} onChange={(e) => setNote(e.target.value)} placeholder="Please check this for me"
            className="h-12 w-full rounded-2xl border border-[#CFC6EC] bg-white px-4 text-[15px] outline-none focus:border-[#6750A4]" />
        </label>
        <div className="rounded-2xl border border-dashed border-[#CFC6EC] p-3 text-[12px] leading-relaxed text-[#5d5a6e]">Simulated: nothing is actually sent to your contacts.</div>
      </div>
      <div className="px-5 pb-3 pt-2">
        <PrimaryBtn testId="button-forward" busy={busy === "forward"} disabled={!selected.length || !!busy} onClick={() => selected.length && void run("forward", () => api.forwardCreate(tid, selected, note.trim() || undefined))}>
          <Forward className="h-5 w-5" />Review forward to {selected.length} contact{selected.length === 1 ? "" : "s"}
        </PrimaryBtn>
      </div>
      <AnimatePresence>
        {session.approval && (
          <ApprovalDialog key={session.approval.id} approval={session.approval} title={`Forward to ${selectedContacts.map((c) => c.name).join(", ") || "these contacts"}?`} icon={<Forward className="h-7 w-7 text-[#6750A4]" />}
            approveLabel="Forward" rejectLabel="Change" busy={!!busy} error={error}
            testIds={{ dialog: "dialog-forward-confirm", approve: "button-forward-confirm", reject: "button-forward-cancel" }} onDecide={(x) => void decide(x)}>
            <div className="break-words whitespace-pre-wrap text-[14px]">{typeof session.approval.payload.note === "string" ? session.approval.payload.note : finalMessage}</div>
            <div className="mt-1 text-[13px] text-[#5d5a6e]">Recipients: {selectedContacts.map((c) => c.name).join(", ")}</div>
          </ApprovalDialog>
        )}
        {done && (
          <Done testId="status-forward-done" title="Forward simulated" doneTestId="button-forward-done" onDone={onDone}>
            <div className="mt-2 text-[14px] text-[#5d5a6e]" data-testid="text-forward-result">{done.summary}</div>
          </Done>
        )}
      </AnimatePresence>
    </div>
  );
}

export function LinkScreen({ onBack, onClose, onDone }: { onBack: () => void; onClose: () => void; onDone: () => void }) {
  const { session, busy, error, setError, run, decide } = useSaathi();
  const [pendingUrl, setPendingUrl] = useState<string | null>(null);
  const [opened, setOpened] = useState<string | null>(null);
  const tid = session.threadId;
  const m = session.message;
  const list = session.urlSafety;
  if (!tid || !m) return <Loading label="Choose a message first" />;
  if (!list.length) {
    if (busy) return <Loading label="Checking the link..." testId="status-url-checking" />;
    return (
      <div className="flex h-full flex-col">
        <SheetHeader title="Link safety" onBack={onBack} onClose={onClose} />
        <div className="px-5"><ErrorBanner message={error ?? "This link has not been checked yet."} onRetry={() => void run("url", () => api.checkUrl(m.id, tid))} /></div>
      </div>
    );
  }
  const onDecide = async (d: "approve" | "reject") => {
    const url = session.approval?.payload.url;
    const r = await decide(d);
    if (d === "approve" && r?.status === "COMPLETED" && typeof url === "string") {
      setOpened(url);
      window.open(url, "_blank", "noopener,noreferrer");
    }
  };
  return (
    <div className="relative flex h-full flex-col">
      <SheetHeader title="Link safety" sub={m.sender} onBack={onBack} onClose={onClose} />
      <div className="no-scrollbar flex-1 space-y-3 overflow-y-auto px-5 pb-4">
        {error && <ErrorBanner message={error} onDismiss={() => setError(null)} testId="error-link" />}
        {list.map((a) => (
          <div key={a.id} className="space-y-2">
            <UrlSafetyCard a={a} />
            <GhostBtn testId={`button-open-link-${a.id}`} disabled={!!busy} onClick={() => { setPendingUrl(a.url); void run("link-open", () => api.openLink(tid, a.id)); }} className="h-11 w-full text-[14px]">
              <ExternalLink className="h-4 w-4" />Open link (asks first)
            </GhostBtn>
          </div>
        ))}
        <InfoNote>Saathi never opens links automatically. Banks never ask for your OTP, PIN or password by message.</InfoNote>
      </div>
      <div className="px-5 pb-3 pt-2"><PrimaryBtn testId="button-link-done" onClick={onDone}><ShieldCheck className="h-5 w-5" />Back</PrimaryBtn></div>
      <AnimatePresence>
        {session.approval && (
          <ApprovalDialog key={session.approval.id} approval={session.approval} title="Open this link?" icon={<Link2 className="h-7 w-7 text-[#6750A4]" />}
            approveLabel="Open link" rejectLabel="Don't open" busy={!!busy} error={error}
            testIds={{ dialog: "dialog-link-confirm", approve: "button-link-confirm", reject: "button-link-cancel" }} onDecide={(d) => void onDecide(d)}>
            <div className="break-all font-mono text-[13px]">{String(session.approval.payload.url ?? pendingUrl ?? "")}</div>
          </ApprovalDialog>
        )}
        {opened && (
          <Done testId="status-link-opened" title="Link opened in a new tab" doneTestId="button-link-opened-done" doneLabel="OK" onDone={() => setOpened(null)}>
            <div className="mt-2 break-all font-mono text-[13px] text-[#5d5a6e]">{opened}</div>
          </Done>
        )}
      </AnimatePresence>
    </div>
  );
}
