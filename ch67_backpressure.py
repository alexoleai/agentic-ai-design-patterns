"""Ch. 67. Backpressure: bounded buffers, suspended producers, one retry budget."""
from collections import deque

from common import FakeClock


# --- listing: ch67 ---
class Buffer:
    """Between a producer and a consumer of work. It is full, or it is not."""

    def __init__(self, clock, capacity, staleness):
        self.clock, self.capacity, self.staleness = clock, capacity, staleness
        self.items, self.dropped = deque(), 0

    def offer(self, task):
        """False means: suspend the producer (ch. 62). The queue never grows, and
        the producer does not sit in a loop asking whether there is room yet."""
        if len(self.items) >= self.capacity:
            return False
        self.items.append((self.clock(), task))
        return True

    def take(self):
        while self.items:
            queued_at, task = self.items.popleft()
            if self.clock() - queued_at <= self.staleness:
                return task
            self.dropped += 1                  # dropped and counted, never run late
        return None


def resume_note(seconds):
    """Being throttled is information. Say so once, as a marked control message."""
    return (f"[control] the buffer was full for {seconds:.0f}s: "
            "plan fewer, larger subtasks")


def may_retry(tree_budget):
    """One retry budget for the whole tree, so siblings cannot amplify an outage."""
    if tree_budget["retries"] == 0:
        return False
    tree_budget["retries"] -= 1
    return True
# --- end ---


def demo():
    clock = FakeClock()
    buffer = Buffer(clock, capacity=3, staleness=120)
    accepted = [buffer.offer(f"subtask {n}") for n in range(1, 6)]
    lines = [f"planner offered 5: {accepted} -> suspended after 3, queue length "
             f"{len(buffer.items)}"]
    clock.advance(40)
    lines.append(f"executor takes: {buffer.take()}; on resume the planner reads: "
                 f"{resume_note(40)!r}")
    clock.advance(100)                         # the executor was slow
    lines.append(f"next take: {buffer.take()}; dropped as stale: {buffer.dropped}")
    budget = {"retries": 2}
    lines.append(f"5 siblings ask to retry: {[may_retry(budget) for _ in range(5)]}")
    return lines
