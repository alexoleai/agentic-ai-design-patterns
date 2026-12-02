"""Ch. 85. Validity-scoped cache: similarity proposes, a deterministic check decides."""


# --- listing: ch85 ---
SCOPE = ("tenant", "resource", "versions")     # must match exactly for a reuse


def put(cache, key, result, scope, valid_until, effect_free):
    """scope: {tenant, resource, versions, [auth_context], [cache_scope]}."""
    if not effect_free:
        raise ValueError("a write or an approval is never cached or replayed")
    if valid_until < 0:
        raise ValueError("valid_until must be non-negative")
    entry = {**scope, "versions": dict(scope["versions"]),
             "auth_context": scope.get("auth_context", "default"),
             "cache_scope": scope.get("cache_scope", "private")}
    cache.append({"key": key, "result": result, "valid_until": valid_until,
                  "tombstone": False, **entry})


def get(cache, query, similar, scope, now, stats):
    """Two stages. stats counts candidate hits and accepted hits separately."""
    auth = scope.get("auth_context", "default")
    for entry in cache:
        if entry["tombstone"] or not similar(query, entry["key"]):
            continue
        stats["candidates"] += 1               # similarity is not validity
        in_scope = all(entry[field] == scope[field] for field in SCOPE)
        auth_ok = (entry["cache_scope"] == "public" or entry["auth_context"] == auth)
        if in_scope and auth_ok and now <= entry["valid_until"]:
            stats["accepted"] += 1
            return entry["result"]
    return None                                # recompute, then store with its envelope


def invalidate(cache, resource, versions):
    """On a source, tool or policy change: tombstone now, do not wait for a TTL."""
    stale = [entry for entry in cache if entry["resource"] == resource
             and entry["versions"] != versions and not entry["tombstone"]]
    for entry in stale:
        entry["tombstone"] = True
    return len(stale)
# --- end ---


def demo():
    def similar(query, key):
        return set(query.lower().split()) & set(key.lower().split()) >= {"revenue", "q3"}

    v1 = {"source": "ledger@41", "tool": "sql@v3", "policy": "p@7"}
    acme = {"tenant": "acme", "resource": "ledger", "versions": v1}
    cache, stats = [], {"candidates": 0, "accepted": 0}
    put(cache, "total revenue in Q3", "4.2M EUR", acme, valid_until=100, effect_free=True)
    v2 = {**v1, "source": "ledger@42"}
    asks = [("same tenant, same versions", acme, 50),
            ("another tenant", {**acme, "tenant": "globex"}, 50),
            ("after the interval", acme, 101)]
    lines = [f"{label:26}: {get(cache, 'Q3 revenue please', similar, scope, now, stats)}"
             for label, scope, now in asks]
    lines.append(f"the ledger is restated    : {invalidate(cache, 'ledger', v2)} entry "
                 "tombstoned at once")
    fresh = {**acme, "versions": v2}
    lines.append(f"{'first ask after that':26}: "
                 f"{get(cache, 'Q3 revenue please', similar, fresh, 50, stats)}")
    put(cache, "total revenue in Q3", "4.1M EUR", fresh, valid_until=100, effect_free=True)
    lines.append(f"{'recomputed, asked again':26}: "
                 f"{get(cache, 'Q3 revenue please', similar, fresh, 50, stats)}")
    lines.append(f"stats: {stats}")
    try:
        put(cache, "refund order 7", "refunded", acme, 100, effect_free=False)
    except ValueError as error:
        lines.append(str(error))
    return lines
