"""Ch. 78. Desired-state reconciliation: a bounded controller with one owner per field."""
from common import EscalationNeeded, FakeClock


# --- listing: ch78 ---
def reconcile(desired, observe, correct, clock, owners, mandate, cooldown=30,
              max_corrections=5):
    """One tick of the control loop. desired: {"field", "value", "tolerance"}.
    mandate: {"owner", "expires", "cancelled", "corrections", "last"}."""
    if owners.get(desired["field"]) != mandate["owner"]:
        raise PermissionError(f"'{desired['field']}' has another owner: do not fight")
    if mandate["cancelled"] or clock() >= mandate["expires"]:
        return "mandate ended: stop reconciling; the resource stays as it is"
    observed = observe()                       # desired and observed are kept apart
    gap = desired["value"] - observed["value"]
    if abs(gap) <= desired["tolerance"]:       # hysteresis: ignore noise in the band
        return "in target"
    if clock() - mandate["last"] < cooldown:
        return "cooling down"                  # the last correction is still landing
    if mandate["corrections"] >= max_corrections:
        raise EscalationNeeded(f"{desired['field']} does not converge: infeasible or "
                               "contested; a human decides")
    mandate["corrections"] += 1
    mandate["last"] = clock()
    correct(gap, observed["version"])          # refused by the system if stale
    return f"corrected by {gap:+d} at version {observed['version']}"
# --- end ---


def demo():
    clock = FakeClock(100)
    cluster = {"value": 3, "version": 7}
    owners = {"replicas": "agent:loadtest-keeper"}
    mandate = {"owner": "agent:loadtest-keeper", "expires": 400, "cancelled": False,
               "corrections": 0, "last": -999}
    desired = {"field": "replicas", "value": 3, "tolerance": 0}

    def correct(gap, version):
        if version != cluster["version"]:
            raise RuntimeError("stale write")
        cluster["value"] += gap
        cluster["version"] += 1

    def tick():
        return reconcile(desired, lambda: dict(cluster), correct, clock, owners, mandate)

    lines = [f"t=100: {tick()}"]
    cluster["value"] = 2                       # a replica dies during the load test
    lines.append(f"t=100: {tick()}")
    cluster["value"] = 2                       # and another, right away
    clock.advance(10)
    lines.append(f"t=110: {tick()}")
    clock.advance(30)
    lines.append(f"t=140: {tick()}")
    clock.advance(300)
    cluster["value"] = 1
    lines.append(f"t=440: {tick()}")
    try:
        reconcile(desired, lambda: dict(cluster), correct, clock,
                  {"replicas": "hpa-controller"}, mandate)
    except PermissionError as error:
        lines.append(str(error))
    return lines
