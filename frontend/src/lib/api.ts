const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export interface User {
  key: string;
  display_name: string;
  role: string;
  account_id: string;
}

export interface ToolCall {
  tool: string;
  arguments?: Record<string, unknown>;
  result?: Record<string, unknown>;
}

export interface PendingAction {
  action_id: string;
  preview: Record<string, unknown>;
  requires_confirmation?: boolean;
}

export interface ChatResponse {
  reply: string;
  tool_calls: ToolCall[];
  pending_action?: PendingAction | null;
}

export async function fetchUsers(): Promise<User[]> {
  const res = await fetch(`${API}/api/users`);
  return res.json();
}

export async function sendChat(
  messages: { role: string; content: string }[],
  userKey: string,
): Promise<ChatResponse> {
  const res = await fetch(`${API}/api/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ messages, user_key: userKey }),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function confirmAction(
  actionId: string,
  confirmed: boolean,
  userKey: string,
): Promise<Record<string, unknown>> {
  const res = await fetch(`${API}/api/actions/confirm`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ action_id: actionId, confirmed, user_key: userKey }),
  });
  return res.json();
}

export async function fetchOpsIssues(userKey = "ops") {
  const res = await fetch(`${API}/api/ops/issues?user_key=${userKey}`);
  return res.json();
}
