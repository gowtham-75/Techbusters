import { useEffect, useState, type ReactNode } from "react";
import { motion } from "framer-motion";
import { ShieldCheck, Timer } from "lucide-react";
import type { Approval } from "@/api/types";
import { ErrorBanner, GhostBtn, PrimaryBtn, SimTag } from "./primitives";

function useCountdown(expiresAt: string) {
  const [left, setLeft] = useState(() => Math.max(0, Math.round((Date.parse(expiresAt) - Date.now()) / 1000)));
  useEffect(() => {
    const t = window.setInterval(() => setLeft(Math.max(0, Math.round((Date.parse(expiresAt) - Date.now()) / 1000))), 1000);
    return () => window.clearInterval(t);
  }, [expiresAt]);
  return left;
}

/**
 * Human-in-the-loop confirmation. The approve call sends the exact payload hash the
 * server produced, so a changed payload or a replayed approval is rejected server-side.
 */
export function ApprovalDialog({
  approval, title, icon, children, approveLabel, rejectLabel, testIds, busy, error, onDecide,
}: {
  approval: Approval;
  title: string;
  icon?: ReactNode;
  children?: ReactNode;
  approveLabel: string;
  rejectLabel: string;
  testIds: { dialog: string; approve: string; reject: string };
  busy: boolean;
  error: string | null;
  onDecide: (d: "approve" | "reject") => void;
}) {
  const left = useCountdown(approval.expires_at);
  // Server time can be a demo clock; only show the timer when it is plausible.
  const showTimer = left > 0 && left <= 3600;
  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="absolute inset-0 z-20 grid place-items-center bg-[#20202A]/45 p-5">
      <motion.div initial={{ scale: 0.85, y: 20 }} animate={{ scale: 1, y: 0 }} exit={{ scale: 0.9, opacity: 0 }} transition={{ type: "spring", stiffness: 380, damping: 28 }}
        role="dialog" aria-modal="true" aria-label={title}
        className="max-h-full w-full overflow-y-auto rounded-[30px] bg-[#FBFAFF] p-6 text-center shadow-2xl" data-testid={testIds.dialog}>
        {icon && <div className="mx-auto mb-3 grid h-14 w-14 place-items-center rounded-full bg-[#E9E2FF]">{icon}</div>}
        <div className="text-[19px] font-extrabold">{title}</div>
        {children && <div className="mt-3 rounded-2xl bg-white p-4 text-left">{children}</div>}
        <div className="mt-3 flex items-start gap-2 rounded-2xl bg-[#E9E2FF] p-3 text-left text-[12.5px] leading-relaxed text-[#4B3A86]" data-testid="text-approval-summary">
          <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0" /><span>{approval.summary}</span>
        </div>
        <div className="mt-2 flex items-center justify-center gap-2 text-[11.5px] text-[#77748a]">
          {approval.simulated && <SimTag />}
          {showTimer && <span className="inline-flex items-center gap-1"><Timer className="h-3 w-3" />Expires in {Math.floor(left / 60)}:{String(left % 60).padStart(2, "0")}</span>}
          <span className="font-mono" title={approval.payload_hash}>#{approval.payload_hash.slice(0, 8)}</span>
        </div>
        {error && <div className="mt-3 text-left"><ErrorBanner message={error} testId="error-approval" /></div>}
        <div className="mt-5 grid grid-cols-2 gap-2">
          <GhostBtn testId={testIds.reject} disabled={busy} onClick={() => onDecide("reject")} className="h-12 text-[14px]">{rejectLabel}</GhostBtn>
          <PrimaryBtn testId={testIds.approve} busy={busy} onClick={() => onDecide("approve")} className="h-12 text-[14px]">{approveLabel}</PrimaryBtn>
        </div>
      </motion.div>
    </motion.div>
  );
}
