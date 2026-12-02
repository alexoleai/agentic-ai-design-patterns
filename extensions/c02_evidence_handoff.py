"""C2. Evidence-carrying handoff: receiver checks existence, entailment, and freshness."""


# --- listing: c02 ---
def accept_handoff(envelope, evidence_store, expected_scope, now, entails):
    """Receiver-side acceptance protocol. A producer's 'verified' flag is ignored."""
    reasons = []
    if envelope.get("scope") != expected_scope:
        reasons.append(f"scope mismatch: got {envelope.get('scope')!r}")
    age = now - envelope["observed_at"]
    if age < 0 or age > envelope["ttl"]:
        reasons.append(f"stale observation: age {age}s exceeds ttl {envelope['ttl']}s")
    resolved = []
    for eid in envelope.get("evidence_ids", ()):
        doc = evidence_store.get(eid)
        if not doc or doc.get("revoked"):
            reasons.append(f"missing or revoked evidence '{eid}'")
        else:
            resolved.append(doc["content"])
    if not resolved:
        reasons.append("no valid evidence artifacts supplied")
    elif not entails(envelope["claim"], resolved):
        reasons.append("evidence does not entail the claim")
    if reasons:
        return "revalidate", reasons
    return "accepted", resolved
# --- end ---


def demo():
    evidence = {
        "metrics-9": {"content": "p99_latency=850ms on db-prod", "revoked": False},
        "old-plan": {"content": "seq_scan on invoices", "revoked": True},
    }

    def entails(claim, docs):
        return any("850ms" in d for d in docs) and "db-prod" in claim

    cases = [
        ("self-certified but missing", {"claim": "index db-prod", "evidence_ids": ["none"],
         "scope": "db-prod", "observed_at": 90, "ttl": 30, "verified": True}, 100),
        ("stale metrics", {"claim": "index db-prod", "evidence_ids": ["metrics-9"],
         "scope": "db-prod", "observed_at": 10, "ttl": 30, "verified": True}, 100),
        ("revoked artifact", {"claim": "index db-prod", "evidence_ids": ["old-plan"],
         "scope": "db-prod", "observed_at": 95, "ttl": 30, "verified": True}, 100),
        ("valid handoff", {"claim": "index db-prod", "evidence_ids": ["metrics-9"],
         "scope": "db-prod", "observed_at": 95, "ttl": 30, "verified": False}, 100),
    ]
    return [f"{label:28s} -> {accept_handoff(env, evidence, 'db-prod', now, entails)[0]}"
            for label, env, now in cases]
