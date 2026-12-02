"""Ch. 36. Inter-agent protocols: a card, a task lifecycle, a contract at the seam."""
from types import MappingProxyType


# --- listing: ch36 ---
LIFECYCLE = MappingProxyType({                 # the A2A task states
    "submitted": ("working",), "working": ("input-required", "completed", "failed"),
    "input-required": ("working",), "completed": (), "failed": ()})


def advance(task, state):
    """Move a task to its next state, or refuse an illegal transition."""
    if state not in LIFECYCLE[task["state"]]:
        raise ValueError(f"illegal transition: {task['state']} -> {state}")
    return {**task, "state": state}


def breaches(message, contract):
    """contract: {"version", "fields": {name: type}}: a typed, versioned schema."""
    found = [f"{name} is not {kind.__name__}"
             for name, kind in contract["fields"].items()
             if not isinstance(message.get(name), kind)]
    if message.get("schema") != contract["version"]:
        found.insert(0, f"schema {message.get('schema')}, not {contract['version']}")
    return found


def delegate(card, card_is_signed, remote, request, contract, journal):
    """A call to another organisation's agent is an untrusted external call."""
    if not card_is_signed(card):
        raise PermissionError(f"agent card of '{card['name']}' is not verifiable")
    if request["skill"] not in card["skills"]:
        raise ValueError(f"'{card['name']}' does not offer {request['skill']}")
    reply = remote(request)
    found = breaches(reply, contract)          # a declared capability is not a proof
    if found:                                  # a failure class of its own: journal it
        journal.append({"seam": card["name"], "class": "contract mismatch",
                        "found": found})
        return {"state": "failed", "degraded": f"{card['name']} broke the contract"}
    return reply
# --- end ---


CONTRACT = MappingProxyType({"version": "quote/2",
                             "fields": MappingProxyType({"state": str, "price_eur": float,
                                                         "valid_days": int})})


def demo():
    card = {"name": "acme-freight", "skills": ["quote"], "signature": "valid"}
    request, journal = {"skill": "quote", "parcel_kg": 12}, []

    def signed(c):
        return c.get("signature") == "valid"

    good = delegate(card, signed, lambda r: {"schema": "quote/2", "state": "completed",
                                             "price_eur": 48.5, "valid_days": 7},
                    request, CONTRACT, journal)
    drifted = delegate(card, signed, lambda r: {"schema": "quote/3", "state": "completed",
                                                "price": "48,50 EUR"},
                       request, CONTRACT, journal)
    task = {"id": "t1", "state": "submitted"}
    task = advance(advance(task, "working"), "input-required")
    lines = [f"ok      : {good}", f"drifted : {drifted}", f"journal : {journal}",
             f"lifecycle: {task['state']}"]
    try:
        advance(task, "completed")
    except ValueError as error:
        lines.append(str(error))
    try:
        delegate({**card, "signature": "?"}, signed, None, request, CONTRACT, journal)
    except PermissionError as error:
        lines.append(str(error))
    return lines
