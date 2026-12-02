"""Ch. 90. Gated modular harness evolution: preserve-and-extend plus matched baseline."""


# --- listing: ch90 ---
SURFACES = frozenset({"context", "control", "action", "verify"})


def evolve_harness(harness, patch, train_eval, heldout_eval, baseline_heldout,
                   max_cost_factor=1.0):
    """Apply a modular patch to one editable runtime surface if and only if:
    1) it does not mutate frozen eval code, 2) zero previously passing train tasks
    regress (preserve-and-extend), 3) compute matches budget, and 4) held-out wins."""
    surface = patch.get("surface")
    if surface not in SURFACES:
        raise ValueError(f"forbidden or unknown surface {surface!r}")
    cost_factor = patch.get("cost_factor", 1.0)
    if cost_factor > max_cost_factor:
        return False, (f"rejected: cost_factor {cost_factor:.2f} > "
                       f"{max_cost_factor:.2f}"), harness
    candidate = {**harness, surface: patch["value"]}
    before = train_eval(harness)               # {task_id: bool}
    after = train_eval(candidate)
    regressed = sorted(tid for tid, ok in before.items() if ok and not after.get(tid))
    gained = sorted(tid for tid, ok in after.items() if ok and not before.get(tid))
    if regressed:
        return False, f"rejected by preserve-and-extend: regressed {regressed}", harness
    heldout_score = heldout_eval(candidate)
    if heldout_score <= baseline_heldout:
        return False, (f"rejected on held-out: {heldout_score:.2f} <= "
                       f"baseline {baseline_heldout:.2f}"), harness
    msg = f"admitted on '{surface}' (gained {gained}, held-out {heldout_score:.2f})"
    return True, msg, candidate
# --- end ---


def demo():
    start = {"context": "full", "control": "steps=8", "action": "raw", "verify": "none"}
    tasks = ("t1", "t2", "t3", "t4")

    def train_eval(h):
        return {
            "t1": h["context"] == "full" or h["verify"] == "tests",
            "t2": h["control"] != "steps=1",
            "t3": h["verify"] == "tests",
            "t4": h["action"] == "typed",
        }

    def heldout(h):
        return 0.72 if h["verify"] == "tests" else 0.55

    overfit_patch = {"surface": "context", "value": "tiny"}  # breaks t1
    no_gain_patch = {"surface": "action", "value": "typed"}  # held-out still <= 0.65
    good_patch = {"surface": "verify", "value": "tests"}

    lines = []
    for name, patch in (("regressing patch", overfit_patch),
                        ("below-baseline", no_gain_patch),
                        ("modular verify", good_patch)):
        ok, why, _ = evolve_harness(start, patch, train_eval, heldout,
                                    baseline_heldout=0.65)
        lines.append(f"{name:17s} -> ok={ok} ({why})")
    return lines
