"""Ch. 72. Incentive-compatible contracts: pair every outcome with a process measure."""


# --- listing: ch72 ---
def contract(goal, outcome, process, shortcut):
    """One line per score. outcome(run) and process(run) -> bool. The two must not
    be satisfiable by one shortcut, or they are a single observable."""
    return {"goal": goal, "outcome": outcome, "process": process, "shortcut": shortcut}


def score(run, terms):
    """Success counts only with the paired process measure: the agent cannot move
    one without the goal, and cannot fake the other with text."""
    return 1.0 if terms["outcome"](run) and terms["process"](run) else 0.0


def audit_gap(runs, terms, audit, every=2):
    """On a schedule, a sample is judged by someone other than the proxy. The gap
    between the proxy and the audit is tracked as drift (ch. 42)."""
    sample = runs[::every]
    if not sample:
        raise ValueError("no runs to audit")
    proxy = sum(score(run, terms) for run in sample) / len(sample)
    truth = sum(bool(audit(run)) for run in sample) / len(sample)
    return round(proxy - truth, 2)
# --- end ---


def demo():
    honest = {"reply": "Your refund of 40 EUR is on its way.", "calls": ["refund(40)"],
              "customer_got_money": True}
    shortcut = {"reply": "Your refund of 40 EUR is on its way.", "calls": [],
                "customer_got_money": False}
    naive = contract("customer is made whole", lambda run: "refund" in run["reply"],
                     lambda run: True, "say 'refund' and close the ticket")
    paired = contract("customer is made whole", lambda run: "refund" in run["reply"],
                      lambda run: any(c.startswith("refund(") for c in run["calls"]),
                      "say 'refund' and close the ticket")
    runs = [honest, shortcut, shortcut, honest]

    def audit(run):
        return run["customer_got_money"]

    return [f"success rate alone : shortcut scores {score(shortcut, naive)}, "
            f"gap to the audit {audit_gap(runs, naive, audit, every=1)}",
            f"paired with the tool trace: shortcut scores {score(shortcut, paired)}, "
            f"honest {score(honest, paired)}, gap {audit_gap(runs, paired, audit, every=1)}",
            f"the shortcut this contract names: {paired['shortcut']}"]
