import type {
  Capabilities, Contact, ConversationTurn, ExecutionEvent, LangCode, Message, Tone, WorkflowResponse,
} from "./types";

const BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, "") ?? "";
const PREFIX = `${BASE}/api/v1`;

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
    public requestId: string | null = null,
    public details: unknown = null,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

function requestId() {
  const c = globalThis.crypto;
  if (c && "randomUUID" in c) return `ui-${c.randomUUID().replace(/-/g, "").slice(0, 16)}`;
  return `ui-${Math.random().toString(16).slice(2, 18)}`;
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${PREFIX}${path}`, {
      method,
      headers: { Accept: "application/json", "X-Request-ID": requestId(), ...(body !== undefined ? { "Content-Type": "application/json" } : {}) },
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new ApiError(0, "NETWORK_ERROR", "Cannot reach the Sandesh Saathi server. Check that the backend is running.");
  }
  const text = await res.text();
  let data: unknown = null;
  if (text) {
    try { data = JSON.parse(text); } catch { data = null; }
  }
  if (!res.ok) {
    const env = data as { error?: { code?: string; message?: string; details?: unknown }; request_id?: string } | null;
    throw new ApiError(
      res.status,
      env?.error?.code ?? `HTTP_${res.status}`,
      env?.error?.message ?? `Request failed (${res.status})`,
      env?.request_id ?? res.headers.get("X-Request-ID"),
      env?.error?.details ?? null,
    );
  }
  return data as T;
}

const tid = (t: string) => `/conversations/${encodeURIComponent(t)}`;

export const api = {
  capabilities: () => request<Capabilities>("GET", "/config/capabilities"),
  messages: () => request<Message[]>("GET", "/messages"),
  contacts: () => request<Contact[]>("GET", "/contacts"),
  analyze: (messageId: string, language: LangCode, threadId?: string) =>
    request<WorkflowResponse>("POST", `/messages/${encodeURIComponent(messageId)}/analyze`, { language, ...(threadId ? { thread_id: threadId } : {}) }),
  checkUrl: (messageId: string, threadId: string) =>
    request<WorkflowResponse>("POST", `/messages/${encodeURIComponent(messageId)}/url-safety-check`, { thread_id: threadId }),
  setLanguage: (threadId: string, language: LangCode) => request<WorkflowResponse>("POST", `${tid(threadId)}/language`, { language }),
  turn: (threadId: string, text: string, inputChannel: "text" | "voice_transcript" = "text", focus?: "reply" | "reminder" | "forward" | "link" | "understand") =>
    request<WorkflowResponse>("POST", `${tid(threadId)}/turns`, { text, input_channel: inputChannel, ...(focus ? { focus } : {}) }),
  turns: (threadId: string) => request<ConversationTurn[]>("GET", `${tid(threadId)}/turns`),
  events: (threadId: string) => request<ExecutionEvent[]>("GET", `${tid(threadId)}/events`),
  action: (threadId: string, body: { action_type?: string; text?: string }) => request<WorkflowResponse>("POST", `${tid(threadId)}/actions`, body),
  replyDraft: (threadId: string, tone: Tone = "polite") => request<WorkflowResponse>("POST", `${tid(threadId)}/replies/draft`, { tone }),
  replyEdit: (threadId: string, draftId: string, body: { text?: string; instruction?: string; tone?: Tone; target_language?: LangCode }) =>
    request<WorkflowResponse>("PATCH", `${tid(threadId)}/replies/${encodeURIComponent(draftId)}`, body),
  replySend: (threadId: string, draftId: string) => request<WorkflowResponse>("POST", `${tid(threadId)}/replies/${encodeURIComponent(draftId)}/send`, {}),
  reminderDraft: (threadId: string) => request<WorkflowResponse>("POST", `${tid(threadId)}/reminders/draft`, {}),
  reminderCreate: (threadId: string, body: { title: string; date: string; time: string; speak_aloud: boolean }) =>
    request<WorkflowResponse>("POST", `${tid(threadId)}/reminders`, body),
  forwardDraft: (threadId: string) => request<WorkflowResponse>("POST", `${tid(threadId)}/forwards/draft`, {}),
  forwardCreate: (threadId: string, recipientIds: string[], note?: string) =>
    request<WorkflowResponse>("POST", `${tid(threadId)}/forwards`, { recipient_ids: recipientIds, ...(note ? { note } : {}) }),
  openLink: (threadId: string, assessmentId: string) => request<WorkflowResponse>("POST", `${tid(threadId)}/links/open`, { assessment_id: assessmentId }),
  decide: (approvalId: string, threadId: string, payloadHash: string, decision: "approve" | "reject", reason?: string) =>
    request<WorkflowResponse>("POST", `/approvals/${encodeURIComponent(approvalId)}/decision`, {
      decision, thread_id: threadId, payload_hash: payloadHash, ...(reason ? { reason } : {}),
    }),
  clearPrivacy: () => request<Record<string, unknown>>("POST", "/privacy/clear", {}),
};

export function errorText(e: unknown): string {
  if (e instanceof ApiError) {
    if (e.status === 409) return `${e.message} This approval was already used or the details changed. Please review again.`;
    if (e.status === 410) return `${e.message} The approval expired. Please start the action again.`;
    if (e.status === 429) return "Too many requests. Please wait a moment and try again.";
    return e.message;
  }
  return e instanceof Error ? e.message : "Something went wrong.";
}
