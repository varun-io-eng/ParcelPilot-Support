import re

SUPPORT_KEYWORDS = re.compile(
    r"\b(order|cancel|cancellation|credit|ticket|sla|policy|shipment|pickup|delay|fee|"
    r"account|refund|escalat|status|northstar|lumen|ord-|tkt-|acc-)\b",
    re.IGNORECASE,
)

INVALID_PROMPT_MESSAGE = (
    "**Summary** — I didn't quite understand that question.\n\n"
    "Please try a clear support question, for example:\n"
    "- \"Can Northstar cancel ORD-1001 without a fee?\"\n"
    "- \"Is my account eligible for a delivery delay credit?\"\n"
    "- \"What's the status of order ORD-1002?\""
)


def is_meaningful_prompt(text: str) -> bool:
    q = text.strip()
    if len(q) < 6:
        return False

    if re.search(r"\b(ORD|TKT|ACC)-[\w-]+", q, re.IGNORECASE):
        return True

    alpha = re.sub(r"[^a-zA-Z]", "", q)
    if len(alpha) < 4:
        return False

    words = [w for w in q.split() if w]

    if len(words) == 1 and len(q) >= 8:
        vowels = len(re.findall(r"[aeiouAEIOU]", alpha))
        if vowels / len(alpha) < 0.22:
            return False

    gibberish_words = [
        w
        for w in words
        if len(re.sub(r"[^a-zA-Z]", "", w)) >= 5 and not re.search(r"[aeiouAEIOU]", w, re.IGNORECASE)
    ]
    if gibberish_words and len(gibberish_words) == len(words):
        return False

    if len(q) < 12 and len(words) < 2 and not SUPPORT_KEYWORDS.search(q):
        return False

    if re.search(r"(.)\1{4,}", q):
        return False

    if len(words) >= 2:
        return True
    if SUPPORT_KEYWORDS.search(q):
        return True

    return len(q) >= 20
