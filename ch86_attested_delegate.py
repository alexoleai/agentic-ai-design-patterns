"""Ch. 86. Outcome-attested delegate selection: route on what was observed, per skill."""


# --- listing: ch86 ---
def attest(ledger, delegate, version, skill, succeeded, cost):
    """An externally observed outcome, keyed by delegate x version x skill."""
    ledger.setdefault((delegate, version, skill), []).append((bool(succeeded), cost))


def select(ledger, candidates, skill, fallback, min_evidence=5):
    """candidates: [(delegate, version, self_claimed_quality)]. The claim is stored
    and shown apart; it never enters the choice. A new version starts from zero."""
    rated = []
    for delegate, version, _claim in candidates:
        outcomes = ledger.get((delegate, version, skill), [])      # this skill only:
        if len(outcomes) < min_evidence:                           # no borrowing
            continue                           # sparse evidence is not zero risk
        wins = sum(ok for ok, _ in outcomes)
        rate = (wins + 1) / (len(outcomes) + 2)                    # calibrated estimate
        cost = sum(c for _, c in outcomes) / len(outcomes)
        rated.append((rate, -cost, delegate, version))
    if not rated:
        return fallback, "zero evidence: neutral fallback"
    rate, _, delegate, version = max(rated)
    return f"{delegate}@{version}", f"attested success {rate:.0%} on '{skill}'"
# --- end ---


def demo():
    ledger = {}
    for n in range(10):
        attest(ledger, "quiet-co", "v3", "translate-legal", succeeded=n != 0, cost=2.0)
        attest(ledger, "loud-co", "v1", "translate-legal", succeeded=n % 2 == 0, cost=1.0)
        attest(ledger, "loud-co", "v1", "summarise", succeeded=True, cost=1.0)
    candidates = [("quiet-co", "v3", 0.7), ("loud-co", "v1", 0.99)]
    lines = [f"legal translation: {select(ledger, candidates, 'translate-legal', 'in-house')}",
             f"summaries        : {select(ledger, candidates, 'summarise', 'in-house')}",
             "loud-co's perfect summaries bought it nothing on legal translation"]
    upgraded = [("quiet-co", "v4", 0.7), ("loud-co", "v2", 0.99)]
    lines.append(f"after both upgraded: {select(ledger, upgraded, 'translate-legal', 'in-house')}")
    return lines
