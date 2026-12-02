"""Ch. 11. Reflexion with an external signal: fail, learn one lesson, try again."""
import json

from common import EscalationNeeded, ScriptedLLM


# --- listing: ch11 ---
REFLECT = "Name one concrete cause of the failure and one change of strategy:"


def reflexion(llm, verify, task, max_attempts=3):
    """verify(attempt) -> None when it passed, else a report that names what failed."""
    if verify is None:
        raise ValueError("no external signal: reflecting without one makes it worse")
    lessons, failure = [], None                # episode memory: lessons, not traces
    for _ in range(max_attempts):              # 2-4: beyond that 'fixed A, broke B'
        attempt = llm("Solve the task; apply the lessons:",
                      json.dumps({"task": task, "lessons": lessons}))
        failure = verify(attempt)              # tests, the environment, a verifier
        if failure is None:
            return attempt, lessons
        lesson = llm(REFLECT, json.dumps({"attempt": attempt, "failure": failure}))
        lessons.append(lesson[:400])           # 2-4 sentences, kept for the retry
    raise EscalationNeeded(f"{max_attempts} attempts failed; last: {failure}")
# --- end ---


def demo():
    def run_tests(code):
        if "abs(" in code:
            return None
        return "test_negative: distance(-3, 4) expected 7, got -7"

    llm = ScriptedLLM("def distance(a, b): return b - a",
                      "The result is negative for a > b. Take the absolute value.",
                      "def distance(a, b): return abs(b - a)")
    attempt, lessons = reflexion(llm, run_tests, "Write distance(a, b)")
    second = json.loads(llm.calls[2][1])
    return [f"passed : {attempt}", f"lessons: {lessons}",
            f"attempt 2 saw {len(second['lessons'])} lesson and no trace of attempt 1: "
            f"{'attempt' not in second}"]
