"""Ch. 12. Self-Consistency: sample several solutions and let the majority decide."""
import json
from collections import Counter

from common import EscalationNeeded


# --- listing: ch12 ---
ASK = 'Think step by step. Reply as JSON {"reasoning": ..., "answer": ...}:'


def self_consistent(sample, question, n=5, fallback=None):
    """sample: a model called at temperature 0.7-1.0, so the passes differ."""
    replies = [sample(ASK, question) for _ in range(n)]
    if n > 1 and len(set(replies)) == 1:       # temperature 0 or a fixed seed:
        raise EscalationNeeded("identical samples: the vote is one answer repeated")
    answers = []
    for reply in replies:                      # a malformed sample loses its vote;
        try:                                   # it does not crash the count
            answers.append(str(json.loads(reply)["answer"]).strip().lower())
        except (ValueError, KeyError, TypeError):
            continue
    votes = Counter(answers)                   # voted in code
    winner, count = votes.most_common(1)[0] if votes else (None, 0)
    if count * 2 > n:                          # a majority of all n samples
        return winner, count / n
    if fallback is None:                       # no majority is itself a signal
        raise EscalationNeeded(f"no majority: {dict(votes)}")
    return fallback(question), 0.0             # a flagship model or a human
# --- end ---


def demo():
    def sampler(answers):
        replies = iter(json.dumps({"reasoning": f"route {i}", "answer": a})
                       for i, a in enumerate(answers))
        return lambda instruction, question: next(replies)

    winner, share = self_consistent(sampler(["42", "42", "41", "42", "24"]), "6 * 7?")
    lines = [f"majority  : {winner} (agreement {share:.0%})"]
    answer, share = self_consistent(sampler(["a", "b", "c", "a", "b"]), "?",
                                    fallback=lambda q: "asked the flagship model")
    lines.append(f"no majority: {answer}")
    try:
        self_consistent(lambda i, q: '{"reasoning": "same", "answer": "42"}', "6 * 7?")
    except EscalationNeeded as stop:
        lines.append(f"temperature 0: {stop}")
    return lines
