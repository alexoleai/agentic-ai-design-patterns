"""Ch. 37. Learning in operation: every change has an owner, a version and a way back."""
from types import MappingProxyType

from common import EscalationNeeded


# --- listing: ch37 ---
LOOPS = MappingProxyType({                     # loop -> (inertia, owner of the change)
    "lesson": ("episode", "the agent"), "skill": ("days", "library curator"),
    "prompt": ("weeks", "prompt owner"), "weights": ("months", "ML team")})


def adopt(registry, loop, change, confirmed_by, frozen_eval, current):
    """change: {"what", "apply": f(system) -> system}. Learning with no version and
    no rollback is drift: a change gets both, and a before/after on a frozen eval."""
    what = change["what"]
    if not confirmed_by:                       # an unconfirmed lesson cements a guess
        raise EscalationNeeded(f"'{what}' has no external confirmation")
    candidate = change["apply"](current)
    before, after = frozen_eval(current), frozen_eval(candidate)
    if after < before:
        raise EscalationNeeded(f"'{what}' lowers the eval: {before} -> {after}")
    registry.append({"version": len(registry) + 1, "loop": loop, "what": what,
                     "owner": LOOPS[loop][1], "confirmed_by": confirmed_by,
                     "eval": (before, after), "previous": current})
    return candidate


def roll_back(registry):
    """Undo the newest change; returns the system as it was before it."""
    return registry.pop()["previous"]
# --- end ---


def demo():
    def frozen_eval(system):                   # stands in for the eval set of ch. 31
        return round(0.70 + 0.10 * ("cite sources" in system) - 0.2 * ("be bold" in system), 2)

    registry, system, lines = [], ("answer politely",), []
    system = adopt(registry, "prompt", {"what": "require citations",
                                        "apply": lambda s: s + ("cite sources",)},
                   "trace cluster #41, 37 failures", frozen_eval, system)
    lines.append(f"v{registry[-1]['version']} by {registry[-1]['owner']}: "
                 f"{registry[-1]['what']}, eval {registry[-1]['eval']}")
    for what, confirmed in [("be bold", "one happy user"), ("be brief", "")]:
        try:
            adopt(registry, "lesson", {"what": what, "apply": lambda s, w=what: s + (w,)},
                  confirmed, frozen_eval, system)
        except EscalationNeeded as stop:
            lines.append(str(stop))
    lines.append(f"after rollback: {roll_back(registry)}; versions left: {len(registry)}")
    return lines
