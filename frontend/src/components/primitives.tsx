import { useMemo, type ReactNode } from "react";
import { motion } from "framer-motion";
import { AlertTriangle, ArrowLeft, GraduationCap, Info, Landmark, Loader2, Package, RotateCcw, Users, X, Zap } from "lucide-react";
import type { Category, Message, Priority } from "@/api/types";

export function WaveGlyph({ active = true, bars = 5, className = "", color = "#fff" }: { active?: boolean; bars?: number; className?: string; color?: string }) {
  const heights = [0.45, 0.8, 1, 0.7, 0.4, 0.9, 0.6];
  return (
    <div className={`flex items-center gap-[3px] ${className}`}>
      {Array.from({ length: bars }).map((_, i) => (
        <span
          key={i}
          className={active ? "ss-bar" : ""}
          style={{ width: 3, height: 22 * heights[i % heights.length], borderRadius: 3, background: color, animationDelay: `${i * 0.12}s`, opacity: active ? 1 : 0.85 }}
        />
      ))}
    </div>
  );
}

export function Waveform({ playing, progress }: { playing: boolean; progress: number }) {
  const bars = useMemo(() => Array.from({ length: 42 }, (_, i) => 0.25 + Math.abs(Math.sin(i * 1.7) * Math.cos(i * 0.6)) * 0.75), []);
  return (
    <div className="flex h-12 items-center gap-[3px]" data-testid="waveform">
      {bars.map((h, i) => {
        const done = i / bars.length <= progress;
        return (
          <motion.span
            key={i}
            animate={playing ? { scaleY: [h, Math.min(1, h + 0.45), h * 0.6, h] } : { scaleY: h }}
            transition={playing ? { duration: 0.9 + (i % 5) * 0.12, repeat: Infinity, ease: "easeInOut" } : { duration: 0.3 }}
            className="flex-1 rounded-full origin-center"
            style={{ height: 44, background: done ? "linear-gradient(180deg,#6750A4,#5265D8)" : "#D9D2F2" }}
          />
        );
      })}
    </div>
  );
}

export function IconBtn({ onClick, children, label, testId, className = "", disabled }: { onClick: () => void; children: ReactNode; label: string; testId: string; className?: string; disabled?: boolean }) {
  return (
    <button aria-label={label} data-testid={testId} onClick={onClick} disabled={disabled} className={`grid h-11 w-11 place-items-center rounded-full text-[#20202A] transition active:scale-90 hover:bg-[#E9E2FF] disabled:opacity-40 ${className}`}>
      {children}
    </button>
  );
}

export function SheetHeader({ title, sub, onBack, onClose, right }: { title: string; sub?: string; onBack?: () => void; onClose?: () => void; right?: ReactNode }) {
  return (
    <div className="flex items-center gap-1 px-2 pb-2 pt-1">
      {onBack && <IconBtn label="Back" testId="button-back" onClick={onBack}><ArrowLeft className="h-5 w-5" /></IconBtn>}
      <div className="min-w-0 flex-1 px-1">
        <div className="truncate text-[17px] font-bold text-[#20202A]">{title}</div>
        {sub && <div className="truncate text-[12.5px] text-[#5d5a6e]">{sub}</div>}
      </div>
      {right}
      {onClose && <IconBtn label="Close" testId="button-close" onClick={onClose}><X className="h-5 w-5" /></IconBtn>}
    </div>
  );
}

export function Pill({ children, tone = "lav" }: { children: ReactNode; tone?: "lav" | "red" | "blue" | "green" | "amber" }) {
  const t = {
    lav: "bg-[#E9E2FF] text-[#4B3A86]", red: "bg-[#FFE3E6] text-[#A3283A]", blue: "bg-[#E1E7FF] text-[#3242A8]",
    green: "bg-[#DDF5E8] text-[#1D6B43]", amber: "bg-[#FFF4E0] text-[#7A4B00]",
  }[tone];
  return <span className={`inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-[11.5px] font-semibold ${t}`}>{children}</span>;
}

export function PrimaryBtn({ children, onClick, testId, disabled, className = "", busy }: { children: ReactNode; onClick: () => void; testId: string; disabled?: boolean; className?: string; busy?: boolean }) {
  return (
    <motion.button whileTap={{ scale: 0.96 }} disabled={disabled || busy} data-testid={testId} onClick={onClick} aria-busy={busy || undefined}
      className={`ss-grad flex h-14 w-full items-center justify-center gap-2 rounded-full text-[16px] font-bold text-white shadow-[0_10px_24px_-10px_rgba(82,101,216,.8)] disabled:opacity-50 ${className}`}>
      {busy ? <Loader2 className="h-5 w-5 animate-spin" /> : null}
      {children}
    </motion.button>
  );
}

export function GhostBtn({ children, onClick, testId, className = "", disabled }: { children: ReactNode; onClick: () => void; testId: string; className?: string; disabled?: boolean }) {
  return (
    <motion.button whileTap={{ scale: 0.96 }} data-testid={testId} onClick={onClick} disabled={disabled}
      className={`flex h-14 w-full items-center justify-center gap-2 rounded-full border border-[#CFC6EC] bg-white/70 text-[16px] font-bold text-[#6750A4] disabled:opacity-50 ${className}`}>
      {children}
    </motion.button>
  );
}

export function SimTag() {
  return <span className="rounded-full bg-[#20202A]/80 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-white">Simulated</span>;
}

export function Toggle({ on }: { on: boolean }) {
  return (
    <span className={`relative h-8 w-14 shrink-0 rounded-full transition ${on ? "bg-[#6750A4]" : "bg-[#CFC6EC]"}`}>
      <motion.span layout className={`absolute top-1 h-6 w-6 rounded-full bg-white shadow ${on ? "right-1" : "left-1"}`} />
    </span>
  );
}

export function ErrorBanner({ message, onRetry, onDismiss, testId = "error-banner" }: { message: string; onRetry?: () => void; onDismiss?: () => void; testId?: string }) {
  return (
    <div role="alert" data-testid={testId} className="flex items-start gap-2 rounded-2xl border border-[#F2C9CF] bg-[#FFF1F3] p-3 text-[13.5px] text-[#A3283A]">
      <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
      <span className="flex-1">{message}</span>
      {onRetry && <button data-testid={`${testId}-retry`} onClick={onRetry} className="flex items-center gap-1 rounded-full bg-white px-2.5 py-1 text-[12px] font-bold"><RotateCcw className="h-3 w-3" />Retry</button>}
      {onDismiss && <button aria-label="Dismiss" data-testid={`${testId}-dismiss`} onClick={onDismiss} className="rounded-full p-1"><X className="h-3.5 w-3.5" /></button>}
    </div>
  );
}

export function InfoNote({ children, testId }: { children: ReactNode; testId?: string }) {
  return (
    <div data-testid={testId} className="flex items-start gap-2 rounded-2xl bg-[#FFF4E0] p-3 text-[12.5px] leading-relaxed text-[#7A4B00]">
      <Info className="mt-0.5 h-4 w-4 shrink-0" /><span>{children}</span>
    </div>
  );
}

export function Loading({ label = "Saathi is thinking...", testId = "status-loading" }: { label?: string; testId?: string }) {
  return (
    <div className="grid h-full place-items-center p-6 text-center" data-testid={testId} role="status">
      <div>
        <div className="ss-grad mx-auto grid h-14 w-14 place-items-center rounded-full"><WaveGlyph /></div>
        <div className="mt-3 text-[14px] font-bold text-[#4B3A86]">{label}</div>
      </div>
    </div>
  );
}

/* ---------- message presentation ---------- */

export const CATEGORY_TAG: Record<Category, string> = {
  BILL_DUE: "Bill due", DEADLINE: "Deadline", BANK_NOTIFICATION: "Information", DELIVERY: "Delivery", PERSONAL: "Family", GENERAL: "General",
};
const CATEGORY_ICON = { BILL_DUE: Zap, DEADLINE: GraduationCap, BANK_NOTIFICATION: Landmark, DELIVERY: Package, PERSONAL: Users, GENERAL: Info } as const;

export function priorityTone(p: Priority): "red" | "blue" | "lav" {
  return p === "high" ? "red" : p === "medium" ? "blue" : "lav";
}

export function KindIcon({ m, size = "h-10 w-10" }: { m: Message; size?: string }) {
  const I = CATEGORY_ICON[m.category] ?? Info;
  return <div className={`grid ${size} shrink-0 place-items-center rounded-2xl text-white`} style={{ background: m.avatar_color }}><I className="h-5 w-5" /></div>;
}

export function preview(text: string, n = 90) {
  return text.length > n ? `${text.slice(0, n - 1).trimEnd()}…` : text;
}

export function fmtDate(d: string) {
  const dt = new Date(d + "T00:00:00");
  if (Number.isNaN(dt.getTime())) return d;
  return dt.toLocaleDateString("en-IN", { weekday: "short", day: "numeric", month: "long", year: "numeric" });
}

export function fmtTime(t: string) {
  const [h, mi] = t.split(":").map(Number);
  if (Number.isNaN(h) || Number.isNaN(mi)) return t;
  return `${((h + 11) % 12) + 1}:${String(mi).padStart(2, "0")} ${h < 12 ? "AM" : "PM"}`;
}
