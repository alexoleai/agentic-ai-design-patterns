"""Ch. 74. Marginal-contribution credit: what would the result be without this agent?"""
import random
from itertools import permutations


# --- listing: ch74 ---
def shapley(agents, value):
    """Exact, for small teams. value(frozenset of agents) -> the joint result,
    recomputed from logged intermediate outputs (ch. 29, 32)."""
    shares = dict.fromkeys(agents, 0.0)
    orders = list(permutations(agents))
    for order in orders:
        team = frozenset()
        for agent in order:                    # the marginal contribution, averaged
            shares[agent] += value(team | {agent}) - value(team)     # over orderings
            team = team | {agent}
    return {agent: share / len(orders) for agent, share in shares.items()}


def sampled_shapley(agents, value, rng, samples=200):
    """Monte Carlo over orderings, for teams too large to enumerate."""
    shares = dict.fromkeys(agents, 0.0)
    for _ in range(samples):
        order, team = rng.sample(agents, len(agents)), frozenset()
        for agent in order:
            shares[agent] += value(team | {agent}) - value(team)
            team = team | {agent}
    return {agent: share / samples for agent, share in shares.items()}


def settle(budget, shares):
    """The pie is fixed before the task; the runtime pays, agents never transfer."""
    total = sum(shares.values())
    if total <= 0:                             # no joint value: nobody is paid
        return dict.fromkeys(shares, 0.0)
    return {agent: round(budget * share / total, 2) for agent, share in shares.items()}
# --- end ---


def value(team):
    """Recomputed outcome: quality of the report, halved if nobody caught the error."""
    quality = 0.5 * ("writer" in team) + 0.3 * ("researcher" in team and "writer" in team)
    return quality * (1.0 if "checker" in team else 0.5)


def demo():
    agents = ["researcher", "writer", "checker"]
    exact = shapley(agents, value)
    approx = sampled_shapley(agents, value, random.Random(1), samples=400)

    def rounded(shares):
        return {agent: round(share, 3) for agent, share in shares.items()}

    lines = [f"exact  : {rounded(exact)}",
             f"sampled: {rounded(approx)}",
             f"a budget of 100 settles as {settle(100, exact)}",
             "the checker wrote nothing and still earns a share: it prevented a failure"]
    return lines
