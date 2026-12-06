import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "./App";
import fx from "./test/fixtures.json";

type Call = { method: string; path: string; body: unknown };
type RecognitionEvent = { results: ArrayLike<ArrayLike<{ transcript: string }> & { isFinal?: boolean }> };

let calls: Call[] = [];
let failMessages = 0;
let analyzeResponse: unknown = fx.analyze;

function json(data: unknown, status = 200) {
  return new Response(JSON.stringify(data), { status, headers: { "Content-Type": "application/json" } });
}

function installSpeechMocks(transcript: string) {
  const spoken: string[] = [];
  const names = ["SpeechRecognition", "SpeechSynthesisUtterance", "speechSynthesis"];
  const previous = new Map(names.map((name) => [name, Object.getOwnPropertyDescriptor(window, name)]));
  class FakeRecognition {
    lang = "";
    interimResults = false;
    maxAlternatives = 1;
    continuous = false;
    onresult: ((event: RecognitionEvent) => void) | null = null;
    onerror: ((event: { error?: string }) => void) | null = null;
    onend: (() => void) | null = null;
    start() {
      const result = Object.assign([{ transcript }], { isFinal: true });
      this.onresult?.({ results: [result] });
      this.onend?.();
    }
    stop() { this.onend?.(); }
    abort() { this.onend?.(); }
  }
  class FakeUtterance {
    constructor(public text: string) {}
    lang = "";
    rate = 1;
    voice?: SpeechSynthesisVoice;
  }
  Object.defineProperty(window, "SpeechRecognition", { configurable: true, value: FakeRecognition });
  Object.defineProperty(window, "SpeechSynthesisUtterance", { configurable: true, value: FakeUtterance });
  Object.defineProperty(window, "speechSynthesis", {
    configurable: true,
    value: { getVoices: () => [], cancel: vi.fn(), speak: (utterance: FakeUtterance) => spoken.push(utterance.text) },
  });
  return {
    spoken,
    restore: () => names.forEach((name) => {
      const descriptor = previous.get(name);
      if (descriptor) Object.defineProperty(window, name, descriptor);
      else Reflect.deleteProperty(window, name);
    }),
  };
}

function route(method: string, path: string): Response {
  if (method === "GET" && path === "/config/capabilities") return json(fx.capabilities);
  if (method === "GET" && path === "/messages") {
    if (failMessages > 0) {
      failMessages -= 1;
      return json({ error: { code: "INTERNAL_ERROR", message: "Server unavailable" }, request_id: "r1" }, 500);
    }
    return json(fx.messages);
  }
  if (method === "GET" && path === "/contacts") return json(fx.contacts);
  if (method === "GET" && /\/events$/.test(path)) return json(fx.decision.events);
  if (method === "GET" && /\/turns$/.test(path)) return json([]);
  if (method === "POST" && /^\/messages\/[^/]+\/analyze$/.test(path)) return json(analyzeResponse);
  if (method === "POST" && /\/language$/.test(path)) return json(fx.language);
  if (method === "POST" && /\/replies\/draft$/.test(path)) return json(fx.replyDraft);
  if (method === "PATCH" && /\/replies\/[^/]+$/.test(path)) return json(fx.replyEdit);
  if (method === "POST" && /\/replies\/[^/]+\/send$/.test(path)) return json(fx.replySend);
  if (method === "POST" && /\/forwards\/draft$/.test(path)) return json({
    ...fx.analyze, workflow: "forward_draft", next_screen: "forward",
    forward_draft: {
      message_id: "MSG001", recipient_id: null, recipient_name: null, preview_text: "Original captured message",
      note: null, simulated: true, available_contacts: fx.contacts,
    },
  });
  if (method === "POST" && /\/forwards$/.test(path)) {
    const body = calls[calls.length - 1]?.body as { recipient_ids: string[]; note: string };
    return json({
      ...fx.replySend, workflow: "forward_create", next_screen: "forward",
      approval: {
        ...fx.replySend.approval, action_type: "FORWARD", tool_name: "forwarding",
        payload: { message_id: "MSG001", recipients: body.recipient_ids.map((recipient_id) => ({ recipient_id })), note: body.note },
      },
    });
  }
  if (method === "POST" && /^\/approvals\/[^/]+\/decision$/.test(path)) return json(fx.decision);
  return json({ error: { code: "NOT_FOUND", message: `Unmocked ${method} ${path}` } }, 404);
}

beforeEach(() => {
  calls = [];
  failMessages = 0;
  analyzeResponse = fx.analyze;
  vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
    const url = new URL(String(input), "http://localhost");
    const path = url.pathname.replace(/^\/api\/v1/, "");
    const method = (init?.method ?? "GET").toUpperCase();
    const body = init?.body ? JSON.parse(String(init.body)) : undefined;
    calls.push({ method, path, body });
    return route(method, path);
  });
});

const lastCall = (method: string, re: RegExp) => [...calls].reverse().find((c) => c.method === method && re.test(c.path));

async function openExplanation(user: ReturnType<typeof userEvent.setup>) {
  await user.click(await screen.findByTestId("row-conversation-MSG001"));
  await user.click(screen.getByTestId("button-floating-saathi"));
  return screen.findByTestId("text-explanation");
}

describe("Sandesh Saathi UI", () => {
  it("renders the inbox from the API", async () => {
    render(<App />);
    expect(await screen.findByTestId("row-conversation-MSG001")).toHaveTextContent("Electricity Board");
    expect(screen.getAllByTestId(/^row-conversation-/)).toHaveLength(fx.messages.length);
  });

  it("shows a boot error and recovers on retry", async () => {
    failMessages = 1;
    const user = userEvent.setup();
    render(<App />);
    expect(await screen.findByTestId("error-boot")).toHaveTextContent("Server unavailable");
    await user.click(screen.getByTestId("error-boot-retry"));
    expect(await screen.findByTestId("row-conversation-MSG001")).toBeInTheDocument();
  });

  it("explains a message and shows a notice when speech is unsupported", async () => {
    const user = userEvent.setup();
    render(<App />);
    const text = await openExplanation(user);
    expect(text).toHaveTextContent(fx.analyze.explanation.text);
    expect(lastCall("POST", /\/messages\/MSG001\/analyze$/)?.body).toMatchObject({ language: "ta" });
    expect(screen.getByTestId("text-voice-unsupported")).toBeInTheDocument();
  });

  it("switches the explanation language through the API", async () => {
    const user = userEvent.setup();
    render(<App />);
    await openExplanation(user);
    await user.click(screen.getByTestId("lang-hi"));
    await waitFor(() => expect(screen.getByTestId("text-explanation")).toHaveTextContent(fx.language.explanation.text));
    const call = lastCall("POST", /\/language$/);
    expect(call?.path).toBe(`/conversations/${fx.analyze.thread_id}/language`);
    expect(call?.body).toEqual({ language: "hi" });
  });

  it("shows and narrates the malicious-link warning without opening a link", async () => {
    const speech = installSpeechMocks("");
    const open = vi.spyOn(window, "open").mockImplementation(() => null);
    const warning = "Scam awareness alert: malicious link detected. Do not open the link or share your OTP.";
    analyzeResponse = {
      ...fx.analyze,
      analysis: {
        ...fx.analyze.analysis,
        security: {
          category: "MALICIOUS_LINK", title: "Malicious Link Detected",
          reasons: ["A known threat was identified."], precautions: ["Do not open the link."],
          limitations: ["This is not a guarantee of safety."], links: [], contextual_status: "unavailable",
        },
      },
      explanation: { ...fx.analyze.explanation, text: `${warning} The sender claims you won a prize.`, language: "en" },
    };
    try {
      const user = userEvent.setup();
      render(<App />);
      await openExplanation(user);
      expect(screen.getByTestId("card-scam-awareness")).toHaveAttribute("role", "alert");
      expect(screen.getByTestId("text-scam-category")).toHaveTextContent("Malicious Link Detected");
      await user.click(screen.getByTestId("button-play-pause"));
      await waitFor(() => expect(speech.spoken.some((text) => text.includes(warning))).toBe(true));
      expect(open).not.toHaveBeenCalled();
      expect(calls.some((call) => /\/links\/open$/.test(call.path))).toBe(false);
    } finally {
      speech.restore();
    }
  });

  it("edits a reply and sends it only after approval with the payload hash", async () => {
    const user = userEvent.setup();
    render(<App />);
    await openExplanation(user);
    await user.click(screen.getByTestId("button-what-next"));
    await user.click(await screen.findByTestId("action-reply"));
    await waitFor(() => expect(screen.getByTestId("input-reply")).toHaveValue(fx.replyDraft.reply_draft.text));

    await user.type(screen.getByTestId("input-reply-instruction"), "make it shorter");
    await user.click(screen.getByTestId("button-apply-instruction"));
    await waitFor(() => expect(screen.getByTestId("input-reply")).toHaveValue(fx.replyEdit.reply_draft.text));
    expect(lastCall("PATCH", /\/replies\//)?.body).toMatchObject({ instruction: "make it shorter" });

    await user.click(screen.getByTestId("button-send-reply"));
    const dialog = await screen.findByTestId("dialog-reply-confirm");
    expect(calls.some((c) => /\/approvals\//.test(c.path))).toBe(false);
    await user.click(within(dialog).getByTestId("button-reply-confirm"));

    expect(await screen.findByTestId("status-reply-sent")).toBeInTheDocument();
    const decision = lastCall("POST", /\/approvals\/[^/]+\/decision$/);
    expect(decision?.path).toBe(`/approvals/${fx.replySend.approval!.id}/decision`);
    expect(decision?.body).toMatchObject({ decision: "approve", payload_hash: fx.replySend.approval!.payload_hash });
  });

  it("captures and replays a spoken reply without sending it", async () => {
    const speech = installSpeechMocks("The updated meeting is at three.");
    try {
      const user = userEvent.setup();
      render(<App />);
      await openExplanation(user);
      await user.click(screen.getByTestId("button-what-next"));
      await user.click(await screen.findByTestId("action-reply"));
      await screen.findByTestId("input-reply");

      await user.click(screen.getByTestId("button-reply-message-voice"));
      await waitFor(() => expect(screen.getByTestId("input-reply")).toHaveValue("The updated meeting is at three."));
      await user.click(screen.getByTestId("button-replay-message"));

      expect(speech.spoken).toContain("The updated meeting is at three.");
      expect(calls.some((call) => /\/replies\/[^/]+\/send$/.test(call.path))).toBe(false);
    } finally {
      speech.restore();
    }
  });

  it("voice-searches contacts and forwards one combined message to multiple recipients", async () => {
    const speech = installSpeechMocks("Priya");
    try {
      const user = userEvent.setup();
      render(<App />);
      await openExplanation(user);
      await user.click(screen.getByTestId("button-what-next"));
      await user.click(await screen.findByTestId("action-forward"));
      await screen.findByTestId("input-contact-search");

      await user.click(screen.getByTestId("button-contact-voice"));
      await waitFor(() => expect(screen.getByTestId("input-contact-search")).toHaveValue("Priya"));
      expect(screen.getByTestId("contact-priya")).toHaveAttribute("aria-pressed", "false");
      await user.click(screen.getByTestId("contact-priya"));
      await user.clear(screen.getByTestId("input-contact-search"));
      await user.click(screen.getByTestId("contact-ravi"));
      await user.type(screen.getByTestId("input-forward-note"), "Please check this information.");
      expect(screen.getByTestId("text-forward-preview")).toHaveTextContent(
        /Please check this information\.\s+Original captured message/,
      );

      await user.click(screen.getByTestId("button-forward"));
      const request = lastCall("POST", /\/forwards$/);
      expect(request?.body).toEqual({
        recipient_ids: ["priya", "ravi"],
        note: "Please check this information.",
      });
      expect(await screen.findByTestId("dialog-forward-confirm")).toHaveTextContent("Recipients: Priya (Daughter), Ravi (Son)");
    } finally {
      speech.restore();
    }
  });
});
