"""Ch. 84. Spawn-context policy: what a child inherits is a stated choice, in the log."""
import copy


# --- listing: ch84 ---
def spawn_context(parent, mode, task, audit, names=(), isolated_role=False):
    """mode: "isolate" (a fresh context), "project" (only the named state crosses)
    or "fork" (an immutable snapshot). Chosen separately from the decision to spawn."""
    if isolated_role and mode != "isolate":    # verifiers, and any child across a
        raise PermissionError(                 # trust, tenant or privilege boundary
            f"'{task}' must start isolated: it would inherit the parent's trajectory")
    if mode == "isolate":
        context = {}
    elif mode == "project":
        context = {name: copy.deepcopy(parent["state"][name]) for name in names}
    elif mode == "fork":
        context = copy.deepcopy(parent["state"])       # copy on spawn, versioned
    else:
        raise ValueError(f"unknown context mode '{mode}'")
    context.pop("workspace_trusted", None)             # trust is never inherited
    audit.append({"task": task, "context_mode": mode, "inherited": sorted(context),
                  "parent_version": parent["version"]})
    return {"task": task, "context": context, "context_mode": mode,
            "tools": [], "workspace_trusted": False}   # text inherited, trust not
# --- end ---


def demo():
    parent = {"version": 12, "tools": ["db_write"],
              "state": {"schema": "orders(id, total)", "draft": "SELECT sum(total) ...",
                        "dead_ends": ["tried a join on users"], "api_key": "sk-…"}}
    audit = []
    worker = spawn_context(parent, "project", "explain the query plan", audit,
                           names=["schema", "draft"])
    helper = spawn_context(parent, "fork", "continue the migration", audit)
    lines = [f"project : child sees {sorted(worker['context'])}, tools {worker['tools']}",
             f"fork    : child sees all {len(helper['context'])} items of version "
             f"{audit[-1]['parent_version']}, 'api_key' included: for continuation only"]
    helper["context"]["dead_ends"].append("changed in the child")
    lines.append(f"the parent is untouched by the fork: {parent['state']['dead_ends']}")
    try:
        spawn_context(parent, "fork", "review the query", audit, isolated_role=True)
    except PermissionError as error:
        lines.append(str(error))
    reviewer = spawn_context(parent, "isolate", "review the query", audit,
                             isolated_role=True)
    lines.append(f"isolate : the reviewer starts with {reviewer['context']}")
    lines.append(f"audit   : {[(e['task'], e['context_mode']) for e in audit]}")
    return lines
