"""Ch. 71. Commons governance: a shared limit with an owner, quotas and a retry tax."""


# --- listing: ch71 ---
class Throttled(Exception):
    """The pool refused a draw; the message says why and what to do."""


def new_pool(name, owner, capacity, quotas, reserve):
    """Every shared, depletable limit is named and owned. Quotas come from measured
    capacity and are published; the exhaustion policy is written before it is needed."""
    return {"name": name, "owner": owner, "left": capacity, "quotas": quotas,
            "reserve": reserve, "used": dict.fromkeys(quotas, 0), "ledger": []}


def draw(pool, tenant, units, retry=0, service="batch"):
    """Attribute every draw, and price the behaviour that costs the others."""
    cost = units * 2 ** retry                  # the retry tax: priced, not banned
    if retry > 2:
        raise Throttled("third retry: wait in the shared backoff bucket (ch. 67)")
    if pool["used"][tenant] + cost > pool["quotas"][tenant]:
        raise Throttled(f"{tenant} is over its quota of {pool['quotas'][tenant]}")
    floor = 0 if service == "interactive" else pool["reserve"]
    if pool["left"] - cost < floor:            # the policy: protect interactive traffic
        raise Throttled(f"pool '{pool['name']}' is reserved for interactive traffic")
    pool["left"] -= cost
    pool["used"][tenant] += cost
    pool["ledger"].append((tenant, service, retry, cost))   # you cannot tax what you
    return cost                                             # cannot attribute
# --- end ---


def demo():
    pool = new_pool("llm-endpoint requests/min", "platform team", capacity=100,
                    quotas={"search-team": 60, "billing-team": 60}, reserve=20)
    lines = []

    def attempt(label, *args, **kwargs):
        try:
            lines.append(f"{label}: charged {draw(pool, *args, **kwargs)}")
        except Throttled as refusal:
            lines.append(f"{label}: {refusal}")

    attempt("search, first try x10", "search-team", 10)
    attempt("search, 1st retry x10", "search-team", 10, retry=1)
    attempt("search, 2nd retry x10", "search-team", 10, retry=2)
    attempt("billing, batch x50", "billing-team", 50)
    attempt("search, 3rd retry x1", "search-team", 1, retry=3)
    attempt("search, batch x10", "search-team", 10)
    attempt("billing, interactive x10", "billing-team", 10, service="interactive")
    lines.append(f"pool health for the owners: left {pool['left']}, used {pool['used']}")
    return lines
