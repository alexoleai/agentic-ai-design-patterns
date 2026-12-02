"""Ch. 65. Lease on a shared artifact: a TTL, a fixed order, and a fence at the resource."""
from common import FakeClock


# --- listing: ch65 ---
class Leases:
    """Kept by the runtime, not reasoned about in the prompt."""

    def __init__(self, clock, ttl=60.0):
        self.clock, self.ttl, self.held, self.granted = clock, ttl, {}, 0

    def acquire(self, agent, artifacts):
        """The declared write set, all or nothing, in sorted order: with one global
        order no two agents can wait on each other. Returns (token, conflicts)."""
        now = self.clock()
        conflicts = [(name, self.held[name][0]) for name in sorted(artifacts)
                     if name in self.held and self.held[name][0] != agent
                     and self.held[name][2] > now]     # an expired lease frees itself
        if conflicts:
            return None, conflicts             # notify: the caller repairs its plan
        self.granted += 1                      # a fencing token, always increasing
        for name in sorted(artifacts):
            self.held[name] = (agent, self.granted, now + self.ttl)
        return self.granted, []

    def release(self, agent, token=None):
        """Release only active leases held by this agent (optionally one token)."""
        now = self.clock()
        self.held = {
            name: lease for name, lease in self.held.items()
            if not (lease[0] == agent and lease[2] > now
                    and (token is None or lease[1] == token))
        }


def write(resource, token, value):
    """Enforced at the resource: expiry frees capacity, the fence stops a stale
    writer that still believes in its lease."""
    seen = resource["fence"]
    if token <= 0 or token < seen:
        raise PermissionError(f"stale lease {token}: the resource has seen {seen}")
    resource["fence"], resource["value"] = token, value
# --- end ---


def demo():
    clock = FakeClock()
    leases = Leases(clock, ttl=60)
    readme = {"fence": 0, "value": "v0"}
    slow, _ = leases.acquire("agent-a", ["README.md", "src/app.py"])
    _, conflicts = leases.acquire("agent-b", ["README.md"])
    lines = [f"agent-a holds lease {slow}; agent-b is told: {conflicts}"]
    clock.advance(61)                          # agent-a stalls inside a long inference
    fast, _ = leases.acquire("agent-b", ["README.md"])
    write(readme, fast, "v1 by agent-b")
    lines.append(f"after expiry agent-b gets lease {fast} and writes: {readme['value']}")
    try:
        write(readme, slow, "v1 by agent-a")   # agent-a wakes up and tries its old lease
    except PermissionError as error:
        lines.append(f"agent-a wakes up: {error}")
    leases.release("agent-b")
    lines.append(f"after release: {leases.acquire('agent-c', ['README.md'])}")
    return lines
