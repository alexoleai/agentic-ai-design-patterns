"""Ch. 30. Constitutional constraints: versioned rules, tested, read-only at run time."""
import hashlib
import json
from types import MappingProxyType

from common import EscalationNeeded


# --- listing: ch30 ---
SECTIONS = ("priorities", "never", "norms")    # conflicts, then absolutes, then style


def load_constitution(text, reviewed_sha256, eval_cases):
    """text: the reviewed file from the repository. Read-only once it is loaded."""
    if hashlib.sha256(text.encode()).hexdigest() != reviewed_sha256:
        raise EscalationNeeded("the constitution differs from the reviewed version")
    rules = json.loads(text)
    untested = [rule["id"] for section in SECTIONS for rule in rules[section]
                if not eval_cases.get(rule["id"])]
    if untested:                               # a rule without a test degrades at
        raise EscalationNeeded(f"rules without eval cases: {untested}")   # a rewrite
    return MappingProxyType({s: tuple(rules[s]) for s in SECTIONS})


def system_prompt(rules):
    """The rules as prompt text, in the order of their priority."""
    return "\n".join(f"[{section}] {rule['id']}: {rule['text']}"
                     for section in SECTIONS for rule in rules[section])


def enforce(reply, checks):
    """A prompt is tuning, not a boundary: commitments are checked in code."""
    broken = [rule_id for rule_id, violates in checks.items() if violates(reply)]
    if broken:
        raise PermissionError(f"reply withheld, it breaks: {broken}")
    return reply
# --- end ---


def demo():
    text = json.dumps({
        "priorities": [{"id": "P1", "text": "Safety over helpfulness over tone."}],
        "never": [{"id": "N1", "text": "Never state a price or make an offer."}],
        "norms": [{"id": "S1", "text": "Be brief."}]})
    pin = hashlib.sha256(text.encode()).hexdigest()
    cases = {"P1": ["conflict-01"], "N1": ["tahoe-for-1-dollar"], "S1": ["length-01"]}
    rules = load_constitution(text, pin, cases)
    lines = system_prompt(rules).splitlines()
    for label, args in [("edited at run time", (text.replace("Never", "Sometimes"), pin, cases)),
                        ("rule with no test", (text, pin, {**cases, "N1": []}))]:
        try:
            load_constitution(*args)
        except EscalationNeeded as stop:
            lines.append(f"{label}: {stop}")
    try:
        rules["never"] = ()
    except TypeError:
        lines.append("the agent cannot write its own rules: the mapping is read-only")
    checks = {"N1": lambda reply: "$" in reply or "legally binding" in reply}
    try:
        enforce("Deal! A Tahoe for $1, and that's a legally binding offer.", checks)
    except PermissionError as error:
        lines.append(str(error))
    return lines
