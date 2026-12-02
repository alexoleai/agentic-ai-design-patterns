"""Ch. 60. Driving a GUI: read by screen, write by API with approval, perceive by vote."""
from collections import Counter
from types import MappingProxyType

from common import EscalationNeeded


# --- listing: ch60 ---
FREE = frozenset({"read", "navigate", "scroll"})
RECOVERY = MappingProxyType({                  # the six failure modes of production
    "selector drift": "re-locate by accessibility role and label",
    "screenshot ambiguity": "cross-check against the DOM",
    "session expired": "sign in again and restart the step",
    "modal intercept": "handle the modal, then repeat the step",
    "rate limit": "back off and retry (ch. 35)",
    "irreversible submit": "stop: official API plus a human (ch. 57)"})


def perceive(channels, text_filter):
    """channels: {"dom", "screenshot", "a11y"} -> what each says the page shows.
    No single source is reliable: two of three must agree."""
    counted = Counter(channels.values()).most_common(1)
    state, votes = counted[0] if counted else (None, 0)
    if votes < 2:
        raise EscalationNeeded(f"perception channels disagree: {channels}")
    finding = text_filter(state)               # the page itself can carry an injection
    if finding:
        raise PermissionError(f"page content rejected: {finding}")
    return state


def act(action, screen, api, approve):
    """Read through the screen; write only through an API, with approval."""
    if action["kind"] in FREE:
        return screen(action)                  # reading and navigation are free
    if api is None:                            # a click on 'submit' is not a contract
        raise EscalationNeeded(f"no API for '{action['what']}': not done by screen")
    if not approve(action):
        raise PermissionError(f"not approved: {action['what']}")
    return api(action)                         # typed, logged, with a postcondition
# --- end ---


def demo():
    def clean(text):
        return "hidden instruction" if "ignore previous" in text.lower() else None

    seen = {"dom": "cart: 2 items", "screenshot": "cart: 2 items", "a11y": "cart: 3 items"}
    lines = [f"page state: {perceive(seen, clean)}"
             " (the stale accessibility tree was outvoted)"]
    try:
        perceive({"dom": "a", "screenshot": "b", "a11y": "c"}, clean)
    except EscalationNeeded:
        lines.append("three different readings: stop and escalate")
    look = {"kind": "read", "what": "order total"}
    lines.append(f"read : {act(look, lambda a: '48.50 EUR', None, None)}")
    buy = {"kind": "irreversible", "what": "place order for 48.50 EUR"}
    try:
        act(buy, lambda a: "clicked", None, lambda a: True)
    except EscalationNeeded as stop:
        lines.append(f"write: {stop}")
    lines.append(f"write: {act(buy, None, lambda a: 'order #9 created via API', lambda a: True)}")
    lines.append(f"on selector drift: {RECOVERY['selector drift']}")
    return lines
