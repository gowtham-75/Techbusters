import { Activity, Bot, CheckCircle2, CircleAlert, Hammer, ShieldCheck, Workflow } from "lucide-react";
import type { ExecutionEvent } from "@/api/types";

const ICON: Record<string, typeof Activity> = {
  WORKFLOW_STARTED: Workflow, WORKFLOW_COMPLETED: CheckCircle2, AGENT_STARTED: Bot, AGENT_COMPLETED: Bot,
  TOOL_REQUESTED: Hammer, TOOL_COMPLETED: Hammer, GUARDRAIL_DECISION: ShieldCheck, APPROVAL_REQUESTED: ShieldCheck,
  APPROVAL_DECIDED: ShieldCheck,
};

/** Execution trace from the LangGraph orchestrator: which agents and tools ran for the latest request. */
export function AgentLog({ events, compact = false }: { events: ExecutionEvent[]; compact?: boolean }) {
  const visible = events.filter((e) => !e.event_type.startsWith("NODE_"));
  const workflow = events[0]?.workflow;
  return (
    <div data-testid="panel-agent-log">
      <div className="mb-2 flex items-center justify-between">
        <div className="text-[12px] font-bold uppercase tracking-[.16em] text-[#6750A4]">Agent activity</div>
        {workflow && <span className="rounded-full bg-[#EFEBF8] px-2 py-0.5 font-mono text-[10.5px] text-[#4B3A86]">{workflow}</span>}
      </div>
      {!visible.length ? (
        <p className="text-[12.5px] text-[#77748a]" data-testid="text-agent-log-empty">Open a message to see which agents and tools run.</p>
      ) : (
        <ol className={`no-scrollbar space-y-1.5 overflow-y-auto ${compact ? "max-h-56" : "max-h-[340px]"}`}>
          {visible.map((e) => {
            const I = e.status === "failed" || e.status === "denied" || e.status === "blocked" ? CircleAlert : ICON[e.event_type] ?? Activity;
            return (
              <li key={`${e.execution_id}-${e.sequence}`} className="flex gap-2 text-[12px] leading-snug" data-testid="agent-log-item">
                <I className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#6750A4]" />
                <span className="min-w-0">
                  <span className="font-bold text-[#20202A]">{e.agent ?? "Orchestrator"}</span>{" "}
                  <span className="text-[#5d5a6e]">{e.summary}</span>
                </span>
              </li>
            );
          })}
        </ol>
      )}
    </div>
  );
}
