import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { api, errorText } from "@/api/client";
import type {
  ActionOption, Analysis, Approval, Capabilities, Contact, ExecutionEvent, ForwardDraft, GuardrailFinding, LangCode,
  LocalizedText, Message, ReminderDraft, ReplyDraft, ToolResult, UrlAssessment, WorkflowResponse,
} from "@/api/types";

export interface Bubble {
  id: string;
  from: "user" | "saathi";
  text: string;
  note?: string;
  channel?: "text" | "voice_transcript";
}

export interface Session {
  threadId: string | null;
  message: Message | null;
  analysis: Analysis | null;
  explanation: LocalizedText | null;
  actions: ActionOption[];
  urlSafety: UrlAssessment[];
  replyDraft: ReplyDraft | null;
  reminderDraft: ReminderDraft | null;
  forwardDraft: ForwardDraft | null;
  assistant: LocalizedText | null;
  approval: Approval | null;
  result: ToolResult | null;
  lastWorkflow: string | null;
  lastStatus: string | null;
  clarification: string | null;
  userWarning: string | null;
  guardrails: GuardrailFinding[];
  events: ExecutionEvent[];
  bubbles: Bubble[];
}

export const EMPTY_SESSION: Session = {
  threadId: null, message: null, analysis: null, explanation: null, actions: [], urlSafety: [], replyDraft: null,
  reminderDraft: null, forwardDraft: null, assistant: null, approval: null, result: null, lastWorkflow: null, lastStatus: null,
  clarification: null, userWarning: null, guardrails: [], events: [], bubbles: [],
};

let bubbleSeq = 0;
const bubbleId = () => `b${++bubbleSeq}`;

export function noteFor(t: LocalizedText | null | undefined) {
  if (!t) return undefined;
  if (t.notes?.length) return t.notes.join(" ");
  if (t.translation_status && t.translation_status !== "ok") return `Translation status: ${t.translation_status}`;
  return undefined;
}

export function applyResponse(s: Session, r: WorkflowResponse): Session {
  return {
    ...s,
    threadId: r.thread_id ?? s.threadId,
    message: r.message ?? s.message,
    analysis: r.analysis ?? s.analysis,
    explanation: r.explanation ?? s.explanation,
    actions: r.actions ?? s.actions,
    urlSafety: r.url_safety && r.url_safety.length ? r.url_safety : s.urlSafety,
    replyDraft: r.reply_draft ?? s.replyDraft,
    reminderDraft: r.reminder_draft ?? s.reminderDraft,
    forwardDraft: r.forward_draft ?? s.forwardDraft,
    assistant: r.assistant ?? s.assistant,
    approval: r.status === "AWAITING_APPROVAL" ? r.approval ?? null : null,
    result: r.result ?? null,
    lastWorkflow: r.workflow,
    lastStatus: r.status,
    clarification: r.clarification ?? null,
    userWarning: r.user_warning ?? null,
    guardrails: r.guardrail_findings ?? [],
    events: r.events?.length ? r.events : s.events,
  };
}

interface Ctx {
  caps: Capabilities | null;
  messages: Message[];
  contacts: Contact[];
  booting: boolean;
  bootError: string | null;
  reload: () => void;
  session: Session;
  busy: string | null;
  error: string | null;
  setError: (e: string | null) => void;
  /** Run an API workflow call, merge its result into the session and surface errors. */
  run: (label: string, fn: () => Promise<WorkflowResponse>) => Promise<WorkflowResponse | null>;
  openMessage: (m: Message, lang: LangCode) => Promise<WorkflowResponse | null>;
  changeLanguage: (lang: LangCode) => Promise<WorkflowResponse | null>;
  ask: (text: string, channel: "text" | "voice_transcript") => Promise<WorkflowResponse | null>;
  decide: (d: "approve" | "reject") => Promise<WorkflowResponse | null>;
  clearApproval: () => void;
  resetSession: () => void;
  seedBubble: (b: Omit<Bubble, "id">) => void;
}

const SaathiContext = createContext<Ctx | null>(null);

export function SaathiProvider({ children }: { children: ReactNode }) {
  const [caps, setCaps] = useState<Capabilities | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [contacts, setContacts] = useState<Contact[]>([]);
  const [booting, setBooting] = useState(true);
  const [bootError, setBootError] = useState<string | null>(null);
  const [session, setSession] = useState<Session>(EMPTY_SESSION);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const sessionRef = useRef(session);
  sessionRef.current = session;

  const load = useCallback(async () => {
    setBooting(true);
    setBootError(null);
    try {
      const [c, m, ct] = await Promise.all([api.capabilities(), api.messages(), api.contacts()]);
      setCaps(c); setMessages(m); setContacts(ct);
    } catch (e) {
      setBootError(errorText(e));
    } finally {
      setBooting(false);
    }
  }, []);
  useEffect(() => { void load(); }, [load]);

  const run = useCallback(async (label: string, fn: () => Promise<WorkflowResponse>) => {
    setBusy(label);
    setError(null);
    try {
      const r = await fn();
      setSession((s) => applyResponse(s, r));
      return r;
    } catch (e) {
      setError(errorText(e));
      return null;
    } finally {
      setBusy(null);
    }
  }, []);

  const openMessage = useCallback(async (m: Message, lang: LangCode) => {
    setSession({ ...EMPTY_SESSION, message: m });
    return run("analyze", () => api.analyze(m.id, lang));
  }, [run]);

  const changeLanguage = useCallback(async (lang: LangCode) => {
    const t = sessionRef.current.threadId;
    if (!t) return null;
    return run("language", () => api.setLanguage(t, lang));
  }, [run]);

  const ask = useCallback(async (text: string, channel: "text" | "voice_transcript") => {
    const t = sessionRef.current.threadId;
    if (!t) return null;
    setSession((s) => ({ ...s, bubbles: [...s.bubbles, { id: bubbleId(), from: "user", text, channel }] }));
    const r = await run("turn", () => api.turn(t, text, channel));
    if (r) {
      const reply = r.clarification ?? r.assistant?.text ?? r.result?.summary;
      if (reply) setSession((s) => ({ ...s, bubbles: [...s.bubbles, { id: bubbleId(), from: "saathi", text: reply, note: noteFor(r.assistant) }] }));
    }
    return r;
  }, [run]);

  const decide = useCallback(async (d: "approve" | "reject") => {
    const s = sessionRef.current;
    const a = s.approval;
    if (!a || !s.threadId) return null;
    const t = s.threadId;
    return run(`decide-${d}`, () => api.decide(a.id, t, a.payload_hash, d, d === "reject" ? "User chose to edit or cancel" : undefined));
  }, [run]);

  const clearApproval = useCallback(() => setSession((s) => ({ ...s, approval: null, result: null })), []);
  const resetSession = useCallback(() => { setSession(EMPTY_SESSION); setError(null); }, []);
  const seedBubble = useCallback((b: Omit<Bubble, "id">) => setSession((s) => ({ ...s, bubbles: [...s.bubbles, { ...b, id: bubbleId() }] })), []);

  const value = useMemo<Ctx>(() => ({
    caps, messages, contacts, booting, bootError, reload: () => void load(), session, busy, error, setError, run, openMessage,
    changeLanguage, ask, decide, clearApproval, resetSession, seedBubble,
  }), [caps, messages, contacts, booting, bootError, load, session, busy, error, run, openMessage, changeLanguage, ask, decide, clearApproval, resetSession, seedBubble]);

  return <SaathiContext.Provider value={value}>{children}</SaathiContext.Provider>;
}

export function useSaathi() {
  const c = useContext(SaathiContext);
  if (!c) throw new Error("useSaathi must be used inside SaathiProvider");
  return c;
}
