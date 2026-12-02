"""Ch. 7. Evaluator-Optimizer: generate, score against a rubric, feed findings back."""
import json

from common import ScriptedLLM


# --- listing: ch07 ---
SCORE = "Score each criterion 1-5; reply as JSON {criterion: {score, finding}}:"


def refine(generator, evaluator, task, rubric, max_rounds=3):
    """rubric: {criterion: minimum score}. Returns (candidate, status)."""
    if generator is evaluator:
        raise ValueError("the evaluator must not be the model that wrote the answer")
    best, best_total, findings = None, -1, []
    for _ in range(max_rounds):            # a hard limit: 2-3 rounds, then it plateaus
        request = json.dumps({"task": task, "findings": findings})
        candidate = generator("Do the task and fix every finding:", request)
        review = json.loads(evaluator(f"{SCORE} {list(rubric)}", candidate))
        scores = {c: review[c]["score"] for c in rubric}   # KeyError: criterion skipped
        findings = [f"{c}: {review[c]['finding']}"
                    for c in rubric if scores[c] < rubric[c]]
        if not findings:
            return candidate, "accepted"
        if sum(scores.values()) <= best_total:             # no longer rising: stop
            return best, "plateau"
        best, best_total = candidate, sum(scores.values())
    return best, "limit"                   # not accepted: the caller decides (ch. 35)
# --- end ---


def demo():
    generator = ScriptedLLM("Sales grew strongly last quarter, which is good news.",
                            "Sales grew 12% in Q3.")
    rubric = {"states the figure": 4, "at most 8 words": 4}

    def evaluator(instruction, candidate):  # practice 3: an evaluator in plain code
        figure = 5 if "12%" in candidate else 1
        length = 5 if len(candidate.split()) <= 8 else 2
        return json.dumps({
            "states the figure": {"score": figure, "finding": "add the 12%"},
            "at most 8 words": {"score": length, "finding": "cut to 8 words"}})

    candidate, status = refine(generator, evaluator, "Summarise Q3 sales", rubric)
    return [f"{status} after {len(generator.calls)} rounds: {candidate}",
            f"round 2 was given: {json.loads(generator.calls[1][1])['findings']}"]
