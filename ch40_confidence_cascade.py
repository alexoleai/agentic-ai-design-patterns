"""Ch. 40. Confidence cascade: try the cheap tier, keep the answer only if it checks."""
from common import EscalationNeeded


# --- listing: ch40 ---
def cascade(tiers, doubt, request, trace):
    """tiers: [(name, llm)], cheapest first. doubt(answer) -> None or the reason:
    a validator, a test or sample agreement; a calibrated judge as a last resort."""
    for name, llm in tiers:
        answer = llm("Answer:", request)
        reason = doubt(answer)                 # decided after the attempt, by quality
        trace.append({"tier": name, "accepted": reason is None, "doubt": reason})
        if reason is None:
            return answer, name
    raise EscalationNeeded("every tier was unsure: to a human, not the best of the bad")


def kept_at(trace, tier):
    """Share of requests answered at this tier. Its drift is an early warning."""
    answered = [entry for entry in trace if entry["accepted"]]
    if not answered:
        return 0.0
    return sum(entry["tier"] == tier for entry in answered) / len(answered)
# --- end ---


def demo():
    def is_iso_date(answer):
        parts = answer.split("-")
        ok = len(parts) == 3 and all(p.isdigit() for p in parts) and len(parts[0]) == 4
        return None if ok else f"'{answer}' is not an ISO date"

    small = {"When is the invoice due?": "2026-12-01", "And the renewal?": "next spring"}
    large = {"And the renewal?": "2027-03-15", "And the audit?": "it depends"}
    tiers = [("S", lambda i, q: small.get(q, "soon")),
             ("L", lambda i, q: large.get(q, "unknown"))]
    trace, lines = [], []
    for question in small:
        answer, tier = cascade(tiers, is_iso_date, question, trace)
        lines.append(f"{question} -> {answer} (tier {tier})")
    try:
        cascade(tiers, is_iso_date, "And the audit?", trace)
    except EscalationNeeded as stop:
        lines.append(f"And the audit? -> {stop}")
    lines.append(f"kept at tier S: {kept_at(trace, 'S'):.0%}; trace: "
                 f"{[(e['tier'], e['accepted']) for e in trace]}")
    return lines
