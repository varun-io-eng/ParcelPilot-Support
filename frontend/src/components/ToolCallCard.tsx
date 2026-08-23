"use client";

import { useState } from "react";
import {
  ChevronDown,
  ChevronRight,
  Database,
  FileSearch,
  ShieldCheck,
  Zap,
} from "lucide-react";
import type { ToolCall } from "@/lib/api";

const TOOL_META: Record<string, { label: string; icon: typeof FileSearch }> = {
  search_documents: { label: "Policy search", icon: FileSearch },
  lookup_structured_data: { label: "Account data", icon: Database },
  prepare_action: { label: "Action prepared", icon: Zap },
  confirm_action: { label: "Action confirmed", icon: Zap },
};

function isSuccessful(tc: ToolCall): boolean {
  const r = tc.result as Record<string, unknown> | undefined;
  if (!r) return false;
  return !r.error;
}

function summarizeResult(tc: ToolCall): string {
  const r = tc.result as Record<string, unknown> | undefined;
  if (!r || r.error) return "";

  if (tc.tool === "search_documents" && Array.isArray(r.results)) {
    const n = (r.results as unknown[]).length;
    return n ? `${n} policy source${n !== 1 ? "s" : ""}` : "";
  }
  if (tc.tool === "lookup_structured_data") {
    if (r.entity === "calculate_cancellation_fee") {
      const fee = r.fee_usd;
      return fee === 0 ? "No fee applies" : `Fee: $${fee ?? "—"}`;
    }
    if (r.entity === "calculate_service_credit") {
      return r.eligible
        ? `Credit eligible (${r.recommended_credit_pct_of_charges}%)`
        : "Not eligible for credit";
    }
    if (r.data && typeof r.data === "object" && "order_id" in (r.data as object)) {
      return `Order ${(r.data as { order_id: string }).order_id}`;
    }
    if (r.entity === "account") {
      return "Account verified";
    }
  }
  if (tc.tool === "prepare_action") return "Ready for your confirmation";
  if (tc.tool === "confirm_action") return String(r.message || r.status);
  return "";
}

export function filterSuccessfulToolCalls(toolCalls: ToolCall[]): ToolCall[] {
  return toolCalls.filter(isSuccessful);
}

export default function ToolCallCard({ toolCalls }: { toolCalls: ToolCall[] }) {
  const [expanded, setExpanded] = useState(false);
  const visible = filterSuccessfulToolCalls(toolCalls);

  if (!visible.length) return null;

  return (
    <div className="tool-call-wrap">
      <button type="button" onClick={() => setExpanded(!expanded)} className="tool-call-toggle">
        {expanded ? <ChevronDown size={12} /> : <ChevronRight size={12} />}
        <ShieldCheck size={11} />
        Sources checked ({visible.length})
      </button>

      <div className="mt-2 flex flex-wrap gap-1.5">
        {visible.map((tc, i) => {
          const meta = TOOL_META[tc.tool] || { label: tc.tool, icon: Database };
          const Icon = meta.icon;
          const summary = summarizeResult(tc);
          return (
            <span key={i} className="tool-call-pill">
              <Icon size={11} />
              {meta.label}
              {summary && <span className="tool-call-pill-detail">· {summary}</span>}
            </span>
          );
        })}
      </div>

      {expanded && (
        <div className="mt-2 space-y-2">
          {visible.map((tc, i) => (
            <pre key={i} className="tool-call-pre">
              {JSON.stringify(tc.result ?? tc.arguments, null, 2)}
            </pre>
          ))}
        </div>
      )}
    </div>
  );
}
