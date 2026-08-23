import type { ToolCall } from "@/lib/api";

export interface ActionCard {
  title: string;
  body: string;
  icon: "summary" | "policy" | "data" | "recommend" | "action";
}

export interface ParsedAnswer {
  summary: string;
  category: string;
  headline: string;
  confidence: number;
  confidenceLabel: string;
  actionCards: ActionCard[];
  sourcePills: string[];
}

function stripMarkdown(text: string): string {
  return text
    .replace(/\*\*(.*?)\*\*/g, "$1")
    .replace(/\*(.*?)\*/g, "$1")
    .replace(/`(.*?)`/g, "$1")
    .replace(/^#+\s*/gm, "")
    .trim();
}

function extractBullets(markdown: string): string[] {
  return markdown
    .split("\n")
    .map((l) => l.trim())
    .filter((l) => /^[-*•]/.test(l) || /^\d+\./.test(l))
    .map((l) => stripMarkdown(l.replace(/^[-*•\d.]+\s*/, "")))
    .filter(Boolean);
}

function extractParagraphs(markdown: string): string[] {
  return markdown
    .split(/\n\n+/)
    .map((p) => stripMarkdown(p.replace(/^[-*•\d.]+\s*/gm, "").trim()))
    .filter((p) => p.length > 20);
}

function toolLabel(tc: ToolCall): string {
  const r = tc.result as Record<string, unknown> | undefined;
  if (tc.tool === "search_documents") {
    const n = Array.isArray(r?.results) ? (r.results as unknown[]).length : 0;
    return `Policy search · ${n} source${n === 1 ? "" : "s"}`;
  }
  if (tc.tool === "lookup_structured_data") {
    const entity = String(r?.entity || "data");
    return `Data lookup · ${entity.replace(/_/g, " ")}`;
  }
  if (tc.tool === "prepare_action") return "Action prepared";
  if (tc.tool === "confirm_action") return "Action confirmed";
  return tc.tool.replace(/_/g, " ");
}

export function parseAnswer(
  markdown: string,
  question: string,
  toolCalls: ToolCall[] = [],
): ParsedAnswer {
  const paragraphs = extractParagraphs(markdown);
  const bullets = extractBullets(markdown);
  const summary = paragraphs[0] || stripMarkdown(markdown).slice(0, 280);
  const confidence = Math.min(96, 72 + toolCalls.length * 7 + (bullets.length > 0 ? 5 : 0));
  const confidenceLabel =
    confidence >= 90 ? "High confidence" : confidence >= 80 ? "Solid answer" : "Preliminary";

  const actionCards: ActionCard[] = [
    {
      title: "Summary",
      body: summary.slice(0, 220) + (summary.length > 220 ? "…" : ""),
      icon: "summary",
    },
  ];

  if (bullets[0]) {
    actionCards.push({
      title: "Key finding",
      body: bullets[0],
      icon: "policy",
    });
  }

  const docTools = toolCalls.filter((t) => t.tool === "search_documents");
  if (docTools.length > 0) {
    const r = docTools[0].result as { results?: { doc_id?: string }[] } | undefined;
    const docs = (r?.results || []).slice(0, 2).map((d) => d.doc_id?.replace(/_/g, " ") || "Policy doc");
    actionCards.push({
      title: "Policy basis",
      body: docs.length ? docs.join(" · ") : "Matched support policies & agreements",
      icon: "data",
    });
  } else if (paragraphs[1]) {
    actionCards.push({
      title: "Details",
      body: paragraphs[1].slice(0, 180) + (paragraphs[1].length > 180 ? "…" : ""),
      icon: "data",
    });
  }

  const recommend = bullets[bullets.length - 1] || paragraphs[paragraphs.length - 1] || summary;
  actionCards.push({
    title: "Recommendation",
    body: recommend.slice(0, 200) + (recommend.length > 200 ? "…" : ""),
    icon: "recommend",
  });

  const actionTool = toolCalls.find((t) => t.tool === "prepare_action");
  actionCards.push({
    title: "Next step",
    body: actionTool
      ? "An action is staged — review and confirm below."
      : bullets[1] || "No account changes required.",
    icon: "action",
  });

  const sourcePills = toolCalls.length
    ? toolCalls.map(toolLabel)
    : ["Document search", "Account data", "Policy engine"];

  return {
    summary,
    category: toolCalls.some((t) => t.tool === "search_documents") ? "Policy + Data" : "Support query",
    headline: question.length > 80 ? `${question.slice(0, 77)}…` : question,
    confidence,
    confidenceLabel,
    actionCards: actionCards.slice(0, 5),
    sourcePills,
  };
}
