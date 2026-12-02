"""Ch. 81. Adaptive reasoning effort: think harder only where the samples disagree."""
from collections import Counter


# --- listing: ch81 ---
def decide(sample, step, log, probe=3, deep=8, before_irreversible=False):
    """sample(step, n) -> n candidate next actions. The signal is the model's own
    variance, measured, and not its self-reported difficulty."""
    if before_irreversible:                    # a floor: full effort next to a write
        actions, mode = sample(step, deep), "deep (floor)"
    else:
        actions = sample(step, probe)          # a cheap probe first
        if len(set(actions)) == 1:
            mode = "probe agreed"              # an obvious step: act
        else:
            actions = actions + sample(step, deep - probe)
            mode = "deep (samples scattered)"  # a contested step: spend more
    action, votes = Counter(actions).most_common(1)[0]
    log.append({"step": step, "mode": mode, "samples": len(actions),
                "agreement": votes / len(actions)})     # a wrong act is traceable
    return action
# --- end ---


def demo():
    scripted = {"open the config file": ["read config.yaml"] * 8,
                "choose the migration order": ["users first", "orders first", "users first",
                                               "users first", "orders first", "users first",
                                               "users first", "users first"],
                "drop the old table": ["drop it"] * 8}

    used = {}

    def sample(step, n):
        start = used.get(step, 0)
        used[step] = start + n
        return scripted[step][start:start + n]

    log = []
    actions = [decide(sample, "open the config file", log),
               decide(sample, "choose the migration order", log),
               decide(sample, "drop the old table", log, before_irreversible=True)]
    lines = [f"{entry['step']:27} {entry['mode']:24} {entry['samples']} samples -> {action}"
             for entry, action in zip(log, actions)]
    spent = sum(entry["samples"] for entry in log)
    lines.append(f"{spent} samples instead of {8 * len(log)} at a uniform deep budget")
    return lines
