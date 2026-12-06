import { ShieldAlert, ShieldCheck, ShieldQuestion, ShieldX } from "lucide-react";
import type { UrlAssessment } from "@/api/types";
import { Pill } from "./primitives";

const META = {
  SAFE_VERIFIED: { label: "No threats found", tone: "green" as const, Icon: ShieldCheck },
  POTENTIALLY_UNSAFE: { label: "Potentially unsafe", tone: "red" as const, Icon: ShieldX },
  UNVERIFIED: { label: "Not verified", tone: "amber" as const, Icon: ShieldQuestion },
  CHECK_FAILED: { label: "Check failed", tone: "amber" as const, Icon: ShieldAlert },
};

export function UrlSafetyCard({ a }: { a: UrlAssessment }) {
  const m = a.provider_verdict === "THREAT_FOUND" && !a.provider_mock
    ? { label: "Malicious link detected", tone: "red" as const, Icon: ShieldX }
    : META[a.status] ?? META.UNVERIFIED;
  return (
    <div className="rounded-[24px] border border-[#E4DEF4] bg-white p-4" data-testid={`card-url-${a.id}`}>
      <div className="flex items-start gap-3">
        <m.Icon className={`h-6 w-6 shrink-0 ${a.status === "POTENTIALLY_UNSAFE" ? "text-[#A3283A]" : a.status === "SAFE_VERIFIED" ? "text-[#1D6B43]" : "text-[#7A4B00]"}`} />
        <div className="min-w-0 flex-1">
          <div className="break-all font-mono text-[12.5px] text-[#20202A]" data-testid="text-url">{a.normalized_url ?? a.url}</div>
          <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
            <Pill tone={m.tone}><span data-testid="text-url-status">{a.status}</span></Pill>
            <span className="text-[11.5px] text-[#77748a]">{m.label} · {a.provider}{a.provider_mock ? " (mock)" : ""}</span>
          </div>
        </div>
      </div>
      <p className="mt-3 text-[14px] font-semibold leading-snug text-[#20202A]" data-testid="text-url-recommendation">{a.recommendation}</p>
      {a.indicators.length > 0 && (
        <ul className="mt-3 space-y-1.5">
          {a.indicators.map((i) => (
            <li key={i.code} className="text-[12.5px] leading-snug text-[#3c3a4a]"><span className="font-mono text-[10.5px] font-bold text-[#6750A4]">{i.code}</span> — {i.description}</li>
          ))}
        </ul>
      )}
      {a.limitations.length > 0 && (
        <div className="mt-3 rounded-2xl bg-[#F4F1FD] p-3">
          <div className="mb-1 text-[11px] font-bold uppercase tracking-wide text-[#5d5a6e]">Limitations</div>
          <ul className="list-disc space-y-1 pl-4 text-[12px] leading-snug text-[#5d5a6e]">{a.limitations.map((l) => <li key={l}>{l}</li>)}</ul>
        </div>
      )}
    </div>
  );
}
