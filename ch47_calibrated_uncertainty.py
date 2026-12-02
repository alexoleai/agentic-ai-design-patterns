"""Ch. 47. Calibrated uncertainty: confidence from behaviour, and a real 'I don't know'."""
from types import MappingProxyType


# --- listing: ch47 ---
THRESHOLD = MappingProxyType({"text": 0.70, "action": 0.90})    # stricter for actions


def confidence(verified=None, agreement=None, stated=None, calibrate=None):
    """Signals in descending order of reliability. A raw self-report is never used."""
    if verified is not None:                   # 1. a test or a source confirmed it
        return 0.99 if verified else 0.01
    if agreement is not None:                  # 2. share of N samples that agree
        return agreement
    if stated is not None and calibrate is not None:
        return calibrate(stated)               # 3. verbalised, only after calibration
    return 0.0


def answer_or_abstain(answer, score, kind, known=(), to_check=()):
    """Abstention is a first-class outcome with content, not an apology."""
    if score >= THRESHOLD[kind]:
        return {"answer": answer, "confidence": score}
    return {"answer": None, "abstained": True, "confidence": score, "escalate": True,
            "known": list(known), "to_check": list(to_check)}


def calibration_error(outcomes, bins=5):
    """ECE over [(confidence, was_correct)]: the gap between stated and actual."""
    error = 0.0
    for b in range(bins):
        group = [(c, ok) for c, ok in outcomes if min(int(c * bins), bins - 1) == b]
        if group:
            stated = sum(c for c, _ in group) / len(group)
            actual = sum(ok for _, ok in group) / len(group)
            error += len(group) / len(outcomes) * abs(stated - actual)
    return error
# --- end ---


def demo():
    sourced = answer_or_abstain("14 days", confidence(verified=True), "text")
    unsure = answer_or_abstain("refund it", confidence(agreement=0.6), "action",
                               known=["order 7 is paid"], to_check=["was it delivered?"])
    lines = [f"confirmed by a source : {sourced}",
             f"3 of 5 samples agree  : {unsure}",
             f"'I am 95% sure', raw  : confidence {confidence(stated=0.95)}"]
    boastful = [(0.95, ok) for ok in [True] * 6 + [False] * 4]
    honest = [(0.6, ok) for ok in [True] * 6 + [False] * 4]
    lines.append(f"calibration error: says 95%, right 60% -> "
                 f"{calibration_error(boastful):.2f}; says 60%, right 60% -> "
                 f"{calibration_error(honest):.2f}")
    return lines
