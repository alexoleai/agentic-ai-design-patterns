"""Ch. 77. Record-replay and fork: replay touches nothing; a fork is a new, named run."""
from collections import deque

from common import EscalationNeeded


# --- listing: ch77 ---
def recording(run_id, live):
    """Wraps the gateway: every model output and tool result is stored as returned.
    A pinned model version alone does not give the same output twice."""
    run = {"run": run_id, "mode": "live", "events": []}

    def io(kind, request):
        response = live(kind, request)
        run["events"].append((kind, request, response))
        return response
    return run, io


def playback(agent, run, upto=None, then=None):
    """Exact playback of a recorded run. An unrecorded call stops the replay, or
    goes to `then`, an explicitly permitted simulation: never to production."""
    queue = deque(run["events"][:upto])

    def io(kind, request):
        if queue and queue[0][:2] == (kind, request):
            return queue.popleft()[2]
        if then is None or queue:
            raise EscalationNeeded(f"replay diverged at {kind} {request!r}: stopped")
        return then(kind, request)
    return agent(io)


def fork(run, run_id, at, diff):
    """An isolated fork: a new identity, an explicit diff, the history untouched."""
    return {"run": run_id, "mode": "isolated fork", "parent": run["run"], "at": at,
            "diff": diff, "events": list(run["events"][:at])}
# --- end ---


def demo():
    effects = []

    def production(kind, request):
        if kind == "model":
            return "retry the charge" if "timeout" in request else "charge the card"
        effects.append(request)
        return "timeout" if len(effects) == 1 else "charged"

    def agent(io):
        plan = io("model", "order 7 is unpaid")
        first = io("tool", "charge card 7")
        plan = io("model", f"the charge returned: {first}")
        return f"{plan} -> {io('tool', 'charge card 7')}"

    run, io = recording("run-41", production)
    lines = [f"live    : {agent(io)}; effects in production: {len(effects)}"]
    lines.append(f"playback: {playback(agent, run)}; effects in production: {len(effects)}")
    branch = fork(run, "run-41-fork-1", at=3, diff="after a timeout, check the receipt first")

    def careful(io):
        io("model", "order 7 is unpaid")
        first = io("tool", "charge card 7")
        io("model", f"the charge returned: {first}")
        return f"check first -> {io('tool', 'get receipt 7')}"

    def simulation(kind, request):
        return "receipt found: already charged"

    lines.append(f"fork {branch['run']}: {playback(careful, branch, then=simulation)}; "
                 f"effects in production: {len(effects)}")
    try:
        playback(careful, run)
    except EscalationNeeded as stop:
        lines.append(f"without a permitted simulation: {stop}")
    return lines
