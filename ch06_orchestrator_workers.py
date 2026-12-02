"""Ch. 6. Orchestrator-Workers: a gated plan, isolated briefs, short summaries."""
import json
from concurrent.futures import ThreadPoolExecutor

from ch03_prompt_chaining import run_step
from common import ScriptedLLM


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


def demo():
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
