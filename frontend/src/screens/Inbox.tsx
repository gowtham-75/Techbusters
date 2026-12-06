import { useState } from "react";
import { motion } from "framer-motion";
import { ArrowLeft, ChevronRight, Menu, MessageCircle, MessageSquareText, Mic, MoreVertical, Plus, Search, Settings2, ShieldCheck, X } from "lucide-react";
import type { Message } from "@/api/types";
import { CATEGORY_TAG, ErrorBanner, IconBtn, KindIcon, Pill, WaveGlyph, preview, priorityTone } from "@/components/primitives";
import { TAGLINE } from "@/screens/shared";

export function MessagesApp({ messages, onOpen, error, onRetry }: { messages: Message[]; onOpen: (m: Message) => void; error: string | null; onRetry: () => void }) {
  return (
    <div className="flex h-full flex-col bg-[#F8F7FC]">
      <div className="px-4 pt-2">
        <div className="flex h-12 items-center gap-3 rounded-full bg-[#ECE8F5] px-4 text-[#5d5a6e]">
          <Menu className="h-5 w-5" /><span className="flex-1 text-[15px]">Search conversations</span><Search className="h-5 w-5" />
          <div className="grid h-8 w-8 place-items-center rounded-full bg-[#5265D8] text-[13px] font-bold text-white">MV</div>
        </div>
      </div>
      <div className="px-5 pb-1 pt-4 text-[13px] font-semibold text-[#5d5a6e]">Messages</div>
      {error && <div className="px-4 pb-2"><ErrorBanner message={error} onRetry={onRetry} testId="error-boot" /></div>}
      <div className="no-scrollbar flex-1 overflow-y-auto pb-28">
        {messages.map((m) => (
          <button key={m.id} data-testid={`row-conversation-${m.id}`} onClick={() => onOpen(m)} className="flex w-full items-start gap-3 px-4 py-3 text-left transition hover:bg-[#EFEBF8] active:bg-[#E9E2FF]">
            <div className="grid h-11 w-11 shrink-0 place-items-center rounded-full text-[15px] font-bold text-white" style={{ background: m.avatar_color }}>{m.initials}</div>
            <div className="min-w-0 flex-1">
              <div className="flex items-baseline justify-between gap-2">
                <span className={`truncate text-[15.5px] ${m.unread ? "font-bold" : "font-medium"} text-[#20202A]`}>{m.sender}</span>
                <span className={`shrink-0 text-[12px] ${m.unread ? "font-bold text-[#6750A4]" : "text-[#77748a]"}`}>{m.timestamp_label}</span>
              </div>
              <div className={`line-clamp-2 text-[13.5px] leading-snug ${m.unread ? "text-[#20202A]" : "text-[#5d5a6e]"}`}>{m.content}</div>
            </div>
          </button>
        ))}
      </div>
      <div className="pointer-events-none absolute bottom-10 right-4 z-10">
        <div className="flex h-14 items-center gap-2 rounded-2xl bg-[#DCD3F8] px-5 text-[15px] font-semibold text-[#3a2c6e] shadow-md"><MessageSquareText className="h-5 w-5" />Start chat</div>
      </div>
    </div>
  );
}

export function ThreadView({ m, onBack }: { m: Message; onBack: () => void }) {
  return (
    <div className="flex h-full flex-col bg-[#F8F7FC]">
      <div className="flex items-center gap-2 px-2 py-1">
        <IconBtn label="Back" testId="button-thread-back" onClick={onBack}><ArrowLeft className="h-5 w-5" /></IconBtn>
        <div className="grid h-9 w-9 place-items-center rounded-full text-[13px] font-bold text-white" style={{ background: m.avatar_color }}>{m.initials}</div>
        <div className="flex-1 truncate text-[16px] font-semibold">{m.sender}</div>
        <MoreVertical className="mr-3 h-5 w-5 text-[#5d5a6e]" />
      </div>
      <div className="flex-1 px-4 pt-6">
        <div className="mb-2 text-center text-[11.5px] text-[#77748a]">{m.timestamp_label}</div>
        <div className="max-w-[86%] break-words rounded-3xl rounded-tl-md bg-[#ECE8F5] px-4 py-3 text-[15px] leading-relaxed text-[#20202A]" data-testid="text-thread-message">{m.content}</div>
      </div>
      <div className="mx-3 mb-10 flex h-12 items-center gap-2 rounded-full bg-[#ECE8F5] px-4 text-[14px] text-[#77748a]"><Plus className="h-5 w-5" />Text message</div>
    </div>
  );
}

function SaathiBrand() {
  return (
    <div className="flex items-center gap-2">
      <div className="ss-grad grid h-7 w-7 place-items-center rounded-full"><WaveGlyph bars={3} active={false} className="scale-[.6]" /></div>
      <span className="text-[13px] font-bold tracking-tight text-[#6750A4]">Sandesh Saathi</span>
    </div>
  );
}

function MessageCard({ m, i, onPick }: { m: Message; i: number; onPick: (m: Message) => void }) {
  return (
    <motion.button initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.05 * i }}
      whileTap={{ scale: 0.98 }} data-testid={`card-inbox-${m.id}`} onClick={() => onPick(m)}
      className={`relative w-full overflow-hidden rounded-3xl border p-4 text-left transition ${i === 0 ? "border-transparent bg-white shadow-[0_10px_30px_-14px_rgba(103,80,164,.55)]" : "border-[#E4DEF4] bg-white/70"}`}>
      {m.priority === "high" && <span className="ss-grad absolute inset-y-0 left-0 w-1.5" />}
      <div className="flex items-start gap-3">
        <KindIcon m={m} />
        <div className="min-w-0 flex-1">
          <div className="flex items-center justify-between gap-2"><span className="truncate text-[15px] font-bold">{m.sender}</span><span className="shrink-0 text-[11.5px] text-[#77748a]">{m.timestamp_label}</span></div>
          <div className="mt-0.5 break-words text-[14px] leading-snug text-[#3c3a4a]">{preview(m.content)}</div>
          <div className="mt-2 flex flex-wrap items-center gap-1.5">
            <span className="inline-flex items-center gap-1 rounded-full bg-[#F1EDFB] px-2 py-0.5 text-[11px] font-semibold text-[#5d5a6e]">
              {m.source === "WhatsApp" ? <MessageCircle className="h-3 w-3" /> : <MessageSquareText className="h-3 w-3" />}{m.source}
            </span>
            {m.priority !== "low" && <Pill tone={priorityTone(m.priority)}>{CATEGORY_TAG[m.category]}</Pill>}
          </div>
        </div>
        <ChevronRight className="mt-2 h-5 w-5 shrink-0 text-[#a39dbb]" />
      </div>
    </motion.button>
  );
}

export function InboxScreen({ messages, onPick, onClose, onPrefs, onVoice }: { messages: Message[]; onPick: (m: Message) => void; onClose: () => void; onPrefs: () => void; onVoice: () => void }) {
  const [filter, setFilter] = useState<"all" | "action">("all");
  const list = filter === "all" ? messages : messages.filter((m) => m.priority !== "low");
  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center justify-between px-5 pt-1">
        <SaathiBrand />
        <div className="flex">
          <IconBtn label="Preferences" testId="button-open-prefs" onClick={onPrefs}><Settings2 className="h-5 w-5" /></IconBtn>
          <IconBtn label="Close" testId="button-close-inbox" onClick={onClose}><X className="h-5 w-5" /></IconBtn>
        </div>
      </div>
      <div className="px-5 pb-3">
        <div className="text-[24px] font-extrabold leading-tight text-[#20202A]" data-testid="text-inbox-title">Your Messages</div>
        <div className="mt-0.5 text-[14px] text-[#5d5a6e]">Choose a message you want to understand.</div>
        <div className="mt-2.5 flex items-center gap-2 rounded-2xl bg-[#E9E2FF] px-3 py-2 text-[12px] font-medium text-[#4B3A86]" data-testid="text-access-note">
          <ShieldCheck className="h-4 w-4 shrink-0" />Showing the demo messages stored by the Sandesh Saathi server. Real Android notification access is not part of this web build.
        </div>
      </div>
      <div className="flex gap-2 px-5 pb-2">
        {(["all", "action"] as const).map((f) => (
          <button key={f} data-testid={`filter-${f}`} onClick={() => setFilter(f)}
            className={`h-9 rounded-full px-4 text-[13px] font-semibold transition ${filter === f ? "bg-[#6750A4] text-white" : "bg-[#EFEBF8] text-[#4B3A86]"}`}>
            {f === "all" ? `All (${messages.length})` : "Needs action"}
          </button>
        ))}
      </div>
      <div className="no-scrollbar flex-1 space-y-2.5 overflow-y-auto px-4 pb-4">
        {list.map((m, i) => <MessageCard key={m.id} m={m} i={i} onPick={onPick} />)}
        {!list.length && <div className="p-6 text-center text-[14px] text-[#77748a]">No messages.</div>}
      </div>
      <div className="border-t border-[#ECE7F7] px-4 pb-3 pt-3">
        <button data-testid="button-ask-voice" onClick={onVoice} className="flex h-14 w-full items-center gap-3 rounded-full bg-[#F1EDFB] pl-2 pr-5 text-left">
          <span className="ss-grad grid h-10 w-10 place-items-center rounded-full"><Mic className="h-5 w-5 text-white" /></span>
          <span className="flex-1 text-[14.5px] font-semibold text-[#4B3A86]">Ask Saathi anything</span>
          <WaveGlyph color="#6750A4" bars={4} className="scale-75" />
        </button>
        <div className="mt-2 text-center text-[10.5px] font-semibold leading-snug text-[#8a84a3]">{TAGLINE}</div>
      </div>
    </div>
  );
}
