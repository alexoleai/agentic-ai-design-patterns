"""Ch. 69. Progress watchdog: alive is one question, advancing is another."""
from collections import Counter


# --- listing: ch69 ---
LADDER = ("nudge (ch. 62)", "snapshot and escalate",
          "terminate through the window (ch. 63)")


def beat(descriptor, now, boundary=None):
    """Called from inside the agent's own loop, never from a side thread. Progress
    moves only when a boundary is crossed: a step accepted, a checkpoint written."""
    descriptor["last_beat"] = now
    if boundary is not None:
        descriptor["last_progress"], descriptor["progress"] = now, boundary


def watch(descriptor, now, liveness=30, progress=600):
    """Two timers, two questions. An alarm leads to a signal, not straight to a kill."""
    if now - descriptor["last_beat"] > liveness:
        return "dead: restart from the last checkpoint (ch. 32)"
    if now - descriptor["last_progress"] <= progress:
        descriptor["alarms"] = 0
        return "healthy"
    descriptor["alarms"] += 1                  # alive and busy, yet going nowhere
    return LADDER[min(descriptor["alarms"], len(LADDER)) - 1]


def spinning(steps, window=10, repeats=3):
    """A deterministic detector on step telemetry: the same edit or the same search
    again and again. Microseconds, and no model call."""
    if not steps:
        return None
    step, count = Counter(steps[-window:]).most_common(1)[0]
    return step if count >= repeats else None
# --- end ---


def demo():
    descriptor = {"last_beat": 0, "last_progress": 0, "progress": None, "alarms": 0}
    beat(descriptor, 100, boundary="plan step 1 accepted")
    beat(descriptor, 400)
    lines = [f"t=400 : {watch(descriptor, 400)} (a long step, but recent progress)"]
    for now in (900, 1200, 1500):
        beat(descriptor, now)                  # the loop is alive and calls the model
        lines.append(f"t={now:<4}: {watch(descriptor, now)}")
    beat(descriptor, 1600, boundary="checkpoint 2 written")
    beat(descriptor, 1700)
    lines.append(f"t=1700: {watch(descriptor, 1700)} (progress resets the ladder)")
    lines.append(f"t=1800: {watch(descriptor, 1800)} (no beat for 100 s)")
    steps = ["read a.py", "grep TODO", "edit a.py", "grep TODO", "undo a.py", "grep TODO"]
    lines.append(f"telemetry: spinning on {spinning(steps)!r}")
    return lines
