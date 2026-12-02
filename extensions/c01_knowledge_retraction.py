"""C1. Knowledge retraction: invalidate derived artifacts via provenance and tombstones."""


# --- listing: c01 ---
def add_artifact(store, aid, parents, text, tenant):
    """Store a derived artifact and record derivation edges from its parents."""
    if any(p in store["tombstones"] or not store["nodes"][p]["valid"] for p in parents):
        raise ValueError(f"cannot derive '{aid}' from invalid or tombstoned parent")
    store["nodes"][aid] = {"text": text, "tenant": tenant, "valid": True,
                           "parents": tuple(parents)}
    for parent in parents:
        store["edges"].setdefault(parent, set()).add(aid)


def retract(store, root_id):
    """Mark root_id and every transitive dependent invalid; tombstone all of them."""
    queue, affected = [root_id], []
    while queue:
        node_id = queue.pop(0)
        if node_id in store["tombstones"]:
            continue
        store["tombstones"].add(node_id)
        if node_id in store["nodes"]:
            store["nodes"][node_id]["valid"] = False
            affected.append(node_id)
        queue.extend(sorted(store["edges"].get(node_id, ())))
    return affected


def restore_checkpoint(store, snapshot):
    """Restore saved entries only if they were never tombstoned after the checkpoint."""
    restored = []
    for aid, entry in snapshot.items():
        if aid in store["tombstones"]:
            continue
        if any(p in store["tombstones"] for p in entry["parents"]):
            continue
        store["nodes"][aid] = dict(entry)
        restored.append(aid)
    return restored


def query(store, tenant, aid):
    """Return artifact text only when valid, untombstoned, and within tenant scope."""
    entry = store["nodes"].get(aid)
    if not entry or aid in store["tombstones"] or not entry["valid"]:
        return None
    if entry["tenant"] != tenant:
        raise PermissionError(f"cross-tenant read denied for '{aid}'")
    return entry["text"]
# --- end ---


def demo():
    store = {"nodes": {}, "edges": {}, "tombstones": set()}
    add_artifact(store, "rca@1", (), "Root cause: cache TTL misconfigured", "acme")
    add_artifact(store, "summary@1", ("rca@1",), "Summary: increase cache TTL", "acme")
    add_artifact(store, "runbook@1", ("summary@1",), "Action: set TTL=300s", "acme")
    add_artifact(store, "unrelated@1", (), "Billing check passed", "acme")
    checkpoint = {k: dict(v) for k, v in store["nodes"].items()}
    invalidated = retract(store, "rca@1")
    restored = restore_checkpoint(store, checkpoint)
    return [
        f"invalidated : {invalidated}",
        f"runbook now : {query(store, 'acme', 'runbook@1')}",
        f"unrelated   : {query(store, 'acme', 'unrelated@1')}",
        f"checkpoint  : restored only {restored} (tombstones blocked stale claims)",
    ]
