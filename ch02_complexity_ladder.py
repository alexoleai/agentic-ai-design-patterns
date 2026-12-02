"""Ch. 2. Complexity Ladder: climb one rung at a time and stop where the eval passes."""
from common import EscalationNeeded


# --- listing: ch02 ---
RUNGS = ("single call", "workflow", "agent", "multi-agent")


def lowest_rung(candidates, eval_cases, threshold=0.9):
    """candidates: {rung: solve(input) -> output}. Returns (rung, scores so far)."""
    if not eval_cases:                         # no eval, no reason to climb
        raise ValueError("no eval cases: nothing can justify a rung")
    scores = {}
    for rung in RUNGS:                         # always bottom-up
        if rung not in candidates:
            continue
        solve = candidates[rung]
        passed = sum(solve(given) == expected for given, expected in eval_cases)
        scores[rung] = passed / len(eval_cases)        # the ceiling of this rung
        if scores[rung] >= threshold:
            return rung, scores                # stop: higher rungs are never run
    raise EscalationNeeded(f"no rung reaches {threshold:.0%}: {scores}")
# --- end ---


def demo():
    cases = [("2+2", "4"), ("3*3", "9"), ("10/4", "2.5"), ("2**10", "1024")]
    ran = []

    def single_call(expr):
        ran.append("single call")
        return {"2+2": "4", "3*3": "9"}.get(expr, "?")

    def workflow(expr):
        ran.append("workflow")
        return {"2+2": "4", "3*3": "9", "10/4": "2.5", "2**10": "1024"}[expr]

    def agent(expr):
        ran.append("agent")
        return "never needed"

    rung, scores = lowest_rung({"single call": single_call, "workflow": workflow,
                                "agent": agent}, cases)
    return [f"chosen rung: {rung}", f"scores     : {scores}",
            f"agent rung evaluated: {'agent' in ran}"]
