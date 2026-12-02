"""Ch. 70. Priced allocation: scarce capacity goes to who gains most, at second price."""


# --- listing: ch70 ---
def bid(measured=None, declared=None, calibration=1.0):
    """Prefer a number the runtime owns (verifier pass rate x value, deadline slack).
    A declared bid is the model's self-report: rectify it, never take it raw."""
    return measured if measured is not None else declared * calibration


def clear(slots, bids, budgets):
    """Uniform second price, enforced in code: the winners pay the best losing bid.
    The model's only move is its bid; it never sees the other bids."""
    capped = {agent: min(amount, budgets[agent]) for agent, amount in bids.items()}
    ranked = sorted(capped, key=lambda agent: (-capped[agent], agent))
    winners = ranked[:slots]
    price = capped[ranked[slots]] if len(ranked) > slots else 0.0   # no contention:
    for agent in winners:                                           # free and instant
        budgets[agent] -= price
    return winners, price                      # publish it: it rises before queues do
# --- end ---


def demo():
    budgets = {"incident-fix": 50.0, "nightly-report": 50.0, "typo-bot": 50.0}
    bids = {"incident-fix": bid(measured=30.0),
            "nightly-report": bid(measured=6.0),
            "typo-bot": bid(declared=40.0, calibration=0.1)}    # loud, rarely right
    winners, price = clear(1, bids, budgets)
    lines = [f"1 slot, 3 bidders: {winners} wins and pays {price} (its own bid was 30.0)",
             f"budgets after: {budgets}",
             f"raw self-report would have won: typo-bot at {bid(declared=40.0)}"]
    winners, price = clear(3, bids, dict(budgets))
    lines.append(f"3 slots, 3 bidders: everyone runs, price {price}")
    return lines
