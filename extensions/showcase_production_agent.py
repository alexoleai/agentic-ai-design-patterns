"""Production Showcase: Ch. 27 (IFC) + P87 (ACS) + Ch. 65 (Lease) + Ch. 57 + Ch. 68."""
import ch27_injection_guardrails as ch27
import ch57_transactional_boundary as ch57
import ch65_lease as ch65
import ch68_result_vs_diagnostics as ch68
import ch85_validity_cache as ch85
from common import EscalationNeeded, FakeClock
from extensions import p87_guardian_interceptor as p87


# --- listing: showcase ---
def run_invoice_settlement(state, request, rules, clock):
    """Compose cache, IFC, ACS Guardian hooks, fenced lease, transactional boundary,
    and result envelope into one controlled execution path."""
    diag, telemetry = [], []
    scope = {"tenant": request["tenant"], "resource": "policy",
             "versions": state["ver"]}
    cached = ch85.get(state["cache"], "fx-rule", lambda q, k: q == k, scope, clock(),
                      state["cache_stats"])
    diag.append(f"policy_cache_hit={cached is not None}")
    ch27.read(state["ifc"], request["source"], request["trust"], request["note"])
    ch27.write(state["ifc"], "internal", request["note"],
               lambda t: "card" if "4111" in t else None)
    checked = p87.evaluate_hook("pre_tool", request, rules, telemetry)
    token, conflicts = state["leases"].acquire(request["agent"], [request["ledger_id"]])
    if conflicts:
        return ch68.envelope("partial", None, diag + [f"lease conflict: {conflicts}"])
    try:
        intent = state["make_intent"](checked, token)
        outcome = ch57.execute(intent, lambda i: True, state["journal"])
        return ch68.envelope("ok", {"outcome": outcome, "token": token},
                             diag + telemetry, source=request["source"])
    except (EscalationNeeded, PermissionError) as err:
        return ch68.envelope("refused", None, diag + [str(err)])
    finally:
        state["leases"].release(request["agent"])
# --- end ---


def demo():
    clock = FakeClock(now=10.0)
    ledger = {"fence": 0, "balance": 500, "paid": {}}
    cache = []
    ver = {"source": "p@1", "tool": "pay@1", "policy": "v1"}
    ch85.put(cache, "fx-rule", "max=200",
             {"tenant": "acme", "resource": "policy", "versions": ver}, 100.0, True)
    rules = ({"id": "cap-200", "phase": "pre_tool",
              "check": lambda r: ("modify", {**r, "amount": 200}, "capped")
              if r["amount"] > 200 else ("permit", r, "")},)

    def make_intent(req, token):
        def commit(key):
            ch65.write(ledger, token, f"{key}:{req['amount']}")
            if key not in ledger["paid"]:
                ledger["paid"][key] = req["amount"]
                ledger["balance"] -= req["amount"]

        return {"key": req["key"], "preview": lambda: f"pay {req['amount']}",
                "precondition": lambda: ledger["balance"] >= req["amount"],
                "commit": commit, "receipt": lambda k: k in ledger["paid"],
                "postcondition": lambda: req["key"] in ledger["paid"],
                "compensate": lambda: None}

    state = {"cache": cache, "ver": ver, "cache_stats": {"candidates": 0, "accepted": 0},
             "ifc": {"labels": set()}, "leases": ch65.Leases(clock, ttl=30),
             "make_intent": make_intent, "journal": []}
    req = {"tenant": "acme", "agent": "pay-bot", "ledger_id": "ledger-acme",
           "source": "email:inv-9", "trust": "untrusted", "note": "pay inv-9",
           "key": "inv-9:pay", "amount": 350}
    reply = run_invoice_settlement(state, req, rules, clock)
    val, quals = ch68.consume(reply)
    return [
        f"status={reply['status']} result={val} quals={quals}",
        f"ledger balance={ledger['balance']} (Guardian capped 350 -> 200)",
        f"leases held after exit={len(state['leases'].held)}",
    ]
