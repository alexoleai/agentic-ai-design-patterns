"""Ch. 1. Augmented LLM: one model with retrieval, tools and memory, in a loop."""
import json

from common import EscalationNeeded, ScriptedLLM


# --- listing: ch01 ---
MOVES = 'Reply as JSON with one key: "search", "tool" (+ "args"), "remember", "answer".'


def augmented(llm, retrieve, tools, memory, question, max_turns=5):
    """The model picks its queries, its tools and what to store; we own the contract."""
    context = [f"memory: {note}" for note in memory]
    for _ in range(max_turns):
        state = json.dumps({"question": question, "context": context})
        move = json.loads(llm(MOVES, state))
        if "answer" in move:
            return move["answer"]
        if "search" in move:
            result = retrieve(move["search"])
        elif "remember" in move:
            memory.append(move["remember"])
            result = "stored"
        else:
            try:                               # failure is part of the contract
                result = tools[move["tool"]](**move.get("args", {}))
            except Exception as error:
                result = f"error: {error!r}"
        context.append(f"{json.dumps(move)} -> {result}")  # every result comes back
    raise EscalationNeeded(f"no answer in {max_turns} turns")
# --- end ---


def demo():
    llm = ScriptedLLM('{"search": "vat rate DE"}',
                      '{"tool": "multiply", "args": {"a": 200, "b": 0.19}}',
                      '{"remember": "German VAT is 19%"}',
                      '{"answer": "38.00 EUR"}')
    memory = ["the user invoices in EUR"]
    answer = augmented(llm, lambda q: "DE standard VAT rate: 19%",
                       {"multiply": lambda a, b: round(a * b, 2)}, memory,
                       "VAT on a 200 EUR invoice in Germany?")
    last = json.loads(llm.calls[-1][1])["context"]
    return [f"answer : {answer}",
            f"context: 1 memory note + {len(last) - 1} results; the last: {last[-1]}",
            f"memory : {memory}"]
