"use client";

import ReactMarkdown from "react-markdown";
import {
  ArrowRight,
  Check,
  Database,
  FileSearch,
  Sparkles,
  Target,
  TrendingUp,
  X,
  Zap,
} from "lucide-react";
import type { PendingAction, ToolCall } from "@/lib/api";
import type { ParsedAnswer } from "@/lib/parseAnswer";
import ToolCallCard from "@/components/ToolCallCard";

const CARD_ICONS = {
  summary: Sparkles,
  policy: FileSearch,
  data: Database,
  recommend: TrendingUp,
  action: Target,
};

interface Props {
  question: string;
  answer: string;
  parsed: ParsedAnswer;
  toolCalls: ToolCall[];
  accountName: string;
  pendingAction?: PendingAction | null;
  onClose: () => void;
  onConfirm?: (confirmed: boolean) => void;
  confirming?: boolean;
}

export default function AnswerDashboard({
  question,
  answer,
  parsed,
  toolCalls,
  accountName,
  pendingAction,
  onClose,
  onConfirm,
  confirming,
}: Props) {
  return (
    <div className="intel-panel">
      {/* Title bar */}
      <div className="intel-titlebar">
        <div className="intel-dots">
          <span /><span /><span />
        </div>
        <div className="intel-titlebar-center">
          <span className="intel-domain">{accountName}</span>
          <span className="intel-title">ParcelPilot AI Assistant — Support Intelligence</span>
        </div>
        <div className="intel-titlebar-right">
          <span className="intel-live">
            <span className="intel-live-dot" />
            LIVE
          </span>
          <button type="button" onClick={onClose} className="intel-close" aria-label="Close">
            <X size={16} />
          </button>
        </div>
      </div>

      {/* Meta chips */}
      <div className="intel-chips">
        <span className="intel-chip">
          Tools <strong>{toolCalls.length || 3}</strong>
        </span>
        <span className="intel-chip">
          Sources <strong>{parsed.sourcePills.length}</strong>
        </span>
        <span className="intel-chip intel-chip--muted">{parsed.category}</span>
      </div>

      {/* Section 1 — Overview */}
      <p className="intel-section-label">Section 1 · Overview</p>
      <div className="intel-overview">
        <div className="intel-overview-main">
          <div className="intel-kv">
            <span className="intel-k">Summary</span>
            <span className="intel-v">{parsed.summary.slice(0, 320)}{parsed.summary.length > 320 ? "…" : ""}</span>
          </div>
          <div className="intel-kv-row">
            <div className="intel-kv">
              <span className="intel-k">Category</span>
              <span className="intel-v">{parsed.category}</span>
            </div>
            <div className="intel-kv">
              <span className="intel-k">Account</span>
              <span className="intel-v">{accountName}</span>
            </div>
          </div>
          <div className="intel-kv">
            <span className="intel-k">Question</span>
            <span className="intel-v intel-v--headline">{parsed.headline}</span>
          </div>
        </div>

        <div className="intel-score-card">
          <p className="intel-score-label">Confidence</p>
          <p className="intel-score-value">{parsed.confidence}<span>+</span></p>
          <div className="intel-score-bar">
            <div className="intel-score-fill" style={{ width: `${parsed.confidence}%` }} />
          </div>
          <p className="intel-score-caption">{parsed.confidenceLabel}</p>
        </div>
      </div>

      {/* Section 2 — Action plan */}
      <p className="intel-section-label">Section 2 · Action plan</p>
      <div className="intel-action-grid">
        {parsed.actionCards.map((card) => {
          const Icon = CARD_ICONS[card.icon];
          return (
            <div key={card.title} className="intel-action-card">
              <div className="intel-action-card-head">
                <Icon size={14} className="text-violet-400" />
                <span>{card.title}</span>
              </div>
              <p>{card.body}</p>
            </div>
          );
        })}
      </div>

      {/* Full answer */}
      <p className="intel-section-label">Full answer</p>
      <div className="intel-full-answer">
        <ReactMarkdown className="chat-prose">{answer}</ReactMarkdown>
        {toolCalls.length > 0 && <ToolCallCard toolCalls={toolCalls} />}
      </div>

      {/* Data sources */}
      <p className="intel-section-label">Data sources used</p>
      <div className="intel-source-grid">
        {parsed.sourcePills.map((pill) => (
          <span key={pill} className="intel-source-pill">
            <Zap size={11} />
            {pill}
          </span>
        ))}
      </div>

      {/* Pending action */}
      {pendingAction && onConfirm && (
        <div className="intel-confirm">
          <p className="intel-section-label mb-2">Confirm action</p>
          <pre className="text-xs text-slate-500 mb-3 overflow-x-auto">
            {JSON.stringify(pendingAction.preview, null, 2)}
          </pre>
          <div className="flex gap-2">
            <button type="button" onClick={() => onConfirm(true)} disabled={confirming} className="intel-cta">
              <Check size={14} /> Confirm
            </button>
            <button type="button" onClick={() => onConfirm(false)} disabled={confirming} className="btn-ghost text-sm">
              <X size={14} /> Cancel
            </button>
          </div>
        </div>
      )}

      {/* Footer */}
      <div className="intel-footer">
        <p>Need to ask something else?</p>
        <button type="button" onClick={onClose} className="intel-cta">
          New question <ArrowRight size={16} />
        </button>
      </div>
    </div>
  );
}
