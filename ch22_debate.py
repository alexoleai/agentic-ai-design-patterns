"""Ch. 22. Multi-agent debate (experimental): independent answers, two rounds, a vote."""
import json
from collections import Counter

from common import EscalationNeeded, ScriptedLLM


# --- listing: ch22 ---
REVISE = "Read the other answers. Change yours only for a reason you can state:"


def debate(agents, question, rounds=2):
    """agents: {name: llm}, from different model families. Compare the accuracy
    with self-consistency (ch. 12) at the same price before you keep this."""
    if len(agents) < 2:
        raise ValueError("a debate needs at least two agents")
    if len({id(llm) for llm in agents.values()}) < len(agents):
        raise ValueError("one model twice is conformity, not a debate")
    answers = {name: llm("Answer alone:", question) for name, llm in agents.items()}
    for _ in range(rounds - 1):                # 2 rounds: beyond that, conformity
        shown = dict(answers)                  # everyone reads the same round
        for name, llm in agents.items():
            others = {other: text for other, text in shown.items() if other != name}
            state = {"question": question, "yours": shown[name], "others": others}
            answers[name] = llm(REVISE, json.dumps(state))
    votes = Counter(text.strip().lower() for text in answers.values())
    winner, count = votes.most_common(1)[0]    # the finale is counted in code
    if count * 2 <= len(agents):
        raise EscalationNeeded(f"no consensus: {dict(votes)}")
    return winner, count / len(agents)
# --- end ---


def demo():
    agents = {"a": ScriptedLLM("17", "17"), "b": ScriptedLLM("19", "17"),
              "sceptic": ScriptedLLM("19", "19")}
    winner, share = debate(agents, "Which is prime and below 18: 15, 17 or 19?")
    seen = json.loads(agents["b"].calls[1][1])["others"]
    lines = [f"consensus: {winner} ({share:.0%}); the sceptic did not conform",
             f"round 1 was independent: b's first call saw only the question "
             f"({agents['b'].calls[0][1]!r})",
             f"round 2: b read {seen}"]
    same = ScriptedLLM("x", "x")
    try:
        debate({"a": same, "b": same}, "q")
    except ValueError as error:
        lines.append(str(error))
    return lines
