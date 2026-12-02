"""Ch. 64. Spawn-tree limits: depth, fan-out and a tree-wide pool, checked before spawn."""


# --- listing: ch64 ---
class SpawnRefused(Exception):
    """Carries a reason the model can read, and the alternative."""


def root(max_depth=2, max_fanout=3, max_descendants=6):
    """The root agent and the limits of its whole tree."""
    tree = {"left": max_descendants, "log": []}      # one pool for the whole tree
    return {"id": "root", "depth_left": max_depth, "fanout": max_fanout, "alive": [],
            "tree": tree}


def spawn(parent, task, retains):
    """Enforced by the runtime before the spawn, not by a line in the prompt."""
    tree = parent["tree"]
    if not retains:                            # strictly less responsibility than the
        reason = "you would hand over your whole task"          # parent, or no spawn
    elif parent["depth_left"] == 0:
        reason = "maximum depth reached"
    elif len(parent["alive"]) >= parent["fanout"]:
        reason = f"{parent['fanout']} children are already running"
    elif tree["left"] == 0:
        reason = "the tree has used all its spawns for this session"
    else:
        tree["left"] -= 1                      # a shared pool, not a fresh allowance
        child = {"id": f"{parent['id']}/{len(parent['alive']) + 1}", "task": task,
                 "depth_left": parent["depth_left"] - 1, "fanout": parent["fanout"],
                 "alive": [], "tree": tree}    # limits are inherited reduced
        parent["alive"].append(child)
        tree["log"].append((child["id"], child["depth_left"], tree["left"]))
        return child
    raise SpawnRefused(f"spawn refused: {reason}. Do this part with your own tools.")
# --- end ---


def demo():
    top = root(max_depth=2, max_fanout=2, max_descendants=4)
    lines = []

    def attempt(label, parent, task, retains="the synthesis"):
        try:
            child = spawn(parent, task, retains)
            lines.append(f"{label}: spawned {child['id']}")
            return child
        except SpawnRefused as refusal:
            lines.append(f"{label}: {refusal}")

    a = attempt("child", top, "survey vendors")
    attempt("delegating everything", top, "do my whole job", retains="")
    b = attempt("grandchild", a, "vendor A")
    attempt("too deep", b, "vendor A pricing page")
    attempt("second child", top, "survey prices")
    attempt("third child", top, "survey reviews")
    attempt("grandchild 2", a, "vendor B")
    attempt("pool empty", top["alive"][1], "price list")
    lines.append(f"spawn log (id, depth left, pool left): {top['tree']['log']}")
    return lines
