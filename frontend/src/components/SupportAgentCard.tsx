"use client";

import { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import AnswerMarkdown from "@/components/AnswerMarkdown";
import {
  ArrowUp,
  Check,
  Loader2,
  MessageSquarePlus,
  Sparkles,
  X,
} from "lucide-react";
import ToolCallCard from "@/components/ToolCallCard";
import {
  ChatResponse,
  PendingAction,
  User as ApiUser,
  confirmAction,
  fetchUsers,
  sendChat,
} from "@/lib/api";
import { INVALID_PROMPT_MESSAGE, OFFLINE_FALLBACK_MESSAGE, isMeaningfulPrompt } from "@/lib/validatePrompt";

interface Message {
  role: "user" | "assistant";
  content: string;
  tool_calls?: ChatResponse["tool_calls"];
}

interface PromptSuggestion {
  title: string;
  description: string;
  prompt: string;
}

const LOADING_QUOTES = [
  "Searching policies and agreements…",
  "Cross-referencing your account data…",
  "Building a clear, sourced answer…",
  "Ranking sources by authority…",
];

const CUSTOMER_PROMPTS: PromptSuggestion[] = [
  {
    title: "Cancel without a fee",
    description: "Can Northstar cancel ORD-1001 without a cancellation fee?",
    prompt: "Can Northstar cancel ORD-1001 without a cancellation fee?",
  },
  {
    title: "Service credit check",
    description: "Is LumenWorks eligible for a delivery delay service credit?",
    prompt: "Is LumenWorks eligible for a delivery delay service credit?",
  },
  {
    title: "Late delivery policy",
    description: "What is our policy on late deliveries and customer credits?",
    prompt: "What is our policy on late deliveries and customer credits?",
  },
  {
    title: "Order status lookup",
    description: "Where is order ORD-1002 and when is it expected to arrive?",
    prompt: "Where is order ORD-1002 and when is it expected to arrive?",
  },
];

const INTERNAL_PROMPTS: PromptSuggestion[] = [
  {
    title: "SLA breaches",
    description: "Which accounts have SLA breaches this week?",
    prompt: "Which accounts have SLA breaches this week?",
  },
  {
    title: "Recurring issues",
    description: "What recurring support themes are showing up in tickets?",
    prompt: "What recurring support themes are showing up in tickets?",
  },
  {
    title: "Cross-account lookup",
    description: "Compare open tickets across Northstar and LumenWorks.",
    prompt: "Compare open tickets across Northstar and LumenWorks.",
  },
  {
    title: "Escalation candidates",
    description: "Which tickets should be escalated based on SLA risk?",
    prompt: "Which tickets should be escalated based on SLA risk?",
  },
];

interface Props {
  mode?: "customer" | "internal";
  defaultUserKey?: string;
}

export default function SupportAgentCard({
  mode = "customer",
  defaultUserKey = "northstar",
}: Props) {
  const [users, setUsers] = useState<ApiUser[]>([]);
  const [userKey, setUserKey] = useState(defaultUserKey);
  const [input, setInput] = useState("");
  const [messages, setMessages] = useState<Message[]>([]);
  const [loading, setLoading] = useState(false);
  const [pendingAction, setPendingAction] = useState<PendingAction | null>(null);
  const [quoteIdx, setQuoteIdx] = useState(0);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const threadRef = useRef<HTMLDivElement>(null);

  const suggestions = mode === "customer" ? CUSTOMER_PROMPTS : INTERNAL_PROMPTS;
  const heroTitle =
    mode === "customer" ? "What's on your mind?" : "What should we investigate?";
  const heroSubtitle =
    mode === "customer"
      ? "Ask a question, or start with one of these."
      : "Run an ops query, or pick a starting point below.";

  const accountUsers =
    mode === "customer"
      ? users.filter((u) => u.role === "customer")
      : users.filter((u) => u.role !== "customer");

  const hasConversation = messages.length > 0 || loading;
  const isLanding = !hasConversation;

  useEffect(() => {
    fetchUsers().then(setUsers);
  }, []);

  useEffect(() => {
    if (!loading) return;
    const id = setInterval(() => setQuoteIdx((i) => (i + 1) % LOADING_QUOTES.length), 2400);
    return () => clearInterval(id);
  }, [loading]);

  useEffect(() => {
    threadRef.current?.scrollTo({ top: threadRef.current.scrollHeight, behavior: "smooth" });
  }, [messages, loading]);

  function startNewChat() {
    setMessages([]);
    setPendingAction(null);
    setInput("");
    setLoading(false);
  }

  function resetSession(key: string) {
    setUserKey(key);
    startNewChat();
  }

  async function handleSubmit(e?: React.FormEvent, overrideText?: string) {
    e?.preventDefault();
    const q = (overrideText ?? input).trim();
    if (!q || loading) return;

    setInput("");
    const userMsg: Message = { role: "user", content: q };
    const nextMessages = [...messages, userMsg];
    setMessages(nextMessages);
    setPendingAction(null);

    if (!isMeaningfulPrompt(q)) {
      setMessages((prev) => [...prev, { role: "assistant", content: INVALID_PROMPT_MESSAGE }]);
      return;
    }

    setLoading(true);
    const history = nextMessages.map((m) => ({ role: m.role, content: m.content }));

    try {
      const res = await sendChat(history, userKey);
      const reply = (res.reply || "").trim();
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: reply || INVALID_PROMPT_MESSAGE,
          tool_calls: res.tool_calls,
        },
      ]);
      if (res.pending_action?.action_id) setPendingAction(res.pending_action);
    } catch {
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: OFFLINE_FALLBACK_MESSAGE },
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
      const msg = confirmed
        ? `Action confirmed: ${(result as { message?: string }).message || "Done."}`
        : "Action cancelled.";
      setMessages((prev) => [...prev, { role: "assistant", content: `**${msg}**` }]);
      setPendingAction(null);
    } finally {
      setLoading(false);
    }
  }

  const accountSelect =
    accountUsers.length > 1 ? (
      <select
        value={userKey}
        onChange={(e) => resetSession(e.target.value)}
        className="account-select"
        aria-label="Account"
      >
        {accountUsers.map((u) => (
          <option key={u.key} value={u.key}>
            {u.display_name}
          </option>
        ))}
      </select>
    ) : null;

  const floatingInput = (
    <div className="floating-input-wrap">
      <form onSubmit={(e) => handleSubmit(e)} className="floating-input">
        <textarea
          ref={textareaRef}
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder={hasConversation ? "Ask a follow-up…" : "Ask anything…"}
          disabled={loading}
          rows={1}
          className="floating-textarea"
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              handleSubmit();
            }
          }}
        />
        <div className="floating-input-meta">
          <span className="floating-hint">Enter to send · Shift + Enter for a new line</span>
          <div className="floating-input-actions">
            {accountSelect}
            <button
              type="submit"
              disabled={!input.trim() || loading}
              className="floating-send"
              aria-label="Send message"
            >
              {loading ? <Loader2 size={18} className="animate-spin" /> : <ArrowUp size={18} strokeWidth={2.5} />}
            </button>
          </div>
        </div>
      </form>
    </div>
  );

  function renderAnswerCard(msg: Message, question?: Message, isLatest = false) {
    return (
      <div key={`answer-${question?.content ?? msg.content}`} className="answer-card answer-card--inline">
        <div className="answer-header">
          <div className="answer-header-icon">
            <Sparkles size={16} />
          </div>
          <div>
            <p className="answer-eyebrow">AI Support Response</p>
            <p className="answer-subtitle">
              {messages.filter((m) => m.role === "user").length > 1
                ? "Follow-up answer · context preserved"
                : "Sourced from your policies & account data"}
            </p>
          </div>
        </div>

        {question && (
          <div className="answer-question-block">
            <p className="answer-block-label">Your question</p>
            <p className="answer-question-text">{question.content}</p>
          </div>
        )}

        <div className="answer-body-block">
          <p className="answer-block-label">Answer</p>
          <div className="answer-prose">
            <AnswerMarkdown content={msg.content} />
          </div>
          {msg.tool_calls && msg.tool_calls.length > 0 && (
            <ToolCallCard toolCalls={msg.tool_calls} />
          )}
        </div>

        {isLatest && pendingAction && (
          <div className="answer-confirm">
            <p className="answer-block-label">Confirm action</p>
            <pre className="confirm-pre">
              {JSON.stringify(pendingAction.preview, null, 2)}
            </pre>
            <div className="flex gap-2">
              <button type="button" onClick={() => handleConfirm(true)} className="btn-primary text-sm py-2">
                <Check size={14} /> Confirm
              </button>
              <button type="button" onClick={() => handleConfirm(false)} className="btn-ghost text-sm">
                <X size={14} /> Cancel
              </button>
            </div>
          </div>
        )}
      </div>
    );
  }

  function renderConversation() {
    const pairs: { user?: Message; assistant?: Message; userIdx: number }[] = [];
    for (let i = 0; i < messages.length; i++) {
      if (messages[i].role === "user") {
        const assistant = messages[i + 1]?.role === "assistant" ? messages[i + 1] : undefined;
        pairs.push({ user: messages[i], assistant, userIdx: i });
        if (assistant) i++;
      }
    }

    const lastPair = pairs[pairs.length - 1];
    const priorPairs = pairs.slice(0, -1);

    return (
      <div className="conversation-layout">
        <div className="thread-header">
          <div>
            <p className="thread-eyebrow">Conversation</p>
            <p className="thread-hint">
              {messages.length} message{messages.length !== 1 ? "s" : ""} · context remembered
            </p>
          </div>
          <button type="button" onClick={startNewChat} className="new-chat-btn">
            <MessageSquarePlus size={15} />
            New chat
          </button>
        </div>

        <div ref={threadRef} className="conversation-current">
          {loading && !lastPair?.assistant && lastPair?.user && (
            <div className="answer-card answer-card--loading answer-card--inline">
              <div className="answer-loading-inner">
                <Loader2 size={28} className="answer-spinner animate-spin" />
                <p className="answer-loading-title">Generating your answer</p>
                <p className="answer-loading-quote" key={quoteIdx}>
                  {LOADING_QUOTES[quoteIdx]}
                </p>
                <p className="answer-loading-q">&ldquo;{lastPair.user.content}&rdquo;</p>
              </div>
            </div>
          )}

          {lastPair?.assistant &&
            renderAnswerCard(lastPair.assistant, lastPair.user, true)}
        </div>

        {priorPairs.length > 0 && (
          <div className="chat-history">
            <p className="chat-history-label">Chat history</p>
            <div className="chat-thread chat-thread--compact">
              {priorPairs.flatMap((pair, idx) => {
                const items = [];
                if (pair.user) {
                  items.push(
                    <div key={`u-${idx}`} className="chat-bubble chat-bubble--user">
                      <ReactMarkdown className="chat-prose">{pair.user.content}</ReactMarkdown>
                    </div>
                  );
                }
                if (pair.assistant) {
                  items.push(
                    <div key={`a-${idx}`} className="chat-bubble chat-bubble--assistant">
                      <ReactMarkdown className="chat-prose">{pair.assistant.content}</ReactMarkdown>
                      {pair.assistant.tool_calls && pair.assistant.tool_calls.length > 0 && (
                        <ToolCallCard toolCalls={pair.assistant.tool_calls} />
                      )}
                    </div>
                  );
                }
                return items;
              })}
            </div>
          </div>
        )}
      </div>
    );
  }

  return (
    <div className={`chat-stage ${isLanding ? "chat-stage--landing" : "chat-stage--conversation"}`}>
      {isLanding ? (
        <div className="chat-hero">
          <p className="chat-eyebrow">Ready when you are</p>
          <h1 className="chat-hero-title">{heroTitle}</h1>
          <p className="chat-hero-subtitle">{heroSubtitle}</p>

          <div className="prompt-grid">
            {suggestions.map((item) => (
              <button
                key={item.title}
                type="button"
                className="prompt-card"
                onClick={() => handleSubmit(undefined, item.prompt)}
              >
                <p className="prompt-card-title">{item.title}</p>
                <p className="prompt-card-desc">{item.description}</p>
              </button>
            ))}
          </div>
        </div>
      ) : (
        renderConversation()
      )}

      {floatingInput}
    </div>
  );
}
