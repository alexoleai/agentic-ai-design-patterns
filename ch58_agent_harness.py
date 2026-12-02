"""Ch. 58. Agent harness: state in files, bounded sessions, an outside judge of 'done'."""
import json
import os
import tempfile
from pathlib import Path

from common import EscalationNeeded


# --- listing: ch58 ---
def load(root, name):
    """Read one state file."""
    return json.loads((Path(root) / name).read_text(encoding="utf-8"))


def save(root, name, content):
    """Write beside the file, flush/fsync, then replace: never leaves half a file."""
    temporary = Path(root) / (name + ".tmp")
    with temporary.open("w", encoding="utf-8") as fh:
        fh.write(json.dumps(content))
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(temporary, Path(root) / name)


def initialise(root, units, criterion):
    """Once: the work list, the state and the failure log, as files."""
    save(root, "work.json", dict.fromkeys(units, "todo"))
    save(root, "failures.json", [])
    save(root, "state.json", {"criterion": criterion, "decisions": [], "sessions": 0})


def session(root, worker, oracle, max_units=2):
    """One working session: a clean context, state from files, a bounded bite."""
    work, failures = load(root, "work.json"), load(root, "failures.json")
    state = load(root, "state.json")
    todo = [unit for unit, status in work.items() if status != "done"]
    for unit in todo[:max_units]:              # the session is the unit of budget
        dead_ends = [f["approach"] for f in failures if f["unit"] == unit]
        approach = worker(unit, dead_ends)     # it sees what other sessions ruled out
        problem = oracle(unit, approach)       # the oracle decides, not the worker
        if problem:
            failures.append({"unit": unit, "approach": approach, "why": problem})
        else:
            work[unit] = "done"
    state["sessions"] += 1
    save(root, "failures.json", failures)      # the dead ends first: they are the
    save(root, "work.json", work)              # part that saves the next session
    save(root, "state.json", state)


def run(root, worker, oracle, max_sessions=10):
    """The checking loop is code. It reads the files and never asks the worker."""
    for _ in range(max_sessions):
        if set(load(root, "work.json").values()) == {"done"}:
            return load(root, "state.json")["sessions"]
        session(root, worker, oracle)
    raise EscalationNeeded(f"not finished after {max_sessions} sessions")
# --- end ---


def demo():
    def worker(unit, dead_ends):               # a new instance each time: no memory
        options = [o for o in ("regex", "parser") if o not in dead_ends]
        return options[0]

    def oracle(unit, approach):
        return "fails on nested input" if (unit, approach) == ("parse-config", "regex") else None

    with tempfile.TemporaryDirectory() as root:
        initialise(root, ["read-args", "parse-config", "write-report"], "all tests green")
        sessions = run(root, worker, oracle)
        failures = json.loads((Path(root) / "failures.json").read_text())
    return [f"finished in {sessions} sessions of at most 2 units each",
            f"failure log: {failures}",
            "the next session read the log and went straight to 'parser'"]
