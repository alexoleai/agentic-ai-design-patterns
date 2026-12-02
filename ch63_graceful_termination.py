"""Ch. 63. Graceful termination window: snapshot, report, release; then the kill."""
from common import FakeClock


# --- listing: ch63 ---
STATUSES = frozenset({"ok", "partial", "budget_exhausted", "refused", "needs_human",
                      "killed"})               # closed; the prose goes to stderr


def terminate(agent, parent, leases, clock, grace):
    """After TERM: finish or roll back the current step, then in this order
    snapshot -> report -> release. When the window closes the runtime kills."""
    def report():
        status = agent["status"]()
        if status not in STATUSES:
            raise ValueError(f"'{status}' is not an exit status")
        parent["status"] = status

    deadline = clock() + grace
    phases = (("finish the atomic step", agent["finish_step"]),   # never a new one
              ("snapshot", lambda: parent.update(snapshot=agent["snapshot"]())),
              ("report", report),              # the snapshot exists even if unheard
              ("release", leases.clear))       # last: no half-written artifact is taken
    for name, phase in phases:
        if clock() >= deadline:                # phase 3: KILL; the last snapshot stays
            parent["status"] = "killed"
            leases.clear()                     # reclaimed by the runtime (ch. 83)
            return f"killed before '{name}'"
        phase()
        if name in ("report", "release") and clock() > deadline:
            parent["status"] = "killed"
            leases.clear()
            return f"killed during '{name}'"
    return parent["status"]


def child_window(parent_window, margin=0.6):
    """Windows shrink down the tree, so a parent can still collect its children."""
    return parent_window * margin
# --- end ---


def _agent(clock, step_takes, snapshot_takes):
    def finish_step():
        clock.advance(step_takes)

    def snapshot():
        clock.advance(snapshot_takes)
        return {"done": ["chapters 1-3"], "remaining": ["chapter 4"]}

    return {"finish_step": finish_step, "snapshot": snapshot, "status": lambda: "partial"}


def demo():
    lines = []
    for label, step_takes, snapshot_takes in (("in time ", 5, 2), ("slow snapshot", 5, 30),
                                              ("stuck step", 40, 2)):
        clock, parent, leases = FakeClock(), {}, ["lease: report.md"]
        outcome = terminate(_agent(clock, step_takes, snapshot_takes), parent, leases,
                            clock, grace=30)
        lines.append(f"{label}: {outcome}; parent has snapshot: {'snapshot' in parent}; "
                     f"leases held: {len(leases)}")
    windows = [60.0]
    for _ in range(3):
        windows.append(child_window(windows[-1]))
    lines.append(f"windows by depth: {[round(w, 1) for w in windows]}")
    return lines
