"""Ch. 66. Wait-for detection: find the cycle in code; the repair must change something."""
from collections import Counter


# --- listing: ch66 ---
def find_cycle(waits):
    """waits: {agent: [agents it waits for]}, kept by the runtime. A deterministic
    search on the hot path, never a model call."""
    cleared = set()                            # agents proven to be on no cycle

    def visit(agent, path):
        if agent in path:
            return path[path.index(agent):]
        if agent in cleared:
            return None
        for other in waits.get(agent, ()):
            cycle = visit(other, path + [agent])
            if cycle:
                return cycle
        cleared.add(agent)                     # each agent is expanded once
        return None
    for start in sorted(waits):
        cycle = visit(start, [])
        if cycle:
            return cycle                       # a deadlock: it costs time
    return None


def find_livelock(handoffs, revisits=3):
    """handoffs: [(task, holder)]. The same task back at the same holder again and
    again is a livelock: nobody waits, everybody works, tokens burn."""
    if not handoffs:
        return None
    (task, holder), count = Counter(handoffs).most_common(1)[0]
    return (task, holder) if count >= revisits else None


def pick_victim(cycle, cost_of_restart):
    """Resolution is where judgment belongs. Unwind the victim through ch. 57 and
    ch. 63; a plain retry of the same operation turns a deadlock into a livelock."""
    return min(cycle, key=cost_of_restart)
# --- end ---


def demo():
    waits = {"coder": ["reviewer"], "reviewer": ["tester"], "tester": ["coder"],
             "writer": ["coder"]}
    cycle = find_cycle(waits)
    costs = {"coder": 9000, "reviewer": 1200, "tester": 4000}
    victim = pick_victim(cycle, costs.get)
    lines = [f"deadlock: {' -> '.join(cycle + cycle[:1])}",
             f"victim: {victim} (cheapest to restart); 'writer' was waiting, not in the cycle"]
    waits.pop(victim)
    lines.append(f"after unwinding {victim}: cycle = {find_cycle(waits)}")
    handoffs = [("ticket-9", "triage"), ("ticket-9", "billing"), ("ticket-9", "triage"),
                ("ticket-9", "billing"), ("ticket-9", "triage")]
    lines.append(f"livelock: {find_livelock(handoffs)} seen 3 times; nobody is blocked")
    return lines
