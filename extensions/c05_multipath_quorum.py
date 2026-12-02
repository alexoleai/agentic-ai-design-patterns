"""C5. Multipath quorum integrity: protect inter-agent seams across failure groups."""
import hashlib
import json
from collections import Counter


# --- listing: c05 ---
def canonical_digest(payload):
    """Canonicalize structured payload and compute SHA-256 digest."""
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def accept_quorum(deliveries):
    """deliveries: [(route_id, failure_group, payload)]. Count failure groups
    so a shared proxy or DNS never masquerades as multiple independent routes."""
    if not deliveries:
        raise ValueError("at least one route delivery is required")
    by_group = {}
    for _, group, payload in deliveries:
        by_group.setdefault(group, set()).add(canonical_digest(payload))
    clean_groups = {g: next(iter(digs)) for g, digs in by_group.items()
                    if len(digs) == 1}
    total_groups = len(by_group)
    if not clean_groups:
        raise PermissionError("quorum failed: every failure group disagreed internally")
    winner_digest, count = Counter(clean_groups.values()).most_common(1)[0]
    if count * 2 <= total_groups:
        raise PermissionError(
            f"no strict group majority: {count}/{total_groups} independent groups")
    for _, group, payload in deliveries:
        if group in clean_groups and canonical_digest(payload) == winner_digest:
            return payload, count, total_groups
# --- end ---


def demo():
    good = {"action": "approve_invoice", "amount": 120}
    tampered = {"action": "approve_invoice", "amount": 9900}
    three_groups = [("r1", "isp-a", good), ("r2", "isp-b", tampered), ("r3", "isp-c", good)]
    accepted, votes, groups = accept_quorum(three_groups)
    shared_proxy = [("s1", "proxy-1", tampered), ("s2", "proxy-1", tampered),
                    ("s3", "isp-b", good)]
    lines = [f"3 independent routes (1 tampered): accepted {accepted} ({votes}/{groups})"]
    try:
        accept_quorum(shared_proxy)
    except PermissionError as err:
        lines.append(f"shared upstream collapsed: {err}")
    return lines
