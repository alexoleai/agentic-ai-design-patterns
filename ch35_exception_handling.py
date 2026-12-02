"""Ch. 35. Exception handling and recovery: classify, back off, fall back, say so."""
import random

from common import EscalationNeeded


# --- listing: ch35 ---
class Transient(Exception):
    """Worth retrying: a timeout, a 503, a rate limit."""


class Permanent(Exception):
    """Retrying is pointless: a 404, a malformed request."""


class PolicyRefusal(Exception):
    """Not an obstacle to work around: a decision to escalate."""


def resilient(primary, fallback, wait, rng, trace, retries=3, base=0.5):
    """Returns {"result", "degraded"}: a gap is always stated, never papered over."""
    for attempt in range(retries + 1):         # the recovery budget is finite
        try:
            return {"result": primary(), "degraded": None}
        except PolicyRefusal as refusal:
            raise EscalationNeeded(f"policy refusal: {refusal}") from refusal
        except Permanent as error:
            trace.append(f"permanent: {error}")
            break
        except Transient as error:
            if attempt == retries:
                trace.append(f"gave up after {retries} retries: {error}")
                break
            delay = base * 2 ** attempt * (1 + rng.random())   # backoff plus jitter
            trace.append(f"transient: {error}; retry in {delay:.2f}s")
            wait(delay)                        # injected: tests never sleep
    if fallback is None:
        return {"result": None, "degraded": "could not verify: the check was skipped"}
    trace.append("fallback used")              # the substitution is marked, not silent
    return {"result": fallback(), "degraded": "answered from the fallback source"}
# --- end ---


def demo():
    def flaky(outcomes):
        queue = iter(outcomes)

        def call():
            outcome = next(queue)
            if isinstance(outcome, Exception):
                raise outcome
            return outcome
        return call

    slept, trace = [], []
    args = dict(wait=slept.append, rng=random.Random(7), trace=trace)
    first = resilient(flaky([Transient("503"), Transient("503"), "rate = 4.2%"]), None, **args)
    lines = [f"{first}; slept {[round(s, 2) for s in slept]}"]
    second = resilient(flaky([Permanent("404 no such report")]),
                       lambda: "rate = 4.1% (yesterday's cache)", **args)
    lines.append(f"{second}")
    third = resilient(flaky([Permanent("404")]), None, **args)
    lines.append(f"{third}")
    try:
        resilient(flaky([PolicyRefusal("export of customer data")]), lambda: "x", **args)
    except EscalationNeeded as stop:
        lines.append(f"escalated, fallback not tried: {stop}")
    lines.append(f"trace: {trace}")
    return lines
