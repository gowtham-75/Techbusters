import { ShieldAlert, ShieldCheck, ShieldQuestion, ShieldX } from "lucide-react";
import type { MessageSecurityAssessment } from "@/api/types";
import { UrlSafetyCard } from "./UrlSafetyCard";

const META = {
  NO_OBVIOUS_THREAT: { Icon: ShieldCheck, style: "border-[#C5E5D2] bg-[#F0FAF3] text-[#1D6B43]" },
  SUSPICIOUS: { Icon: ShieldAlert, style: "border-[#F2D9A8] bg-[#FFFAF0] text-[#7A4B00]" },
  POTENTIAL_SCAM: { Icon: ShieldX, style: "border-[#EBC2C8] bg-[#FFF1F3] text-[#A3283A]" },
  MALICIOUS_LINK: { Icon: ShieldX, style: "border-[#EBC2C8] bg-[#FFF1F3] text-[#A3283A]" },
  UNABLE_TO_VERIFY: { Icon: ShieldQuestion, style: "border-[#F2D9A8] bg-[#FFFAF0] text-[#7A4B00]" },
};

export function ScamAwarenessCard({ assessment }: { assessment: MessageSecurityAssessment }) {
  const meta = META[assessment.category];
  return (
    <section className={`rounded-[24px] border p-4 ${meta.style}`} aria-label="Message security assessment"
      role={assessment.category === "POTENTIAL_SCAM" || assessment.category === "MALICIOUS_LINK" ? "alert" : "status"}
      data-testid="card-scam-awareness">
      <h2 className="flex items-center gap-2 text-[14px] font-bold" data-testid="text-scam-category">
        <meta.Icon className="h-5 w-5 shrink-0" />{assessment.title}
      </h2>
      {assessment.reasons.length > 0 && <p className="mt-2 text-[13px] leading-relaxed">{assessment.reasons.slice(0, 2).join(" ")}</p>}
      <ul className="mt-2 list-disc space-y-1 pl-4 text-[13px] font-semibold">
        {assessment.precautions.map((precaution) => <li key={precaution}>{precaution}</li>)}
      </ul>
      <p className="mt-2 text-[12px]">{assessment.limitations[0]}</p>
      <details className="mt-3 text-[12px]">
        <summary className="cursor-pointer font-bold">Assessment details{assessment.links.length > 0 ? ` · ${assessment.links.length} link(s)` : ""}</summary>
        <ul className="mt-2 list-disc space-y-1 pl-4">
          {assessment.reasons.slice(2).map((reason) => <li key={reason}>{reason}</li>)}
          {assessment.limitations.slice(1).map((limitation) => <li key={limitation}>{limitation}</li>)}
        </ul>
        <div className="mt-3 space-y-2">{assessment.links.map((link) => <UrlSafetyCard key={link.id} a={link} />)}</div>
      </details>
    </section>
  );
}
