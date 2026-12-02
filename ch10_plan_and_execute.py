"""Ch. 10. Plan-and-Execute: an explicit, approved plan, replanned on divergence."""
import json

from common import EscalationNeeded, ScriptedLLM


# --- listing: ch10 ---
PLAN = "Plan as a JSON list of {id, do, expect, needs: [ids]}; broad strokes only:"


def plan_and_execute(planner, execute, approve, goal, max_replans=2):
    """Plan once, execute step by step, replan only when an observation diverges."""
    def approved(text):                        # a structure, not a paragraph of prose
        plan = json.loads(text)
        if not approve(plan):                  # the cheapest control for a risky task
            raise EscalationNeeded("the plan was not approved")
        return plan

    plan, done, replans = approved(planner(PLAN, goal)), {}, 0
    while any(step["id"] not in done for step in plan):
        todo = [step for step in plan if step["id"] not in done]
        ready = [step for step in todo if set(step["needs"]) <= done.keys()]
        if not ready:
            raise EscalationNeeded("dead plan: no step has its dependencies met")
        step = ready[0]
        observed = execute(step, {need: done[need] for need in step["needs"]})
        if step["expect"] in observed:         # observation matches expectation
            done[step["id"]] = observed
            continue
        replans += 1                           # on divergence, not at every step
        if replans > max_replans:
            raise EscalationNeeded(f"{replans} replans; last divergence: {step['id']}")
        state = {"goal": goal, "done": done, "failed": step, "observed": observed}
        plan = approved(planner("Replan what is left. " + PLAN, json.dumps(state)))
    return done
# --- end ---


def demo():
    plan = [{"id": "fetch", "do": "download the report", "expect": "rows", "needs": []},
            {"id": "sum", "do": "total the amounts", "expect": "total",
             "needs": ["fetch"]}]
    replan = [{"id": "fetch2", "do": "download from the mirror", "expect": "rows",
               "needs": []},
              {"id": "sum", "do": "total the amounts", "expect": "total",
               "needs": ["fetch2"]}]
    planner = ScriptedLLM(json.dumps(plan), json.dumps(replan))
    results = {"fetch": "HTTP 503", "fetch2": "120 rows", "sum": "total = 4,310"}
    approved = []

    def approve(steps):
        approved.append([s["id"] for s in steps])
        return True

    done = plan_and_execute(planner, lambda step, inputs: results[step["id"]], approve,
                            "Total the report")
    return [f"approved : {approved} (the replan is approved too)",
            f"planner  : {len(planner.calls)} calls (a plan, then a replan after 'HTTP 503')",
            f"done     : {done}"]
