"""Ch. 57. Transactional action boundary: intent, preview, commit once, verify, undo."""
from common import EscalationNeeded


# --- listing: ch57 ---
CONTRACT = frozenset({"key", "preview", "precondition", "commit", "receipt",
                      "postcondition", "compensate"})


def execute(intent, authorise, journal):
    """One action with a side effect, through the full loop. Returns its outcome."""
    missing = CONTRACT - intent.keys()
    if missing:                                # 1 INTENT: 'no compensation' must be
        raise ValueError(f"intent lacks {sorted(missing)}")     # a declared decision
    if not authorise(intent):                  # 2 AUTHORIZE: policy, not the model
        raise PermissionError("not authorised")
    journal.append(("preview", intent["preview"]()))    # 3 the exact diff and amount
    if not intent["precondition"]():           # checked now, not at planning time
        raise EscalationNeeded("the precondition no longer holds")
    journal.append(("intent", intent["key"]))  # 4 COMMIT: the key is saved first
    for _ in range(2):
        try:
            intent["commit"](intent["key"])    # the same key: at most one effect
            break
        except TimeoutError:                   # in doubt: read the receipt first
            if intent["receipt"](intent["key"]):
                break                          # it did happen: do not send it again
        except Exception as err:
            journal.append(("aborted", intent["key"], str(err)))
            raise
    else:
        raise EscalationNeeded("in doubt: two timeouts and no receipt")
    if intent["postcondition"]():              # 5 VERIFY: the business fact, not '200'
        journal.append(("committed", intent["key"]))
        return "committed"
    try:
        intent["compensate"]()                 # 6 COMPENSATE: not a rollback, a remedy
    except Exception as err:
        journal.append(("compensation_failed", intent["key"], str(err)))
        raise EscalationNeeded(f"compensation failed for '{intent['key']}': {err}")
    journal.append(("compensated", intent["key"]))
    return "compensated"
# --- end ---


def demo():
    bank = {"balance": 500, "paid": {}, "timeouts": 1}

    def pay(key):
        if key not in bank["paid"]:            # the bank deduplicates on the key
            bank["paid"][key] = 120
            bank["balance"] -= 120
        if bank["timeouts"]:
            bank["timeouts"] -= 1
            raise TimeoutError("no response after 30 s")    # the money has left

    intent = {"key": "inv-7:pay", "preview": lambda: "pay 120 EUR to ACME for invoice 7",
              "precondition": lambda: bank["balance"] >= 120, "commit": pay,
              "receipt": lambda key: key in bank["paid"],
              "postcondition": lambda: bank["paid"].get("inv-7:pay") == 120,
              "compensate": lambda: bank.update(balance=bank["balance"] + 120)}
    journal = []
    outcome = execute(intent, lambda i: True, journal)
    lines = [f"{outcome} after a timeout; balance {bank['balance']} (charged once)",
             f"journal: {journal}"]
    try:
        execute({**intent, "key": "inv-8:pay", "precondition": lambda: False},
                lambda i: True, journal)
    except EscalationNeeded as stop:
        lines.append(f"stale plan: {stop}; nothing was sent")
    try:
        execute({"key": "x", "commit": pay}, lambda i: True, journal)
    except ValueError as error:
        lines.append(str(error))
    return lines
