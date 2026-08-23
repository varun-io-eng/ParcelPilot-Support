const SUPPORT_KEYWORDS =
  /\b(order|cancel|cancellation|credit|ticket|sla|policy|shipment|pickup|delay|fee|account|refund|escalat|status|northstar|lumen|ord-|tkt-|acc-)\b/i;

export const INVALID_PROMPT_MESSAGE =
  "**Summary** — I didn't quite understand that question.\n\n" +
  "Please try a clear support question, for example:\n" +
  '- "Can Northstar cancel ORD-1001 without a fee?"\n' +
  '- "Is my account eligible for a delivery delay credit?"\n' +
  '- "What\'s the status of order ORD-1002?"';

export const OFFLINE_FALLBACK_MESSAGE =
  "**Summary** — I'm having trouble reaching support services right now.\n\n" +
  "Please try your question again in a moment. If it continues, check that the backend is running on port 8000.";

export function isMeaningfulPrompt(text: string): boolean {
  const q = text.trim();
  if (q.length < 6) return false;

  if (/\b(ORD|TKT|ACC)-[\w-]+/i.test(q)) return true;

  const alpha = q.replace(/[^a-zA-Z]/g, "");
  if (alpha.length < 4) return false;

  const words = q.split(/\s+/).filter(Boolean);

  if (words.length === 1 && q.length >= 8) {
    const vowels = (alpha.match(/[aeiouAEIOU]/g) || []).length;
    if (vowels / alpha.length < 0.22) return false;
  }

  const gibberishWords = words.filter((w) => {
    const a = w.replace(/[^a-zA-Z]/g, "");
    return a.length >= 5 && !/[aeiouAEIOU]/.test(a);
  });
  if (gibberishWords.length === words.length) return false;

  if (q.length < 12 && words.length < 2 && !SUPPORT_KEYWORDS.test(q)) return false;

  if (/(.)\1{4,}/.test(q)) return false;

  if (words.length >= 2) return true;
  if (SUPPORT_KEYWORDS.test(q)) return true;

  return q.length >= 20;
}
