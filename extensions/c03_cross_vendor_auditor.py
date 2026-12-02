"""C3. Cross-vendor auditor: route verification to a calibrated, distinct lineage."""
from common import EscalationNeeded


# --- listing: c03 ---
def audit(generator_family, candidate, auditors, records):
    """Select a calibrated auditor from a different training lineage; log families."""
    pool = [a for a in auditors if a["family"] != generator_family and a["calibrated"]]
    if not pool:
        raise EscalationNeeded(
            f"no calibrated cross-family auditor for {generator_family}")
    chosen = pool[0]
    verdict = chosen["check"](candidate)
    records.append({"generator_family": generator_family,
                    "critic_family": chosen["family"], "passed": verdict is None})
    return chosen["family"], verdict


def stratified_false_accept_rate(labelled_records):
    """Compare false-accept rates for same-family versus cross-family critics."""
    buckets = {"same_family": [0, 0], "cross_family": [0, 0]}
    for rec in labelled_records:
        if rec["is_good"]:
            continue
        key = ("same_family" if rec["generator_family"] == rec["critic_family"]
               else "cross_family")
        buckets[key][1] += 1
        if rec["passed"]:
            buckets[key][0] += 1
    return {k: (round(bad_pass / total, 2) if total else None)
            for k, (bad_pass, total) in buckets.items()}
# --- end ---


def demo():
    auditors = [
        {"family": "lineage_alpha", "calibrated": True, "check": lambda c: None},
        {"family": "lineage_beta", "calibrated": False, "check": lambda c: None},
        {"family": "lineage_gamma", "calibrated": True,
         "check": lambda c: "missing test" if "assert" not in c else None},
    ]
    records = []
    critic_fam, verdict = audit("lineage_alpha", "def f(): return 1", auditors, records)
    labelled = [
        {"generator_family": "lineage_alpha", "critic_family": "lineage_alpha",
         "is_good": False, "passed": True},
        {"generator_family": "lineage_alpha", "critic_family": "lineage_alpha",
         "is_good": False, "passed": True},
        {"generator_family": "lineage_alpha", "critic_family": "lineage_gamma",
         "is_good": False, "passed": False},
        {"generator_family": "lineage_alpha", "critic_family": "lineage_gamma",
         "is_good": False, "passed": False},
    ]
    rates = stratified_false_accept_rate(labelled)
    return [
        f"selected critic : {critic_fam} (skipped uncalibrated lineage_beta)",
        f"audit verdict   : {verdict}",
        f"false-accept FAR: {rates}",
    ]
