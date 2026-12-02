"""Ch. 83. Child reaper: every spawned thing is collected, even when its parent is gone."""
from common import EscalationNeeded


# --- listing: ch83 ---
def register(registry, child, parent, slots):
    """Registry first: no spawn without an owner and an artifact slot. Task handles
    (ch. 80) are registered and reaped exactly like child agents."""
    if len(registry) >= slots:                 # demand-driven reap: a leading sign
        raise EscalationNeeded("no free slot: reap before spawning")      # of a leak
    registry[child] = {"parent": parent, "state": "running", "artifact": None}


def reap(registry, alive, subreaper, store, kill, cancel):
    """The periodic pass. A child whose parent is gone is re-parented to the
    subreaper (the harness, ch. 58), which stores and never interprets."""
    for child, entry in list(registry.items()):
        if entry["parent"] not in alive | {subreaper}:
            entry["orphan_of"], entry["parent"] = entry["parent"], subreaper
        if entry["parent"] != subreaper:
            continue                           # a living parent wait()s for its own
        origin = entry.get("orphan_of")        # None for the subreaper's own child
        if entry["state"] == "exited":
            store(child, entry["artifact"], origin)         # the result is kept
        elif entry["state"] == "idle":
            store(child, cancel(child), origin)             # ch. 63, partial result
        elif entry["state"] == "wedged":
            kill(child)                        # not deferrable; the loss is recorded
            store(child, None, origin)
        else:
            continue                           # still running: visible as an orphan
        del registry[child]
    return {child: entry["orphan_of"] for child, entry in registry.items()
            if "orphan_of" in entry}           # for the introspection view
# --- end ---


def demo():
    registry, stored, killed = {}, {}, []
    for child in ("search-1", "search-2", "build-task-7", "summary-3"):
        register(registry, child, "planner", slots=4)
    registry["search-1"].update(state="exited", artifact="12 sources")
    registry["search-2"].update(state="idle")
    registry["build-task-7"].update(state="wedged")
    lines = []
    try:
        register(registry, "search-5", "planner", slots=4)
    except EscalationNeeded as stop:
        lines.append(f"5th spawn: {stop}")
    orphans = reap(registry, alive={"root"}, subreaper="harness",       # the planner died
                   store=lambda child, artifact, parent: stored.update(
                       {child: (artifact, f"orphan of {parent}")}),
                   kill=killed.append, cancel=lambda child: "partial: 4 sources")
    lines += [f"stored: {stored}", f"killed: {killed}",
              f"still running, shown as orphans: {orphans}",
              f"slots in use: {len(registry)} of 4"]
    return lines
