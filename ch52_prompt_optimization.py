"""Ch. 52. Automatic prompt optimization: search on train, decide on held-out."""
from common import EscalationNeeded


# --- listing: ch52 ---
def optimise(propose, accuracy, seed, train, held_out, rounds=3, length_cost=0.0005,
             min_cases=50):
    """propose(prompt, score) -> candidate prompts (an LLM or an algorithm).
    accuracy(prompt, cases) -> 0..1. Returns (prompt to deploy, held-out gain)."""
    if len(train) < min_cases or len(held_out) < min_cases // 2:
        raise EscalationNeeded("too few cases: the optimiser would fit noise")

    def objective(prompt):                     # quality minus a price for length:
        return accuracy(prompt, train) - length_cost * len(prompt)    # paid per call

    best = seed
    for _ in range(rounds):
        best = max([best] + list(propose(best, objective(best))), key=objective)
    gain = accuracy(best, held_out) - accuracy(seed, held_out)
    if gain <= 0:                              # it fitted the train set, not the task
        return seed, 0.0
    return best, gain                          # commit it with its version vector
# --- end ---


def demo():
    def accuracy(prompt, cases):               # a stand-in: which hints does a case need
        return sum(all(hint in prompt for hint in case) for case in cases) / len(cases)

    train = [("ISO date",)] * 30 + [("ISO date", "cite")] * 25 + [()] * 5
    held_out = [("ISO date",)] * 15 + [("ISO date", "cite")] * 10 + [()] * 5
    quirky = [()] * 25 + [("say please",)] * 5     # a held-out set the trick does not fit

    def propose(prompt, score):
        return [prompt + " Use an ISO date.", prompt + " Always cite the source.",
                prompt + " " + "Think very hard. " * 40]

    seed = "Extract the due date."
    best, gain = optimise(propose, accuracy, seed, train, held_out)
    lines = [f"deploy: {best!r}", f"held-out gain: +{gain:.0%}; the 600-character "
             "variant lost on length"]
    kept, gain = optimise(propose, accuracy, seed, train, quirky)
    lines.append(f"no held-out gain -> keep the seed: {kept!r}")
    try:
        optimise(propose, accuracy, seed, train[:10], held_out)
    except EscalationNeeded as stop:
        lines.append(f"10 cases: {stop}")
    return lines
