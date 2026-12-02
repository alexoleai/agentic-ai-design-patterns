"""Ch. 51. Multi-path reasoning: a budgeted tree search with scores checked in code."""
from itertools import combinations

from common import EscalationNeeded


# --- listing: ch51 ---
def tree_search(expand, score, is_goal, root, width=5, depth=4, max_calls=40):
    """expand(state) -> next thoughts (the model proposes). score(state) is checked
    in code, not felt. Width, depth and calls are circuit-breaker settings (ch. 28)."""
    frontier, calls, tree = [root], 0, []
    for level in range(1, depth + 1):
        children = []
        for state in frontier:
            if calls == max_calls:
                raise EscalationNeeded(f"tree budget spent: {calls} calls")
            calls += 1
            for child in expand(state):
                tree.append((level, state, child, score(child)))    # log the whole tree
                if is_goal(child):
                    return child, tree
                children.append(child)
        frontier = sorted(children, key=score, reverse=True)[:width]   # prune the rest
    raise EscalationNeeded(f"no solution within depth {depth} and width {width}")
# --- end ---


def expand(state):                             # stands in for the model's proposals
    numbers, steps = state
    children = []
    for a, b in combinations(numbers, 2):
        rest = list(numbers)
        rest.remove(a)
        rest.remove(b)
        for value, text in ((a + b, f"{a}+{b}"), (a * b, f"{a}*{b}"),
                            (abs(a - b), f"{max(a, b)}-{min(a, b)}")):
            children.append((tuple(sorted(rest + [value])), steps + (f"{text}={value}",)))
    return children


def score(state):                              # checkable: how close can a product get?
    numbers = state[0]
    products = [a * b for a, b in combinations(numbers, 2)] or list(numbers)
    return -min(abs(24 - value) for value in products + list(numbers))


def demo():
    def is_goal(state):
        return state[0] == (24,)

    solved, tree = tree_search(expand, score, is_goal, ((4, 9, 10, 13), ()))
    lines = [f"24 from 4, 9, 10, 13: {' ; '.join(solved[1])}",
             f"tree: {len(tree)} thoughts logged; "
             f"{len({node[1] for node in tree})} states expanded"]
    try:
        tree_search(expand, score, is_goal, ((1, 1, 1, 1), ()), max_calls=8)
    except EscalationNeeded as stop:
        lines.append(f"24 from 1, 1, 1, 1: {stop}")
    return lines
