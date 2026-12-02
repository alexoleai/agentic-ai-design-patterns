"""Ch. 28. Circuit breaker and budgets: hard limits in code, and a graceful stop."""
from collections import Counter

from common import FakeClock


# --- listing: ch28 ---
class BudgetExhausted(Exception):
    """A hard limit of the task was reached: stop, save, report."""


class Budget:
    """Per-task limits on every resource, not on steps alone; an alert at 75%."""

    def __init__(self, alert, **limits):       # steps=20, tokens=50_000, cost=2.0
        self.alert, self.limits = alert, limits
        self.used = dict.fromkeys(limits, 0)

    def spend(self, **amounts):
        for resource, amount in amounts.items():
            before, limit = self.used[resource], self.limits[resource]
            self.used[resource] = before + amount
            if self.used[resource] > limit:
                raise BudgetExhausted(f"{resource}: {self.used[resource]} of {limit}")
            if before < 0.75 * limit <= self.used[resource]:
                self.alert(f"{resource} at {self.used[resource] / limit:.0%} of budget")


class Breaker:
    """Per tool: N consecutive errors open it; one trial call after the cool-down."""

    def __init__(self, clock, threshold=3, cooldown=30.0):
        self.clock, self.threshold, self.cooldown = clock, threshold, cooldown
        self.failures, self.opened_at = 0, None

    def call(self, tool, *args):
        is_open = self.opened_at is not None
        if is_open and self.clock() - self.opened_at < self.cooldown:
            raise ConnectionError("OPEN: use an alternative or say 'could not verify'")
        try:
            result = tool(*args)               # closed, or the half-open trial
        except Exception:
            self.failures += 1
            if self.failures >= self.threshold:
                self.opened_at = self.clock()
            raise
        self.failures, self.opened_at = 0, None
        return result


def looping(history, k=3):
    """history: [(state, action)]. The same pair k times means: stop and escalate."""
    return bool(history) and Counter(history).most_common(1)[0][1] >= k


def run_within(budget, task, save_progress, notify):
    """Exhaustion is a graceful stop: save, report, hand over. Never die silently."""
    try:
        return {"status": "ok", "result": task(budget)}
    except BudgetExhausted as stop:
        save_progress()
        notify(f"stopped: {stop}")
        return {"status": "budget_exhausted", "reason": str(stop)}
# --- end ---


def demo():
    alerts, saved, notes = [], [], []

    def task(budget):
        for step in range(1, 100):
            budget.spend(steps=1, tokens=9_000)    # few steps, but heavy ones
        return "unreachable"

    outcome = run_within(Budget(alerts.append, steps=20, tokens=50_000), task,
                         lambda: saved.append("checkpoint"), notes.append)
    lines = [f"{outcome}", f"alerts: {alerts}; saved: {saved}; notified: {notes}"]
    clock, log = FakeClock(), []
    breaker = Breaker(clock, threshold=2, cooldown=30)
    health = iter(["down", "down", "up"])

    def flaky():
        if next(health) == "down":
            raise TimeoutError("503")
        return "200 OK"

    for moment in (0, 1, 2, 40):
        clock.now = moment
        try:
            log.append(f"t={moment}: {breaker.call(flaky)}")
        except (TimeoutError, ConnectionError) as error:
            log.append(f"t={moment}: {type(error).__name__}")
    lines.append("breaker: " + "; ".join(log))
    lines.append(f"loop detector: {looping([('page 3', 'click next')] * 3)}")
    return lines
