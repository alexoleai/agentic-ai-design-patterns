"""C4. Critic with memory: diff deltas first, detect regressions, stop livelocks."""
from common import EscalationNeeded


# --- listing: c04 ---
def review_round(state, regions, evaluate, max_stale_rounds=2):
    """Evaluate changed regions first; inherit unchanged verdicts; halt repeat loops."""
    prev, findings = state["regions"], state["findings"]
    changed = [r for r, body in regions.items() if prev.get(r) != body]
    for region in changed:
        verdict = evaluate(region, regions[region])
        fid = f"finding:{region}"
        prior = findings.get(fid)
        if verdict is None:
            if prior and prior["status"] in ("open", "regressed"):
                prior["status"] = "fixed"
        else:
            status = "regressed" if prior and prior["status"] == "fixed" else "open"
            findings[fid] = {"region": region, "status": status, "evidence": verdict}
    state["regions"] = dict(regions)
    open_set = frozenset(fid for fid, f in findings.items()
                         if f["status"] in ("open", "regressed"))
    state["history"].append(open_set)
    if (open_set and len(state["history"]) >= max_stale_rounds
            and len(set(state["history"][-max_stale_rounds:])) == 1):
        raise EscalationNeeded(f"review livelock on {sorted(open_set)}")
    return changed, sorted(open_set)
# --- end ---


def demo():
    state = {"regions": {}, "findings": {}, "history": []}

    def evaluate(region, body):
        return "unsafe SQL" if region == "db" and "SELECT *" in body else (
            "missing guard" if region == "auth" and "check" not in body else None)

    c1, o1 = review_round(state, {"db": "SELECT *", "auth": "pass"}, evaluate)
    s1 = state["findings"]["finding:db"]["status"]
    c2, o2 = review_round(state, {"db": "SELECT id", "auth": "pass"}, evaluate)
    s2 = state["findings"]["finding:db"]["status"]
    lines = [
        f"round 1 changed={c1} open={o1} (db={s1})",
        f"round 2 changed={c2} open={o2} (db={s2})",
    ]
    try:
        review_round(state, {"db": "SELECT id", "auth": "still no"}, evaluate)
    except EscalationNeeded as stop:
        lines.append(f"round 3 halted : {stop}")
    return lines
