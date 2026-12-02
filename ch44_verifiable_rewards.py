"""Ch. 44. Learning with verifiable rewards: group-relative scores from a verifier."""
import random

from common import EscalationNeeded


# --- listing: ch44 ---
def advantages(rewards):
    """GRPO: no critic. Each sample is scored against the mean of its own group."""
    mean = sum(rewards) / len(rewards)
    spread = (sum((r - mean) ** 2 for r in rewards) / len(rewards)) ** 0.5
    return [0.0 if spread == 0 else (r - mean) / spread for r in rewards]


def training_step(weights, verify, task, rng, group=4, rate=0.5):
    """weights: {answer: preference}, a toy policy. The reward is the verifier's
    verdict on the outcome: executable, with no trained reward model in between."""
    answers = rng.choices(list(weights), [2.0 ** w for w in weights.values()], k=group)
    rewards = [1.0 if verify(task, answer) else 0.0 for answer in answers]
    for answer, advantage in zip(answers, advantages(rewards)):
        weights[answer] += rate * advantage    # the 'gradient step': up what passed
    return sum(rewards) / group


def release_gate(train_rewards, held_out_before, held_out_after):
    """A new policy ships only past a held-out eval. Reward up while quality falls
    means the policy learned to play the verifier: reward hacking."""
    if held_out_after < held_out_before:
        hacking = train_rewards[-1] > train_rewards[0]
        raise EscalationNeeded("reward hacking suspected" if hacking else "regression")
    return "ship as a new, versioned policy (ch. 41)"
# --- end ---


def demo():
    def verify(task, answer):                  # executable: is it valid ISO and correct?
        return answer == "2026-12-01"

    weights = {"2026-12-01": 0.0, "1 Dec 2026": 0.0, "12/01/26": 0.0, "soon": 0.0}
    rng = random.Random(11)
    rewards = [training_step(weights, verify, "due date as ISO", rng) for _ in range(30)]
    lines = [f"mean reward: first 5 steps {sum(rewards[:5]) / 5:.2f}, "
             f"last 5 steps {sum(rewards[-5:]) / 5:.2f}",
             f"preferences: {dict((a, round(w, 1)) for a, w in weights.items())}",
             f"gate: {release_gate(rewards, 0.81, 0.86)}"]
    try:
        release_gate(rewards, held_out_before=0.81, held_out_after=0.74)
    except EscalationNeeded as stop:
        lines.append(f"gate: {stop} (training reward rose, held-out quality fell)")
    return lines
