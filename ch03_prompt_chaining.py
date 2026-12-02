"""Ch. 3. Prompt Chaining: a fixed route of steps with a gate in code after each one."""
import json
import re

from common import EscalationNeeded, ScriptedLLM, log


# --- listing: ch03 ---
def run_step(llm, name, instruction, data, gate, max_attempts=3):
    """One link of the chain: call the model, then check its output in code."""
    problem = "no attempt was made"
    for attempt in range(1, max_attempts + 1):
        output = llm(instruction, data)    # a retry repeats this: keep it idempotent
        problem = gate(data, output)       # None = passed; a string = what is wrong
        log.info("step=%s attempt=%d in=%r out=%r gate=%s",
                 name, attempt, data, output, problem or "pass")
        if problem is None:
            return output
    raise EscalationNeeded(f"step '{name}': {problem} ({max_attempts} attempts)")


def outline_gate(task, output):            # gate 1: is the structure valid?
    try:
        sections = json.loads(output)["sections"]
    except (ValueError, KeyError, TypeError):
        return 'not JSON of the form {"sections": [...]}'
    if not isinstance(sections, list) or not 2 <= len(sections) <= 7:
        return "expected 2-7 sections"
    if not all(isinstance(title, str) and title for title in sections):
        return "every section needs a title"
    return None


def draft_gate(outline, output):           # gate 2: is every section written?
    missing = [s for s in json.loads(outline)["sections"] if s not in output]
    return f"sections not in the draft: {missing}" if missing else None


FIGURE = re.compile(r"\d+(?:[.,]\d+)*%?")  # 5, 0.95, 1,642, 77%


def edit_gate(draft, output):              # gate 3: did the edit keep the facts?
    lost = set(FIGURE.findall(draft)) - set(FIGURE.findall(output))
    return f"figures lost in editing: {sorted(lost)}" if lost else None


STEPS = (                                  # the route is fixed in code
    ("outline", 'Outline the task as JSON {"sections": [...]}:', outline_gate),
    ("draft", "Write one paragraph per section of this outline:", draft_gate),
    ("edit", "Edit for style; keep every fact and figure:", edit_gate),
)


def chain(llm, task):
    """Run the fixed route: each step gets the output of the step before."""
    data = task
    for name, instruction, gate in STEPS:  # the output of step N is the input of N+1
        data = run_step(llm, name, instruction, data, gate)
    return data
# --- end ---


OUTLINE = '{"sections": ["Problem", "Fix"]}'
DRAFT = "Problem: 5 steps at 95% each give 77%. Fix: put a gate after every step."
FINAL = "Problem. 5 steps at 95% each deliver only 77%. Fix. Gate every step."


def demo():
    task = "Explain why chains need gates"
    llm = ScriptedLLM("Sure! Here is an outline...", OUTLINE, DRAFT, FINAL)
    lines = [f"result   : {chain(llm, task)}",
             f"calls    : {len(llm.calls)} (3 steps + 1 retry of 'outline')"]
    stubborn = ScriptedLLM(OUTLINE, "A short text.", "Another text.", "A third text.")
    try:
        chain(stubborn, task)
    except EscalationNeeded as stop:
        lines += [f"escalated: {stop}",
                  f"calls    : {len(stubborn.calls)} ('edit' never ran on a bad draft)"]
    return lines
