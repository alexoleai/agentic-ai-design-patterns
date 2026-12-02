"""Ch. 68. Result and diagnostics apart: an envelope a program can consume safely."""
from ch63_graceful_termination import STATUSES
from common import EscalationNeeded


# --- listing: ch68 ---
def envelope(status, result, diagnostics=(), **qualifiers):
    """stdout and stderr for agents. What is needed to interpret the value (sources,
    validity, scope) travels with it; logs and reasoning go to diagnostics."""
    if status not in STATUSES:                 # the closed vocabulary of ch. 63
        raise ValueError(f"'{status}' is not an exit status")
    return {"status": status, "result": result, "qualifiers": qualifiers,
            "diagnostics": list(diagnostics)}


def consume(reply, accept=("ok",)):
    """A consumer is status-aware: it reads the result only on a status it accepts,
    and it never parses the diagnostics."""
    if reply["status"] not in accept:
        raise EscalationNeeded(f"status '{reply['status']}' is not accepted here")
    return reply["result"], reply["qualifiers"]


def pipeline(stages, value, log):
    """Fail the chain on a failed stage and name it; never improvise its result."""
    for name, stage in stages:
        reply = stage(value)
        log += [f"{name}: {line}" for line in reply["diagnostics"]]
        try:
            value, _ = consume(reply)
        except EscalationNeeded as stop:
            raise EscalationNeeded(f"stage '{name}': {stop}") from stop
    return value
# --- end ---


def demo():
    def extract(text):
        return envelope("ok", {"amount_eur": 1250.0}, ["tried 2 parsers", "took 3.1 s"],
                        source="invoice-7.pdf p. 2", valid_until="2026-12-31")

    def convert(amount):
        return envelope("partial", None, ["ERROR: no rate for today, the cached one is "
                                          "9 days old", "I would guess about 31,000 CZK"])

    def book(amount):
        return envelope("ok", "booked")

    value, qualifiers = consume(extract("…"))
    lines = [f"result: {value}; travels with it: {qualifiers}"]
    log = []
    try:
        pipeline([("extract", extract), ("convert", convert), ("book", book)], "…", log)
    except EscalationNeeded as stop:
        lines.append(str(stop))
    lines.append(f"'book' never saw the guess; it is in the log only: {log[-1]}")
    try:
        envelope("mostly fine", 1)
    except ValueError as error:
        lines.append(str(error))
    return lines
