"""Ch. 45. The architecture spectrum: a reflex layer that can interrupt the planner."""


# --- listing: ch45 ---
def hybrid(reflexes, make_plan, observe, act, replan_every=3, max_steps=20):
    """reflexes: [(condition(observation), action)], the reactive layer. make_plan
    (observation) -> [actions], the deliberative layer. Arbitration is code: the
    reflex layer has unconditional priority and may interrupt the plan."""
    log, plan, since_plan = [], make_plan(observe()), 0
    for _ in range(max_steps):
        observation = observe()
        fired = [do for condition, do in reflexes if condition(observation)]
        reflex = fired[0] if fired else None
        if reflex is not None:
            log.append(("reflex", act(reflex)))
            plan, since_plan = make_plan(observe()), 0     # the old plan is stale
        elif not plan:
            return log
        else:
            if since_plan == replan_every:     # the dial: 1 = reactive, never = blind
                plan, since_plan = make_plan(observation), 0
                continue
            log.append(("plan", act(plan.pop(0))))
            since_plan += 1
    return log
# --- end ---


def demo():
    world = {"position": 0, "obstacle_at": 2, "battery": 100}

    def observe():
        return dict(world)

    def act(action):
        if action == "forward":
            world["position"] += 1
        elif action == "swerve":
            world["obstacle_at"] = None
        return f"{action} -> position {world['position']}"

    def make_plan(observation):
        return ["forward"] * (4 - observation["position"])

    reflexes = [(lambda o: o["obstacle_at"] == o["position"] + 1, "swerve")]
    log = hybrid(reflexes, make_plan, observe, act)
    return [f"{layer:6}: {event}" for layer, event in log] + \
           ["the planner never saw the obstacle; the reflex layer did not ask it"]
