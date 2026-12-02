"""Ch. 34. Goal setting and progress monitoring: acceptance by criteria, not by word."""


# --- listing: ch34 ---
def monitor(goal, history, claims_done=False, stall_after=3):
    """Run every K steps by code or a cheap separate call, never by the agent itself.
    goal: {"criteria": {name: check() -> bool}, "tasks": {name: status}}, kept in a
    file or a database so that it survives compaction and a human can read it."""
    met = {name: bool(check()) for name, check in goal["criteria"].items()}
    history.append(sum(met.values()))
    open_criteria = [name for name, ok in met.items() if not ok]
    if not open_criteria:
        return "accepted", []
    if claims_done:                            # 'done' is a claim, not an acceptance
        return "rejected", open_criteria
    recent = history[-stall_after:]
    if len(recent) == stall_after and len(set(recent)) == 1:
        return "stalled", open_criteria        # replan or escalate (ch. 26)
    return "in progress", open_criteria
# --- end ---


def demo():
    files = {"report.md": "## A\n[1]\n## B\n[2]\n", "tests": "2 failed"}
    goal = {"tasks": {"write A": "done", "write B": "done", "write C": "todo"},
            "criteria": {
                "sections A-C present": lambda: all(f"## {s}" in files["report.md"]
                                                    for s in "ABC"),
                "test suite is green": lambda: files["tests"] == "0 failed"}}
    history = []
    lines = [f"step 5 : {monitor(goal, history)}",
             f"step 10: {monitor(goal, history, claims_done=True)}  <- the agent said 'done'",
             f"step 15: {monitor(goal, history)}"]
    files["report.md"] += "## C\n[3]\n"
    files["tests"] = "0 failed"
    lines.append(f"step 20: {monitor(goal, history)}")
    return lines
