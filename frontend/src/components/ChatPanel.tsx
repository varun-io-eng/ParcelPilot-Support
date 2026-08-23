"use client";

import { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import { ArrowRight, Check, Loader2, Sparkles, X } from "lucide-react";
import ToolCallCard from "@/components/ToolCallCard";
import {
  ChatResponse,
  PendingAction,
  User as ApiUser,
  confirmAction,
  fetchUsers,
  sendChat,
} from "@/lib/api";

interface Message {
  role: "user" | "assistant";
  content: string;
  tool_calls?: ChatResponse["tool_calls"];
}

const CUSTOMER_SUGGESTIONS = [
  "Can Northstar cancel ORD-1001 without a cancellation fee? Explain why.",
  "A pickup is three hours late because of carrier fault. Should I get a service credit?",
  "What's the status of my open tickets?",
];

const INTERNAL_SUGGESTIONS = [
  "Investigate ORD-1042 for Northstar — is a service credit warranted?",
  "Which open tickets are breaching SLA right now?",
  "Are there recurring label printing issues across accounts?",
];

interface Props {
  mode: "customer" | "internal";
  defaultUserKey: string;
  variant?: "default" | "landing";
}

export default function ChatPanel({ mode, defaultUserKey, variant = "default" }: Props) {
  const [users, setUsers] = useState<ApiUser[]>([]);
  const [userKey, setUserKey] = useState(defaultUserKey);
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [pendingAction, setPendingAction] = useState<PendingAction | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  const isLanding = variant === "landing";
  const suggestions = mode === "customer" ? CUSTOMER_SUGGESTIONS : INTERNAL_SUGGESTIONS;
  const filteredUsers =
    mode === "customer"
      ? users.filter((u) => u.role === "customer")
      : users.filter((u) => u.role !== "customer");

  useEffect(() => {
    fetchUsers().then(setUsers);
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, pendingAction, loading]);

  function resetChat(key: string) {
    setUserKey(key);
    setMessages([]);
    setPendingAction(null);
  }

  async function handleSend(text?: string) {
    const content = (text || input).trim();
    if (!content || loading) return;
    setInput("");
    const userMsg: Message = { role: "user", content };
    const nextMessages = [...messages, userMsg];
    setMessages(nextMessages);
    setLoading(true);
    setPendingAction(null);

    try {
      const apiMessages = nextMessages.map((m) => ({ role: m.role, content: m.content }));
      const res = await sendChat(apiMessages, userKey);
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: res.reply, tool_calls: res.tool_calls },
      ]);
      if (res.pending_action?.action_id) setPendingAction(res.pending_action);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: `Sorry, something went wrong: ${err instanceof Error ? err.message : "Request failed"}.`,
        },
      ]);
    } finally {
      setLoading(false);
    }
  }

  async function handleConfirm(confirmed: boolean) {
    if (!pendingAction) return;
    setLoading(true);
    try {
      const result = await confirmAction(pendingAction.action_id, confirmed, userKey);
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: confirmed
            ? `**Confirmed.** ${(result as { message?: string }).message || "Done."}`
            : "Action cancelled.",
        },
      ]);
      setPendingAction(null);
    } finally {
      setLoading(false);
    }
  }

  const cardLabel = mode === "customer" ? "AI Support Agent" : "Internal Ops Assistant";
  const cardQuestion =
    mode === "customer"
      ? "What do you need help with today?"
      : "What should we investigate across support activity?";

  return (
    <div className={`flex flex-col flex-1 min-h-0 ${isLanding ? "card-premium" : "glass rounded-2xl"}`}>
      {/* Card header — reference style */}
      <div className="px-6 sm:px-8 pt-6 sm:pt-8 pb-4 shrink-0">
        <p className="label-caps mb-2">{cardLabel}</p>
        <h2 className="text-xl sm:text-2xl font-bold text-white tracking-tight">{cardQuestion}</h2>

        {/* Account pills */}
        <div className="flex flex-wrap gap-2 mt-4">
          {filteredUsers.map((u) => (
            <button
              key={u.key}
              type="button"
              onClick={() => resetChat(u.key)}
              className={`text-xs px-3 py-1 rounded-full border transition-all ${
                userKey === u.key
                  ? "bg-brand-500/20 border-brand-400/40 text-brand-300"
                  : "border-white/10 text-slate-500 hover:text-slate-300 hover:border-white/20"
              }`}
            >
              {u.display_name}
            </button>
          ))}
        </div>
      </div>

      {/* Conversation area */}
      {messages.length > 0 && (
        <div className="flex-1 overflow-y-auto px-6 sm:px-8 space-y-4 min-h-[200px] max-h-[45vh] border-t border-white/[0.06] py-4">
          {messages.map((msg, i) => (
            <div key={i} className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}>
              <div
                className={`max-w-[88%] rounded-2xl px-4 py-3 text-sm ${
                  msg.role === "user"
                    ? "bg-brand-600/30 border border-brand-500/25 text-white"
                    : "bg-surface-800/80 border border-white/[0.06] text-slate-200"
                }`}
              >
                <ReactMarkdown className="chat-prose">{msg.content}</ReactMarkdown>
                {msg.tool_calls && msg.tool_calls.length > 0 && (
                  <ToolCallCard toolCalls={msg.tool_calls} />
                )}
              </div>
            </div>
          ))}

          {pendingAction && (
            <div className="rounded-xl border border-amber-500/25 bg-amber-500/[0.06] p-4">
              <p className="text-sm font-semibold text-amber-200 mb-2">Confirm action</p>
              <pre className="text-xs text-slate-400 mb-3 overflow-x-auto">
                {JSON.stringify(pendingAction.preview, null, 2)}
              </pre>
              <div className="flex gap-2">
                <button type="button" onClick={() => handleConfirm(true)} disabled={loading} className="btn-cta text-xs py-2">
                  <Check size={14} /> Confirm
                </button>
                <button type="button" onClick={() => handleConfirm(false)} disabled={loading} className="btn-ghost text-xs">
                  <X size={14} /> Cancel
                </button>
              </div>
            </div>
          )}

          {loading && (
            <div className="flex items-center gap-2 text-slate-500 text-sm py-2">
              <Loader2 size={16} className="animate-spin text-brand-400" />
              Searching policies & data…
            </div>
          )}
          <div ref={bottomRef} />
        </div>
      )}

      {/* Input area — reference landing style */}
      <div className={`px-6 sm:px-8 pb-6 sm:pb-8 ${messages.length > 0 ? "border-t border-white/[0.06] pt-4" : ""}`}>
        {messages.length === 0 && (
          <div className="mb-4 space-y-2">
            {suggestions.map((s) => (
              <button
                key={s}
                type="button"
                onClick={() => handleSend(s)}
                className="block w-full text-left text-sm text-slate-500 hover:text-slate-300 transition-colors py-1.5 border-b border-white/[0.04] last:border-0"
              >
                {s}
              </button>
            ))}
          </div>
        )}

        <form
          onSubmit={(e) => {
            e.preventDefault();
            handleSend();
          }}
          className="relative"
        >
          <textarea
            ref={inputRef}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                handleSend();
              }
            }}
            placeholder={
              mode === "customer"
                ? "Ask about an order, cancellation, service credit, or policy…"
                : "Investigate tickets, orders, SLA breaches…"
            }
            rows={messages.length === 0 ? 3 : 2}
            disabled={loading}
            className="w-full bg-transparent text-white text-base sm:text-lg placeholder:text-slate-600 focus:outline-none resize-none leading-relaxed pr-36"
          />

          <div className="absolute bottom-0 right-0">
            <button
              type="submit"
              disabled={loading || !input.trim()}
              className="btn-cta"
            >
              {loading ? (
                <Loader2 size={16} className="animate-spin" />
              ) : (
                <>
                  {messages.length === 0 ? "Get Support Answer" : "Send"}
                  <ArrowRight size={16} />
                </>
              )}
            </button>
          </div>
        </form>

        {messages.length === 0 && (
          <p className="text-[11px] text-slate-600 mt-4 flex items-center gap-1.5">
            <Sparkles size={11} className="text-brand-400" />
            Powered by document search, data lookup & confirmed actions
          </p>
        )}
      </div>
    </div>
  );
}
