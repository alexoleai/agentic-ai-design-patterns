"""Ch. 8. The ReAct agent loop: think, act, observe, under a step limit."""
import json

from common import ScriptedLLM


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


def demo():
    files = {"notes.txt": "The release is on 9 November."}

    def read_file(path):
        if path not in files:
            raise FileNotFoundError(f"{path} not found; similar: {sorted(files)}")
        return files[path]

    def call(path, thought):
        move = {"thought": thought, "tool": "read_file", "args": {"path": path}}
        return json.dumps(move)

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
