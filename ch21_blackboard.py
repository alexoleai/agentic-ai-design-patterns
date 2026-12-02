"""Ch. 21. Blackboard: publish the need; agents decide for themselves to contribute."""
from common import EscalationNeeded


# --- listing: ch21 ---
def run_board(request, roster, enough, min_fit=0.6, max_rounds=3):
    """roster() -> {name: agent}: the set of workers may change between rounds."""
    board = {"request": request, "contributions": [], "journal": []}
    for round_no in range(1, max_rounds + 1):  # termination is explicit, not hoped for
        for name, agent in roster().items():
            if any(c["source"] == name for c in board["contributions"]):
                continue                       # has contributed already
            fit = agent["fit"](request)        # the agent judges its own applicability
            if fit < min_fit:                  # a vague 'I think I can help' is noise
                board["journal"].append((round_no, name, "declined", fit))
                continue
            board["journal"].append((round_no, name, "claimed", fit))
            board["contributions"].append({"source": name, "confidence": fit,
                                           "text": agent["work"](request)})
        if enough(board["contributions"]):     # 'enough to synthesise', stated up front
            return board
    raise EscalationNeeded(f"not enough contributions after {max_rounds} rounds")
# --- end ---


def demo():
    def agent(fit, text):
        return {"fit": lambda request: fit, "work": lambda request: text}

    rosters = iter([{"sql": agent(0.9, "revenue fell 8% in March"),
                     "poet": agent(0.2, "o revenue, where art thou")},
                    {"sql": agent(0.9, "revenue fell 8% in March"),
                     "poet": agent(0.2, "o revenue, where art thou"),
                     "crm": agent(0.8, "two enterprise accounts churned in March")}])
    board = run_board("Why did Q1 revenue fall?", lambda: next(rosters),
                      enough=lambda contributions: len(contributions) >= 2)
    lines = [f"{c['source']} ({c['confidence']}): {c['text']}" for c in board["contributions"]]
    lines.append(f"journal: {board['journal']}")
    try:
        run_board("Why?", lambda: {"poet": agent(0.2, "…")}, enough=bool, max_rounds=2)
    except EscalationNeeded as stop:
        lines.append(str(stop))
    return lines
