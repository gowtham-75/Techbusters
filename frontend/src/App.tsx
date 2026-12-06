import { useEffect, useRef, useState, type ReactNode, type RefObject } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { BatteryFull, Check, ChevronRight, RotateCcw, Signal, Wifi } from "lucide-react";
import type { ActionType, LangCode, Message, WorkflowResponse } from "@/api/types";
import { api } from "@/api/client";
import { usePrefs } from "@/hooks/prefs";
import { AgentLog } from "@/components/AgentLog";
import { Loading, WaveGlyph } from "@/components/primitives";
import { SaathiProvider, useSaathi } from "@/state/session";
import { InboxScreen, MessagesApp, ThreadView } from "@/screens/Inbox";
import { ActionsScreen, DetailsScreen, UnderstandScreen } from "@/screens/Understand";
import { ForwardScreen, LinkScreen, ReminderScreen, ReplyScreen } from "@/screens/Tasks";
import { VoiceScreen } from "@/screens/Voice";
import { PrefsScreen } from "@/screens/Prefs";
import { TAGLINE, orderLangs, screenFor, type Screen } from "@/screens/shared";

const STEPS: { id: Screen; n: number; title: string; hint: string }[] = [
  { id: "messages", n: 1, title: "Messaging app", hint: "Floating Saathi button" },
  { id: "inbox", n: 2, title: "Saathi inbox", hint: "Pick a message" },
  { id: "understand", n: 3, title: "Understand", hint: "Simple explanation + voice" },
  { id: "actions", n: 4, title: "Choose an action", hint: "Numbered, voice friendly" },
  { id: "reminder", n: 5, title: "Set reminder", hint: "Confirm before saving" },
  { id: "reply", n: 6, title: "Reply", hint: "Edit, then approve" },
  { id: "voice", n: 7, title: "Talk to Saathi", hint: "Ask follow-up questions" },
  { id: "prefs", n: 8, title: "Preferences", hint: "Language, voice, privacy" },
];

function StatusBar() {
  const now = new Date();
  return (
    <div className="relative z-40 flex h-8 items-center justify-between px-6 text-[13px] font-semibold text-[#20202A]">
      <span>{`${now.getHours()}:${String(now.getMinutes()).padStart(2, "0")}`}</span>
      <div className="absolute left-1/2 top-2 h-[18px] w-[18px] -translate-x-1/2 rounded-full bg-[#14131a]" />
      <div className="flex items-center gap-1.5"><Signal className="h-3.5 w-3.5" /><Wifi className="h-3.5 w-3.5" /><BatteryFull className="h-4 w-4" /></div>
    </div>
  );
}

function NavBar({ onHome }: { onHome: () => void }) {
  return (
    <div className="relative z-40 flex h-6 items-center justify-center">
      <button aria-label="Home" data-testid="button-nav-home" onClick={onHome} className="h-[5px] w-28 rounded-full bg-[#20202A]/70" />
    </div>
  );
}

function FloatingSaathi({ onTap, bounds, hidden, pulse, count }: { onTap: () => void; bounds: RefObject<HTMLDivElement | null>; hidden: boolean; pulse: boolean; count: number }) {
  const dragged = useRef(false);
  return (
    <motion.div
      drag dragConstraints={bounds} dragElastic={0.15} dragMomentum={false}
      onDragStart={() => { dragged.current = true; }}
      onDragEnd={() => { setTimeout(() => { dragged.current = false; }, 60); }}
      initial={{ scale: 0, opacity: 0 }}
      animate={{ scale: hidden ? 0 : 1, opacity: hidden ? 0 : 1 }}
      transition={{ type: "spring", stiffness: 380, damping: 22, delay: hidden ? 0 : 0.35 }}
      className="absolute right-3 top-[46%] z-30 cursor-grab active:cursor-grabbing"
      style={{ touchAction: "none", pointerEvents: hidden ? "none" : "auto" }}
    >
      {pulse && <><span className="ss-grad ss-ring absolute inset-0 rounded-full" /><span className="ss-grad ss-ring absolute inset-0 rounded-full" style={{ animationDelay: "1.2s" }} /></>}
      <motion.button
        whileTap={{ scale: 0.88 }} whileHover={{ scale: 1.05 }}
        aria-label="Open Sandesh Saathi" data-testid="button-floating-saathi"
        onClick={() => { if (!dragged.current) onTap(); }}
        className="ss-grad relative grid h-[64px] w-[64px] place-items-center rounded-full shadow-[0_14px_30px_-8px_rgba(82,101,216,.75),inset_0_1px_0_rgba(255,255,255,.35)]"
      >
        <WaveGlyph />
        {count > 0 && <span className="absolute -right-0.5 -top-0.5 grid h-6 w-6 place-items-center rounded-full border-2 border-[#F8F7FC] bg-[#E8475F] text-[11px] font-bold text-white" data-testid="badge-unread">{count}</span>}
      </motion.button>
    </motion.div>
  );
}

function Phone({ screen, go, thread, setThread, onFloat, children }: {
  screen: Screen; go: (s: Screen) => void; thread: Message | null; setThread: (m: Message | null) => void; onFloat: () => void; children: ReactNode;
}) {
  const { messages, booting, bootError, reload, session } = useSaathi();
  const bounds = useRef<HTMLDivElement>(null);
  const overlayOpen = screen !== "messages";
  const full = screen !== "inbox";
  const unread = messages.filter((m) => m.unread).length;
  return (
    <div ref={bounds} className="relative flex h-full w-full flex-col overflow-hidden bg-[#F8F7FC]">
      <StatusBar />
      <div className="relative flex-1 overflow-hidden">
        <AnimatePresence mode="wait">
          {thread ? (
            <motion.div key="thread" className="absolute inset-0" initial={{ x: 40, opacity: 0 }} animate={{ x: 0, opacity: 1 }} exit={{ x: 40, opacity: 0 }}>
              <ThreadView m={thread} onBack={() => setThread(null)} />
            </motion.div>
          ) : (
            <motion.div key="list" className="absolute inset-0" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
              {booting ? <Loading label="Loading messages..." testId="status-boot" /> : <MessagesApp messages={messages} onOpen={setThread} error={bootError} onRetry={reload} />}
            </motion.div>
          )}
        </AnimatePresence>
      </div>
      <FloatingSaathi bounds={bounds} hidden={overlayOpen} pulse={!overlayOpen} onTap={onFloat} count={unread} />
      {thread && !overlayOpen && (
        <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.5 }}
          className="pointer-events-none absolute right-[84px] top-[47%] z-20 rounded-2xl rounded-r-md bg-[#20202A] px-3 py-2 text-[12.5px] font-semibold text-white">
          Explain {thread.category === "BILL_DUE" ? "this bill" : "this"}?
        </motion.div>
      )}
      <AnimatePresence>
        {overlayOpen && (
          <motion.div key="scrim" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} onClick={() => go("messages")} className="absolute inset-0 z-40 bg-[#1b1830]/40 backdrop-blur-[2px]" data-testid="scrim" />
        )}
        {overlayOpen && (
          <motion.div key="sheet"
            initial={{ y: "100%" }} animate={{ y: 0, top: full ? 34 : "22%" }} exit={{ y: "100%" }}
            transition={{ type: "spring", stiffness: 300, damping: 34 }}
            drag="y" dragConstraints={{ top: 0, bottom: 0 }} dragElastic={{ top: 0, bottom: 0.4 }}
            onDragEnd={(_, info) => { if (info.offset.y > 140) go("messages"); }}
            className="absolute inset-x-0 bottom-0 z-50 flex flex-col rounded-t-[32px] bg-[#FBFAFF] shadow-[0_-20px_50px_-20px_rgba(40,20,90,.5)]"
            style={{ top: "22%" }} data-testid="sheet-saathi">
            <div className="flex justify-center pb-1 pt-2.5"><span className="h-1.5 w-10 rounded-full bg-[#CFC6EC]" /></div>
            <div className="relative min-h-0 flex-1">
              <AnimatePresence mode="wait">
                <motion.div key={screen + (session.message?.id ?? "")} className="absolute inset-0" initial={{ opacity: 0, x: 24 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -24 }} transition={{ duration: 0.22 }} onPointerDownCapture={(e) => e.stopPropagation()}>
                  {children}
                </motion.div>
              </AnimatePresence>
            </div>
            <NavBar onHome={() => go("messages")} />
          </motion.div>
        )}
      </AnimatePresence>
      {!overlayOpen && <div className="absolute inset-x-0 bottom-0 z-30"><NavBar onHome={() => setThread(null)} /></div>}
    </div>
  );
}

function useIsDesktop() {
  const q = "(min-width: 768px)";
  const [m, setM] = useState(() => typeof window !== "undefined" && !!window.matchMedia?.(q).matches);
  useEffect(() => {
    const mq = window.matchMedia?.(q);
    if (!mq) return;
    const on = () => setM(mq.matches);
    mq.addEventListener?.("change", on);
    return () => mq.removeEventListener?.("change", on);
  }, []);
  return m;
}

function Prototype() {
  const desktop = useIsDesktop();
  const sa = useSaathi();
  const { session, messages, caps, run, openMessage, changeLanguage, clearApproval, resetSession } = sa;
  const { prefs, update, reset: resetPrefs } = usePrefs();
  const [screen, setScreen] = useState<Screen>("messages");
  const [, setHistory] = useState<Screen[]>([]);
  const [thread, setThread] = useState<Message | null>(null);
  const langs = orderLangs(caps?.languages);

  const go = (s: Screen) => {
    if (s === "messages") {
      setHistory([]); setScreen("messages"); clearApproval();
      if (!prefs.keepHistory) resetSession();
      return;
    }
    setHistory((h) => [...h, screen]);
    setScreen(s);
  };
  const back = () => {
    clearApproval();
    setHistory((h) => {
      setScreen(h[h.length - 1] ?? "messages");
      return h.slice(0, -1);
    });
  };
  const routeAfter = (r: WorkflowResponse | null, fallback?: Screen) => {
    if (!r) return;
    const s = screenFor(r) ?? fallback;
    if (s && s !== screen) go(s);
  };

  const setLang = (l: LangCode) => {
    update("lang", l);
    if (session.threadId && session.explanation?.language !== l) void changeLanguage(l);
  };
  const pick = (m: Message) => { go("understand"); void openMessage(m, prefs.lang); };
  const onFloat = () => {
    if (thread) {
      go("understand");
      if (session.message?.id !== thread.id || !session.analysis) void openMessage(thread, prefs.lang);
    } else go("inbox");
  };
  const ensureThread = async (): Promise<string | null> => {
    if (session.threadId) return session.threadId;
    const m = messages[0];
    if (!m) return null;
    const r = await openMessage(m, prefs.lang);
    return r?.thread_id ?? null;
  };
  const draftAndGo = async (t: string, a: ActionType) => {
    switch (a) {
      case "MORE_DETAILS": go("details"); break;
      case "ASK": go("voice"); break;
      case "REPLY": routeAfter(await run("reply-draft", () => api.replyDraft(t)), "reply"); break;
      case "SET_REMINDER": routeAfter(await run("reminder-draft", () => api.reminderDraft(t)), "reminder"); break;
      case "FORWARD": routeAfter(await run("forward-draft", () => api.forwardDraft(t)), "forward"); break;
      case "CHECK_LINK_SAFETY": {
        const m = session.message;
        if (m) routeAfter(await run("url", () => api.checkUrl(m.id, t)), "link");
        break;
      }
    }
  };
  const selectAction = (a: ActionType) => { if (session.threadId) void draftAndGo(session.threadId, a); };
  const freeform = async (text: string) => {
    const t = session.threadId;
    if (!t) return;
    const r = await run("action", () => api.action(t, { text: text.trim() }));
    if (r?.selected_action === "ASK") { go("voice"); return; }
    if (r?.selected_action === "MORE_DETAILS") { go("details"); return; }
    routeAfter(r);
  };
  const checkLink = async () => {
    const t = session.threadId; const m = session.message;
    if (t && m) routeAfter(await run("url", () => api.checkUrl(m.id, t)), "link");
  };
  const jump = async (s: Screen) => {
    clearApproval();
    if (s === "messages") { setThread(null); setHistory([]); setScreen("messages"); return; }
    if (s === "inbox" || s === "prefs") { setHistory(s === "prefs" ? ["inbox"] : []); setScreen(s); return; }
    if (s === "voice" && !session.threadId) { setHistory(["inbox"]); setScreen("voice"); return; }
    const order: Screen[] = ["inbox", "understand", "actions"];
    setHistory(s === "voice" ? ["inbox"] : order.slice(0, Math.max(1, order.indexOf(s) === -1 ? 3 : order.indexOf(s))));
    setScreen(s);
    const t = await ensureThread();
    if (!t) return;
    if (s === "reminder" && !session.reminderDraft) await run("reminder-draft", () => api.reminderDraft(t));
    if (s === "reply" && !session.replyDraft) await run("reply-draft", () => api.replyDraft(t));
  };
  const done = () => { clearApproval(); go("messages"); };
  const close = () => go("messages");
  const stepIdx = STEPS.findIndex((x) => x.id === screen);

  let content: ReactNode = null;
  switch (screen) {
    case "inbox": content = <InboxScreen messages={messages} onPick={pick} onClose={close} onPrefs={() => go("prefs")} onVoice={() => go("voice")} />; break;
    case "understand": content = <UnderstandScreen prefs={prefs} setLang={setLang} onBack={back} onClose={close} onAct={() => go("actions")} onCheckLink={() => void checkLink()} />; break;
    case "actions": content = <ActionsScreen prefs={prefs} onBack={back} onClose={close} onSelect={selectAction} onFreeform={(t) => void freeform(t)} />; break;
    case "details": content = <DetailsScreen onBack={back} onClose={close} onActions={back} />; break;
    case "forward": content = <ForwardScreen onBack={back} onClose={close} onDone={done} />; break;
    case "reminder": content = <ReminderScreen prefs={prefs} onBack={back} onClose={close} onDone={done} />; break;
    case "reply": content = <ReplyScreen prefs={prefs} onBack={back} onClose={close} onDone={done} />; break;
    case "link": content = <LinkScreen onBack={back} onClose={close} onDone={back} />; break;
    case "voice": content = <VoiceScreen prefs={prefs} onBack={back} onClose={close} onOpen={(s) => go(s)} onPick={(m) => void openMessage(m, prefs.lang)} />; break;
    case "prefs": content = <PrefsScreen prefs={prefs} update={update} resetPrefs={resetPrefs} setLang={setLang} onBack={back} onClose={close} />; break;
  }

  const phone = <Phone screen={screen} go={go} thread={thread} setThread={setThread} onFloat={onFloat}>{content}</Phone>;
  const curLang = langs.find((l) => l.code === prefs.lang);
  const llm = caps?.providers.llm;

  if (!desktop) {
    return <div className="ss-noise relative h-[100dvh] w-full overflow-hidden bg-[#F8F7FC]">{phone}</div>;
  }

  return (
    <div className="ss-noise relative min-h-[100dvh] w-full overflow-hidden bg-[#F8F7FC]">
      <div className="relative min-h-[100dvh]">
        <div className="pointer-events-none absolute -left-40 -top-40 h-[520px] w-[520px] rounded-full bg-[#E9E2FF] opacity-80 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-52 right-[-120px] h-[560px] w-[560px] rounded-full bg-[#D7DDFF] opacity-70 blur-3xl" />
        <div className="relative mx-auto grid min-h-[100dvh] max-w-[1280px] grid-cols-[1fr_auto] items-center gap-10 px-8 py-8 lg:grid-cols-[1fr_auto_1fr]">
          <aside className="max-w-[400px] justify-self-end">
            <div className="mb-5 flex items-center gap-3">
              <div className="ss-grad grid h-12 w-12 place-items-center rounded-2xl shadow-lg"><WaveGlyph /></div>
              <div>
                <div className="text-[22px] font-extrabold tracking-tight text-[#20202A]">Sandesh Saathi</div>
                <div className="text-[12px] font-semibold uppercase tracking-[.18em] text-[#6750A4]">Agentic AI assistant</div>
              </div>
            </div>
            <h1 className="text-[30px] font-extrabold leading-[1.1] tracking-tight text-[#20202A]">
              Understand every message.<br /><span className="ss-grad-text">Take every action.</span><br />In your own language.
            </h1>
            <p className="mt-3 text-[14.5px] leading-relaxed text-[#5d5a6e]">A voice-first assistant backed by a multi-agent workflow. Message, understand, listen, decide, act — with your confirmation for every action.</p>
            <ol className="mt-6 space-y-1">
              {STEPS.map((s, i) => {
                const active = s.id === screen;
                const isDone = i < stepIdx;
                return (
                  <li key={s.id}>
                    <button data-testid={`step-${s.id}`} onClick={() => void jump(s.id)}
                      className={`group flex w-full items-center gap-3 rounded-2xl px-3 py-2.5 text-left transition ${active ? "bg-white shadow-[0_10px_30px_-16px_rgba(103,80,164,.7)]" : "hover:bg-white/60"}`}>
                      <span className={`grid h-8 w-8 shrink-0 place-items-center rounded-full font-mono text-[12px] font-bold ${active ? "ss-grad text-white" : isDone ? "bg-[#E9E2FF] text-[#6750A4]" : "bg-[#EFEBF8] text-[#77748a]"}`}>{isDone ? <Check className="h-4 w-4" /> : s.n}</span>
                      <span className="flex-1"><span className={`block text-[14.5px] font-bold ${active ? "text-[#20202A]" : "text-[#3c3a4a]"}`}>{s.title}</span><span className="block text-[12.5px] text-[#77748a]">{s.hint}</span></span>
                      <ChevronRight className={`h-4 w-4 text-[#a39dbb] transition ${active ? "translate-x-0.5 text-[#6750A4]" : "opacity-0 group-hover:opacity-100"}`} />
                    </button>
                  </li>
                );
              })}
            </ol>
          </aside>

          <div className="relative">
            <div className="relative aspect-[9/19.5] h-[min(860px,calc(100dvh-48px))] rounded-[54px] bg-[#1d1b26] p-[11px] shadow-[0_60px_120px_-40px_rgba(50,30,110,.55),0_0_0_2px_#2e2b3b_inset]">
              <div className="absolute -right-[3px] top-[22%] h-16 w-[4px] rounded-r bg-[#2e2b3b]" />
              <div className="absolute -right-[3px] top-[34%] h-24 w-[4px] rounded-r bg-[#2e2b3b]" />
              <div className="h-full w-full overflow-hidden rounded-[44px]">{phone}</div>
            </div>
          </div>

          <aside className="hidden max-w-[320px] space-y-4 lg:block">
            <div className="rounded-3xl border border-[#E4DEF4] bg-white/70 p-5 backdrop-blur">
              <AgentLog events={session.events} />
            </div>
            <div className="rounded-3xl border border-[#E4DEF4] bg-white/70 p-5 backdrop-blur">
              <div className="text-[12px] font-bold uppercase tracking-[.16em] text-[#6750A4]">Current language</div>
              <div className="mt-1 text-[24px] font-extrabold" data-testid="text-current-lang">{curLang?.native ?? prefs.lang}</div>
              <div className="text-[12.5px] text-[#77748a]">{langs.map((l) => l.name).join(" · ")}</div>
              {llm && <div className="mt-2 text-[12px] text-[#5d5a6e]" data-testid="text-provider-badge">AI: {llm.name}{llm.model ? ` (${llm.model})` : ""}{llm.mock ? " · mock mode" : ""}</div>}
            </div>
            <div className="rounded-3xl border border-dashed border-[#CFC6EC] p-5 text-[12.5px] leading-relaxed text-[#5d5a6e]">
              <div className="mb-3 text-[13.5px] font-bold leading-snug text-[#4B3A86]" data-testid="text-tagline">"{TAGLINE}"</div>
              <div className="mb-1 font-bold text-[#20202A]">Simulated side effects</div>
              Messages are demo data stored by the server. Replies, forwards and reminders are recorded by Sandesh Saathi only — nothing is sent through WhatsApp or SMS, and no Android reminder or system overlay is created.
            </div>
            <button data-testid="button-restart" onClick={() => { resetSession(); void jump("messages"); }} className="flex h-11 items-center gap-2 rounded-full px-4 text-[13.5px] font-bold text-[#6750A4] hover:bg-white/70"><RotateCcw className="h-4 w-4" />Restart demo</button>
          </aside>
        </div>
      </div>
    </div>
  );
}

export default function App() {
  return (
    <SaathiProvider>
      <Prototype />
    </SaathiProvider>
  );
}
