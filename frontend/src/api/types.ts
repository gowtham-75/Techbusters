export type LangCode = "en" | "ta" | "hi" | "te" | "kn" | "ml" | "hinglish" | "tanglish";
export type Priority = "high" | "medium" | "low";
export type Category = "BILL_DUE" | "DEADLINE" | "BANK_NOTIFICATION" | "DELIVERY" | "PERSONAL" | "GENERAL";
export type ActionType = "MORE_DETAILS" | "REPLY" | "SET_REMINDER" | "FORWARD" | "ASK" | "CHECK_LINK_SAFETY";
export type Tone = "polite" | "professional" | "friendly" | "casual" | "short";
export type WorkflowStatus = "COMPLETED" | "AWAITING_APPROVAL" | "CANCELLED" | "FAILED" | string;
export type NextScreen = "understand" | "voice" | "reminder" | "reply" | "forward" | "link" | "details" | null;

export interface Language {
  code: LangCode;
  name: string;
  native: string;
  speech_locale: string;
}

export interface Capabilities {
  app: { name: string; version: string };
  languages: Language[];
  providers: {
    llm: { name: string; mock: boolean; model: string | null };
    url_reputation: { name: string; mock: boolean };
    checkpointer: string;
    delivery: { name: string; mock: boolean };
  };
  demo_now: string;
  approval_ttl_seconds: number;
  simulated_side_effects: Record<string, string>;
  tools: { name: string; description: string; permission: string; requires_approval: boolean; mock: boolean }[];
}

export interface Message {
  id: string;
  sender: string;
  initials: string;
  content: string;
  timestamp_label: string;
  source: string;
  category: Category;
  priority: Priority;
  unread: boolean;
  avatar_color: string;
}

export interface Contact {
  id: string;
  name: string;
  initials: string;
}

export interface Entity {
  type: string;
  value: string;
  evidence: string;
  normalized: string | null;
  certainty: string;
  note: string | null;
}

export interface Analysis {
  message_id: string;
  category: Category;
  intent: string;
  priority: Priority;
  needs_action: boolean;
  needs_action_reason: string;
  summary: string;
  entities: Entity[];
  urls: string[];
  unknowns: string[];
  understanding: { label: string; value: string }[];
  details: string[];
  caution: string | null;
  analyzed_by: string;
  security?: MessageSecurityAssessment | null;
}

export interface MessageSecurityAssessment {
  category: "NO_OBVIOUS_THREAT" | "SUSPICIOUS" | "POTENTIAL_SCAM" | "MALICIOUS_LINK" | "UNABLE_TO_VERIFY";
  title: string;
  reasons: string[];
  precautions: string[];
  limitations: string[];
  links: UrlAssessment[];
  contextual_status: string;
}

export interface LocalizedText {
  text: string;
  language: string;
  requested_language: string;
  translation_status: string;
  provider: string;
  model: string | null;
  mock: boolean;
  notes: string[];
  intent?: string;
}

export interface ActionOption {
  action_type: ActionType;
  number: number;
  label: string;
  description: string;
  enabled: boolean;
  disabled_reason: string | null;
  primary: boolean;
  requires_approval: boolean;
}

export interface UrlIndicator {
  code: string;
  severity: string;
  description: string;
}

export interface UrlAssessment {
  id: string;
  message_id: string | null;
  url: string;
  normalized_url: string | null;
  hostname: string | null;
  status: "SAFE_VERIFIED" | "POTENTIALLY_UNSAFE" | "UNVERIFIED" | "CHECK_FAILED";
  provider: string;
  provider_mock: boolean;
  provider_verdict: string | null;
  checked_at: string;
  indicators: UrlIndicator[];
  evidence: string[];
  limitations: string[];
  recommendation: string;
}

export interface ReplyDraft {
  id: string;
  thread_id: string;
  message_id: string;
  recipient: string;
  language: string;
  tone: Tone;
  text: string;
  version: number;
  status: string;
  edit_explanation: string | null;
  provider: string;
  mock: boolean;
  translation_status: string;
}

export interface ReminderDraft {
  message_id: string;
  title: string;
  date: string | null;
  time: string | null;
  due_phrase: string | null;
  due_date: string | null;
  suggested_label: string | null;
  speak_aloud: boolean;
  evidence: string[];
  assumptions: string[];
  ambiguities: string[];
  needs_clarification: boolean;
  clarification_question: string | null;
  validation_errors: string[];
  revision_note: string | null;
}

export interface ForwardDraft {
  message_id: string;
  recipient_id: string | null;
  recipient_name: string | null;
  preview_text: string;
  note: string | null;
  simulated: boolean;
  available_contacts: Contact[];
}

export interface Approval {
  id: string;
  thread_id: string;
  execution_id: string;
  action_type: string;
  tool_name: string;
  payload: Record<string, unknown>;
  payload_hash: string;
  status: "PENDING" | "APPROVED" | "REJECTED" | "EXPIRED" | "CONSUMED" | "SUPERSEDED";
  summary: string;
  simulated: boolean;
  created_at: string;
  expires_at: string;
}

export interface ToolResult {
  tool_name: string;
  status: string;
  simulated: boolean;
  summary: string;
  data: Record<string, unknown> | null;
}

export interface ExecutionEvent {
  execution_id: string;
  thread_id: string;
  sequence: number;
  event_type: string;
  agent: string | null;
  node: string | null;
  workflow: string;
  status: string;
  summary: string;
  timestamp: string;
  data: Record<string, unknown> | null;
}

export interface GuardrailFinding {
  code?: string;
  severity?: string;
  message?: string;
  [k: string]: unknown;
}

export interface WorkflowResponse {
  thread_id: string;
  execution_id: string;
  workflow: string;
  status: WorkflowStatus;
  language: LangCode;
  next_screen?: NextScreen;
  assistant?: LocalizedText | null;
  approval?: Approval | null;
  result?: ToolResult | null;
  events?: ExecutionEvent[];
  message?: Message;
  analysis?: Analysis;
  explanation?: LocalizedText;
  actions?: ActionOption[];
  url_safety?: UrlAssessment[];
  guardrail_findings?: GuardrailFinding[];
  reply_draft?: ReplyDraft | null;
  reminder_draft?: ReminderDraft | null;
  forward_draft?: ForwardDraft | null;
  selected_action?: ActionType | null;
  clarification?: string | null;
  edit_understood?: boolean;
  user_warning?: string | null;
}

export interface ConversationTurn {
  id: string;
  thread_id: string;
  role: "user" | "assistant";
  content: string;
  language: string;
  input_channel: string | null;
  intent: string | null;
  execution_id: string | null;
  created_at: string;
}
