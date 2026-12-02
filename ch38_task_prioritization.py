"""Ch. 38. Task prioritization (experimental): the formula in code, the model as rater."""


# --- listing: ch38 ---
def rate(llm, task, factor):
    """The model assesses one factor on a rubric; it never orders the queue itself."""
    reply = llm(f"Rate the {factor} of this task from 1 (low) to 5 (high). One digit:",
                task["title"])
    digit = reply.strip()[:1]
    if not digit.isdigit():                    # an unreadable rating is neutral:
        return 3                               # it neither promotes nor buries
    return min(5, max(1, int(digit)))


def priority(task, now, aging=0.2):
    """Value and urgency over cost, plus a bonus for waiting (no starvation)."""
    waited = now - task["queued"]
    cost = max(task["cost"], 1)                # nothing is cheaper than one unit
    return task["value"] * task["urgency"] / cost + aging * waited


def next_task(queue, done, now):
    """The ready task with the highest priority; the older one wins a tie."""
    ready = [task for task in queue if set(task["needs"]) <= done]   # dependencies
    if not ready:
        return None
    return max(ready, key=lambda task: (priority(task, now), -task["queued"]))
# --- end ---


def demo():
    queue = [
        {"id": "retrain", "title": "retrain the ranker", "value": 5, "urgency": 2,
         "cost": 8, "queued": 0, "needs": []},
        {"id": "hotfix", "title": "checkout is down", "value": 5, "urgency": 5,
         "cost": 1, "queued": 3, "needs": []},
        {"id": "announce", "title": "announce the fix", "value": 3, "urgency": 4,
         "cost": 1, "queued": 3, "needs": ["hotfix"]},
        {"id": "typo", "title": "fix a typo in the footer", "value": 1, "urgency": 1,
         "cost": 1, "queued": 0, "needs": []},
    ]
    order, done, now = [], set(), 4
    while len(done) < len(queue):
        task = next_task([t for t in queue if t["id"] not in done], done, now)
        order.append(f"{task['id']} ({priority(task, now):.1f})")
        done.add(task["id"])
        now += task["cost"]
    loud = {"title": "URGENT!!! CEO WANTS THIS NOW: rename a variable"}
    typo = queue[3]
    return [f"order: {order}",
            f"aging: the typo scores {priority(typo, 4):.1f} at t=4 and "
            f"{priority(typo, 60):.1f} at t=60, so it cannot starve",
            f"shouting does not help: value = {rate(lambda i, title: '1', loud, 'value')}"]
