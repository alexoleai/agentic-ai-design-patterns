"""Listings for chapters 3-8 printed in the book (pp. 190-193), runnable standalone."""
import json
import logging
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, wait
from functools import partial
from types import MappingProxyType

log = logging.getLogger("patterns")


class EscalationNeeded(Exception):
    """The workflow cannot continue on its own: stop and hand over (ch. 35)."""


class ScriptedLLM:
    """Stand-in for a model: replays canned replies in order and records every call."""

    def __init__(self, *replies):
        self._replies = list(replies)
        self.calls = []

    def __call__(self, instruction, data):
        self.calls.append((instruction, data))
        if not self._replies:
            raise RuntimeError(f"unscripted call {len(self.calls)}: {instruction!r}")
        return self._replies.pop(0)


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


# --- listing: ch04 ---
ROUTES = MappingProxyType({                # label -> (model tier, instruction)
    "faq": ("cheap", "Answer briefly from the FAQ:"),
    "refund": ("flagship", "Decide the refund under the policy:"),
})                                         # configuration: A/B-test it without code


def route(classify, models, fallback, request, min_confidence=0.8):
    """Classify first, then hand over to the handler of that class."""
    label, confidence = classify(request)  # keywords, embeddings or a cheap LLM
    log.info("route label=%s confidence=%.2f", label, confidence)  # drift shows here
    if label not in ROUTES or confidence < min_confidence:
        return fallback(request, f"label={label}, confidence={confidence:.2f}")
    tier, instruction = ROUTES[label]      # classifying is separate from handling
    return models[tier](instruction, request)
# --- end ---


# --- listing: ch05 ---
def in_parallel(calls, timeout):
    """Start every call at once; give the slowest branch a deadline."""
    pool = ThreadPoolExecutor(max_workers=max(1, len(calls)))
    futures = [pool.submit(call) for call in calls]
    wait(futures, timeout=timeout)
    pool.shutdown(wait=False, cancel_futures=True)     # do not block on stragglers
    return futures


def section(llm, aspects, data, timeout=30.0):
    """Sectioning: different subtasks side by side; every part is required."""
    calls = [partial(llm, instruction, data) for instruction in aspects.values()]
    results = dict(zip(aspects, in_parallel(calls, timeout)))
    late = [name for name, future in results.items() if not future.done()]
    if late:
        raise EscalationNeeded(f"no result in {timeout}s from: {late}")
    return {name: future.result() for name, future in results.items()}


def vote(llm, instruction, data, n=5, quorum=3, timeout=30.0):
    """Voting: the same question n times (sample at temperature > 0)."""
    futures = in_parallel([partial(llm, instruction, data)] * n, timeout)
    answers = [f.result().strip().lower()
               for f in futures if f.done() and f.exception() is None]
    if len(answers) < quorum:                          # "k out of n is enough"
        raise EscalationNeeded(f"only {len(answers)} of {n} passes returned")
    winner, count = Counter(answers).most_common(1)[0]  # counted in code, not by an LLM
    if count * 2 <= len(answers):
        raise EscalationNeeded(f"no majority: {dict(Counter(answers))}")
    return winner, count / len(answers)                # the share signals confidence
# --- end ---


# --- listing: ch06 ---
BRIEF = frozenset({"goal", "output_format", "boundaries", "max_calls"})
MAX_WORKERS = 5                            # width; depth is 1: a worker cannot spawn
PLAN = f"Split into independent subtasks; reply as a JSON list of {sorted(BRIEF)}:"
WORK = "Do only this subtask; reply as JSON {summary, artifact}:"


def plan_gate(task, output):               # a vague brief is failure mode no. 1
    try:
        plan = json.loads(output)
    except ValueError:
        return "the plan is not JSON"
    if not isinstance(plan, list) or not 1 <= len(plan) <= MAX_WORKERS:
        return f"the plan must hold 1-{MAX_WORKERS} subtasks"
    vague = [b for b in plan if not (isinstance(b, dict) and BRIEF <= b.keys())]
    return f"{len(vague)} brief(s) lack one of {sorted(BRIEF)}" if vague else None


def result_gate(brief, output):            # a summary plus a reference, never a dump
    try:
        missing = {"summary", "artifact"} - json.loads(output).keys()
    except (ValueError, AttributeError):
        return "the result is not a JSON object"
    return f"the result lacks {sorted(missing)}" if missing else None


def orchestrate(planner, worker, task):
    """Plan, run each brief in isolation, then answer from the summaries."""
    plan = json.loads(run_step(planner, "plan", PLAN, task, plan_gate))

    def work(brief):                       # a worker sees its brief, not the whole task
        return run_step(worker, brief["goal"], WORK, json.dumps(brief), result_gate)

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        results = list(pool.map(work, plan))   # workers never talk to each other
    report = json.dumps({"task": task, "results": [json.loads(r) for r in results]})
    return planner("Answer the task from these worker results:", report)
# --- end ---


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


# --- listing: ch08 ---
NEXT_MOVE = ('Reply as JSON: {"thought": ..., "tool": name, "args": {...}} to act, '
             'or {"thought": ..., "answer": ...} to finish.')


def react(llm, tools, goal, max_steps=8, max_observation=500):
    """Returns (status, answer, trace); status is "ok" or "budget_exhausted"."""
    trace = []                             # thought/action/observation, kept in full
    for _ in range(max_steps):             # a step limit from day one (ch. 28)
        state = json.dumps({"goal": goal, "trace": trace})
        try:
            move = dict(json.loads(llm(NEXT_MOVE, state)))
        except (ValueError, TypeError):        # a malformed reply costs a step,
            move = {"tool": "<unreadable reply>"}       # it does not end the run
        if "answer" in move:
            return "ok", move["answer"], trace
        name, args = move.get("tool"), move.get("args", {})
        if name not in tools:
            observation = f"error: no tool '{name}'; available: {sorted(tools)}"
        elif not isinstance(args, dict):
            observation = "error: tool 'args' must be a JSON object"
        else:
            try:                           # side effects pass the gateway here (ch. 24)
                observation = str(tools[name](**args))[:max_observation]
            except Exception as error:     # an error is an observation, never silence
                observation = f"error: {error}"
        step = {"thought": move.get("thought"), "action": {name: args}}
        trace.append(step | {"observation": observation})
    return "budget_exhausted", None, trace  # an expected outcome, not a crash
# --- end ---


OUTLINE = '{"sections": ["Problem", "Fix"]}'
DRAFT = "Problem: 5 steps at 95% each give 77%. Fix: put a gate after every step."
FINAL = "Problem. 5 steps at 95% each deliver only 77%. Fix. Gate every step."


def demo_ch03():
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


def demo_ch04():
    cheap, flagship = ScriptedLLM("We open at 9:00."), ScriptedLLM("Refund approved.")
    models = {"cheap": cheap, "flagship": flagship}

    def classify(request):
        text = request.lower()
        if "refund" in text:
            return "refund", 0.90
        if "opening hours" in text:
            return "faq", 0.95
        return "unknown", 0.30

    def to_human(request, reason):
        return f"queued for a human ({reason})"

    return [f"faq     -> {route(classify, models, to_human, 'Opening hours?')}",
            f"refund  -> {route(classify, models, to_human, 'I want a refund')}",
            f"unknown -> {route(classify, models, to_human, 'My cat is on fire')}",
            f"flagship calls: {len(flagship.calls)} of 3 requests"]


def demo_ch05():
    canned = {"Check security:": "no secrets",
              "Check performance:": "one N+1 query",
              "Check style:": "ok"}
    aspects = {"security": "Check security:", "performance": "Check performance:",
               "style": "Check style:"}
    parts = section(lambda instruction, data: canned[instruction], aspects, "<diff>")
    replies = iter(["Unsafe", "safe", "unsafe ", "unsafe", "safe"])
    answer, share = vote(lambda instruction, data: next(replies),
                         "Is this message safe? Reply safe or unsafe:", "<the message>")
    return [f"section -> {parts}", f"vote    -> {answer} (agreement {share:.0%})"]


def demo_ch06():
    plan = json.dumps([
        {"goal": "list the endpoints", "output_format": "table",
         "boundaries": "read docs/ only", "max_calls": 5},
        {"goal": "list the auth rules", "output_format": "table",
         "boundaries": "read policy/ only", "max_calls": 5},
    ])
    planner = ScriptedLLM(plan, "12 endpoints; 2 of them accept anonymous calls.")

    def worker(instruction, brief):
        goal = json.loads(brief)["goal"]
        name = goal.removeprefix("list the ").replace(" ", "-")
        return json.dumps({"summary": f"done: {goal}",
                           "artifact": f"s3://run-1/{name}.md"})

    answer = orchestrate(planner, worker, "Which endpoints are reachable without auth?")
    seen = json.loads(planner.calls[-1][1])["results"]
    return [f"answer  : {answer}",
            f"workers : {len(seen)} briefs, each returned a summary and a reference",
            f"example : {seen[0]}"]


def demo_ch07():
    generator = ScriptedLLM("Sales grew strongly last quarter, which is good news.",
                            "Sales grew 12% in Q3.")
    rubric = {"states the figure": 4, "at most 8 words": 4}

    def evaluator(instruction, candidate):
        figure = 5 if "12%" in candidate else 1
        length = 5 if len(candidate.split()) <= 8 else 2
        return json.dumps({
            "states the figure": {"score": figure, "finding": "add the 12%"},
            "at most 8 words": {"score": length, "finding": "cut to 8 words"}})

    candidate, status = refine(generator, evaluator, "Summarise Q3 sales", rubric)
    return [f"{status} after {len(generator.calls)} rounds: {candidate}",
            f"round 2 was given: {json.loads(generator.calls[1][1])['findings']}"]


def demo_ch08():
    files = {"notes.txt": "The release is on 9 November."}

    def read_file(path):
        if path not in files:
            raise FileNotFoundError(f"{path} not found; similar: {sorted(files)}")
        return files[path]

    def call(path, thought):
        return json.dumps({"thought": thought, "tool": "read_file", "args": {"path": path}})

    llm = ScriptedLLM(call("note.txt", "the date is in the notes"),
                      call("notes.txt", "wrong name, try the similar one"),
                      '{"thought": "found it", "answer": "9 November"}')
    status, answer, trace = react(llm, {"read_file": read_file}, "When is the release?")
    lines = [f"{status}: {answer} ({len(trace)} tool steps)"]
    lines += [f"  observation {i}: {s['observation']}" for i, s in enumerate(trace, 1)]
    looping = ScriptedLLM(*[call("x", "try again")] * 3)
    status, answer, trace = react(looping, {"read_file": read_file}, "Loop", 3)
    lines.append(f"{status}: answer={answer}, trace kept ({len(trace)} steps)")
    return lines


def demo_all():
    sections = (
        ("3. Prompt Chaining", demo_ch03),
        ("4. Routing", demo_ch04),
        ("5. Parallelization", demo_ch05),
        ("6. Orchestrator-Workers", demo_ch06),
        ("7. Evaluator-Optimizer", demo_ch07),
        ("8. The ReAct agent loop", demo_ch08),
    )
    lines = []
    for title, fn in sections:
        lines.append(f"=== {title} ===")
        lines.extend(fn())
    return lines


if __name__ == "__main__":
    print("\n".join(demo_all()))
