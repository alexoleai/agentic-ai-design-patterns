"""Ch. 33. Agent FinOps: cost per solved task, and the levers in the order of return."""
import os


# --- listing: ch33 ---
LEVERS = ("prefix cache", "routing", "context compression", "batch tier",
          "self-hosting")                      # in the order of return on effort


def cost_per_solved_task(calls):
    """calls: [{"task", "cost", "solved"}]. Cost per token rewards cheap wrong
    answers; this metric does not."""
    solved = {call["task"] for call in calls if call["solved"]}
    total = sum(call["cost"] for call in calls)
    return total / len(solved) if solved else float("inf")


def next_lever(waste):
    """waste: {lever: money per day it would save}. Measure first; then the biggest
    line item wins, and a tie goes to the lever that is cheaper to pull."""
    return max(LEVERS, key=lambda lever: (waste.get(lever, 0.0), -LEVERS.index(lever)))


def cached_share(prompts):
    """Only a prefix that is identical across calls is ever read from the cache."""
    if not prompts or not max(prompts, key=len):
        return 0.0
    shared = len(os.path.commonprefix(prompts))
    return shared / max(len(prompt) for prompt in prompts)


def input_cost(prompt_chars, cached, price=1.0, cache_read=0.1):
    """A cache read costs about a tenth of the base input price."""
    return prompt_chars * price * (cached * cache_read + (1 - cached))
# --- end ---


def demo():
    cheap = [{"task": t, "cost": 0.01, "solved": t % 2 == 0} for t in range(20)]
    strong = [{"task": t, "cost": 0.015, "solved": t != 7} for t in range(20)]
    rules = "You are a support agent. " * 40
    clock_first = [f"[{stamp}] {rules} Q: {q}" for stamp, q in (("09:00", "a"), ("09:01", "b"))]
    clock_last = [f"{rules} Q: {q} [{stamp}]" for stamp, q in (("09:00", "a"), ("09:01", "b"))]
    bad, good = cached_share(clock_first), cached_share(clock_last)
    return [f"cheap model : {cost_per_solved_task(cheap):.4f} per solved task "
            f"(it looks 33% cheaper per call)",
            f"strong model: {cost_per_solved_task(strong):.4f} per solved task",
            f"timestamp first: {bad:.0%} of the prompt is cacheable; timestamp last: "
            f"{good:.0%}",
            f"input cost of a 1000-character prompt: {input_cost(1000, bad):.0f} -> "
            f"{input_cost(1000, good):.0f}",
            "pull first: " + next_lever({"self-hosting": 40.0, "prefix cache": 40.0,
                                         "routing": 25.0})]
