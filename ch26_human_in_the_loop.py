"""Ch. 26. Human-in-the-loop: pause for a human where it counts, and show specifics."""


# --- listing: ch26 ---
def needs_human(action, session, limit):
    """The reason a human must decide, or None. Irreversible actions always ask."""
    if action["kind"] == "irreversible":
        return "irreversible"
    if session["spent"] + action.get("amount", 0) > limit:  # the running total,
        return f"running total would pass {limit}"          # not the single call
    granted = (action["kind"], action["target"]) in session["granted"]
    if action["kind"] == "read" or granted:
        return None
    return "write without a grant for this session"


def act(action, session, ask, journal, run, limit=1000):
    """Run one action; ask a human first when needs_human() gives a reason."""
    reason = needs_human(action, session, limit)
    if reason:
        decision = ask({"reason": reason, **action})    # the exact target and amount
        journal.append({"action": action, "reason": reason, "decision": decision})
        if decision == "deny":
            raise PermissionError(f"a human denied: {action['what']}")
        if decision == "allow for session" and reason.startswith("write"):
            session["granted"].add((action["kind"], action["target"]))  # less fatigue
    session["spent"] += action.get("amount", 0)
    return run(action)
# --- end ---


def demo():
    session, journal, asked = {"spent": 0, "granted": set()}, [], []

    def ask(request):
        asked.append(f"{request['what']} ({request['reason']})")
        return "allow for session" if request["kind"] == "write" else "deny"

    actions = [
        {"kind": "read", "target": "crm", "what": "read account 7"},
        {"kind": "write", "target": "crm", "what": "set tier=gold on account 7"},
        {"kind": "write", "target": "crm", "what": "set tier=gold on account 8"},
        {"kind": "write", "target": "crm", "what": "credit 400 EUR", "amount": 400},
        {"kind": "write", "target": "crm", "what": "credit 400 EUR", "amount": 400},
        {"kind": "write", "target": "crm", "what": "credit 400 EUR", "amount": 400},
        {"kind": "irreversible", "target": "crm", "what": "delete account 7"},
    ]
    lines = []
    for action in actions:
        try:
            act(action, session, ask, journal, run=lambda a: "done")
        except PermissionError as error:
            lines.append(str(error))
    return [f"asked {len(asked)} times for {len(actions)} actions:"] + \
           [f"  {question}" for question in asked] + lines + \
           [f"spent {session['spent']} EUR; {len(journal)} decisions journaled"]
