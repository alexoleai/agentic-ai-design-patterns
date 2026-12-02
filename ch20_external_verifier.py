"""Ch. 20. External verifier: the most executable check wins; critics are calibrated."""
from common import EscalationNeeded


# --- listing: ch20 ---
FORMAL, EXECUTABLE, PROCEDURAL, LLM_CRITIC = 0, 1, 2, 3  # descending reliability


def verify(candidate, checks):
    """checks: [(level, name, check)]; check(candidate) -> None or a diagnosis."""
    if not checks:
        raise ValueError("at least one check is required")
    best = min(level for level, _, _ in checks)        # always climb to the most
    problems = []                                      # formal level available
    for level, name, check in checks:
        diagnosis = check(candidate) if level == best else None
        if diagnosis:
            problems.append(f"{name}: {diagnosis}")    # concrete, for the generator
    return problems


def calibrate(critic, labelled, max_false_accepts=0.1, max_false_rejects=0.2):
    """labelled: [(candidate, is_good)]. A critic enters the loop only after this."""
    good = [c for c, is_good in labelled if is_good]
    bad = [c for c, is_good in labelled if not is_good]
    if not good or not bad:                    # one class alone measures nothing
        raise ValueError("calibration needs labelled good and bad examples")
    false_accepts = sum(critic(c) is None for c in bad) / len(bad)
    false_rejects = sum(critic(c) is not None for c in good) / len(good)
    if false_accepts > max_false_accepts or false_rejects > max_false_rejects:
        raise EscalationNeeded(f"critic not fit to judge: accepts {false_accepts:.0%} "
                               f"of bad, rejects {false_rejects:.0%} of good")
    return false_accepts, false_rejects
# --- end ---

SPECIALISED = PROCEDURAL                           # backward-compatible alias


def demo():
    def unit_test(code):
        scope = {}
        exec(code, scope)
        got = scope["mean"]([1, 2, 6])
        return None if got == 3 else f"mean([1, 2, 6]) expected 3, got {got}"

    def polite_critic(code):                   # an LLM opinion: likes tidy code
        return None if "def " in code else "does not look like a function"

    checks = [(LLM_CRITIC, "critic", polite_critic), (EXECUTABLE, "unit test", unit_test)]
    wrong = "def mean(xs): return sum(xs) // 2"
    lines = [f"verdict : {verify(wrong, checks)} (the critic alone would have passed it)"]
    labelled = [("def mean(xs): return sum(xs) / len(xs)", True), (wrong, False),
                ("def mean(xs): return 0", False), ("mean = None", False)]
    try:
        calibrate(polite_critic, labelled)
    except EscalationNeeded as stop:
        lines.append(f"critic  : {stop}")
    lines.append(f"unit test as judge: false accepts and rejects = "
                 f"{calibrate(unit_test_safe(unit_test), labelled)}")
    return lines


def unit_test_safe(check):
    def run(code):
        try:
            return check(code)
        except Exception as error:
            return f"crashed: {error!r}"
    return run
