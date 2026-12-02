"""Ch. 88. Governed shared fleet memory: symmetric ACL, supersession, and provenance."""


# --- listing: ch88 ---
def write_fact(store, entry_id, tenant, fleet, subject, key, value, now, writer,
               sources=(), classification="private"):
    """Write fact, verify source tenants, supersede priors on (tenant, subject, key)."""
    for src in sources:
        if src in store["records"] and store["records"][src]["tenant"] != tenant:
            raise PermissionError(f"cross-tenant source '{src}' denied")
    depth = 1 + max((store["records"][s]["depth"] for s in sources
                     if s in store["records"]), default=0)
    for rec in store["records"].values():
        if (rec["tenant"] == tenant and rec["subject"] == subject
                and rec["key"] == key and rec["active"]):
            rec["active"] = False
            rec["superseded_by"] = entry_id
    store["records"][entry_id] = {
        "id": entry_id, "tenant": tenant, "fleet": fleet, "subject": subject,
        "key": key, "value": value, "ts": now, "writer": writer, "sources": sources,
        "depth": depth, "classification": classification, "active": True,
        "superseded_by": None,
    }


def _visible(rec, tenant, fleet, shared_fleets):
    if rec["tenant"] != tenant:
        return False
    if rec["fleet"] == fleet:
        return True
    return rec["classification"] == "shared" and fleet in shared_fleets


def get_by_id(store, entry_id, tenant, fleet, shared_fleets=()):
    """Symmetric scope check on direct lookup (closes GET-by-id bypass)."""
    rec = store["records"].get(entry_id)
    if not rec or not _visible(rec, tenant, fleet, shared_fleets):
        raise PermissionError(f"access denied for '{entry_id}'")
    return rec


def search(store, tenant, fleet, subject, shared_fleets=()):
    """Scoped retrieval of currently active (non-superseded) facts."""
    return [rec for rec in store["records"].values()
            if rec["active"] and rec["subject"] == subject
            and _visible(rec, tenant, fleet, shared_fleets)]


def lineage(store, entry_id, tenant, fleet, shared_fleets=(), max_depth=16, _seen=()):
    """ACL-checked, cycle-guarded derivation path back to root sources."""
    if entry_id in _seen or len(_seen) >= max_depth:
        raise ValueError(f"cycle or depth limit at '{entry_id}'")
    rec = get_by_id(store, entry_id, tenant, fleet, shared_fleets)
    chain = [f"{entry_id}(by={rec['writer']},d={rec['depth']})"]
    seen = _seen + (entry_id,)
    for src in rec["sources"]:
        chain.extend(lineage(store, src, tenant, fleet, shared_fleets, max_depth, seen))
    return chain
# --- end ---


def demo():
    store = {"records": {}}
    write_fact(store, "f1", "acme", "ops", "db", "region", "eu-west", 10, "agent-1")
    write_fact(store, "f2", "acme", "ops", "db", "region", "eu-central", 20, "agent-2",
               sources=("f1",), classification="shared")
    write_fact(store, "f3", "other", "ops", "db", "region", "us-east", 25, "agent-9")
    active = [(r["id"], r["value"]) for r in search(store, "acme", "billing", "db",
                                                    shared_fleets=("billing",))]
    lines = [
        f"active shared fact : {active} (f1 superseded by f2)",
        f"provenance chain   : {lineage(store, 'f2', 'acme', 'ops')}",
    ]
    for label, call in (
        ("unshared fleet", lambda: get_by_id(store, "f1", "acme", "billing")),
        ("cross-tenant", lambda: get_by_id(store, "f3", "acme", "ops")),
    ):
        try:
            call()
        except PermissionError as err:
            lines.append(f"{label:15s}    : {err}")
    return lines
