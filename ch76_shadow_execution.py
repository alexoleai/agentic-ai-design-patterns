"""Ch. 76. Shadow execution: the candidate sees live inputs and can change nothing."""
from common import EscalationNeeded


# --- listing: ch76 ---
def shadow(active, candidate, request, execute, budget):
    """Both versions get the same input. Each is called as version(request, act).
    The active one acts for real; the candidate's `act` only writes down a proposal."""
    done = []

    def act(action):
        done.append(action)
        return execute(action)

    result = active(request, act)
    if budget["shadow_calls"] == 0:            # shadow work never starves the live path
        return result, None
    budget["shadow_calls"] -= 1
    proposed = []
    try:
        candidate(request, proposed.append)    # no authority: nothing leaves the box
    except Exception as error:                 # its failures stay in the shadow, too
        proposed = [f"candidate failed: {error!r}"]
    return result, {"request": request, "active": done, "candidate": proposed,
                    "agree": proposed == done}     # decisions compared, not wording


def promotion_gate(comparisons, prohibited, min_samples=50, min_agreement=0.95):
    """Explicit: coverage, quality and no prohibited action. Passing it justifies a
    bounded canary with a rollback route, not a full release."""
    banned = [c for c in comparisons if any(a in prohibited for a in c["candidate"])]
    agreement = sum(c["agree"] for c in comparisons) / max(1, len(comparisons))
    if len(comparisons) < min_samples or banned or agreement < min_agreement:
        raise EscalationNeeded(f"not promoted: {len(comparisons)} samples, agreement "
                               f"{agreement:.0%}, prohibited actions {len(banned)}")
    return "promote to a bounded canary"
# --- end ---


def demo():
    executed = []

    def active(request, act):
        act("refund" if "broken" in request else "reply")
        return "handled by v1"

    def candidate(request, act):
        act("refund+close_account" if "angry" in request else
            "refund" if "broken" in request else "reply")

    requests = ["it arrived broken", "where is my order?", "broken AND I am angry"] * 20
    budget = {"shadow_calls": 55}
    comparisons = []
    for request in requests:
        _, comparison = shadow(active, candidate, request, executed.append, budget)
        if comparison:
            comparisons.append(comparison)
    disagreements = [c for c in comparisons if not c["agree"]]
    lines = [f"{len(requests)} live requests, {len(comparisons)} shadowed (budget), "
             f"{len(executed)} real actions, all by v1",
             f"disagreements: {len(disagreements)}, e.g. {disagreements[0]}"]
    try:
        promotion_gate(comparisons, prohibited={"refund+close_account"})
    except EscalationNeeded as stop:
        lines.append(str(stop))
    return lines
