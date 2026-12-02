"""Ch. 29. Audit trail and observability: one journal, three views of it."""
import hashlib
import json
import re


# --- listing: ch29 ---
SECRET = re.compile(r"sk-\w{8,}|\b(?:\d{4} ){3}\d{4}\b|[\w.+-]+@[\w-]+\.[\w.]+")


def seal(entry):
    """The hash of an entry, which covers the hash of the entry before it."""
    body = {key: value for key, value in entry.items() if key != "hash"}
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()


def record(journal, versions, task, kind, name, data, parent=None, who=None, cost=0.0):
    """One span: task -> agent -> step -> llm/tool. Redacted on the way in."""
    entry = {"id": len(journal), "task": task, "parent": parent, "kind": kind,
             "name": name, "who": who, "cost": cost, "versions": versions,
             "data": SECRET.sub("[REDACTED]", json.dumps(data)),
             "prev": journal[-1]["hash"] if journal else ""}
    entry["hash"] = seal(entry)
    journal.append(entry)                      # append-only: each entry seals the last
    return entry["id"]


def intact(journal):                           # the compliance view
    prev = ""
    for entry in journal:
        if entry["prev"] != prev or entry["hash"] != seal(entry):
            return False
        prev = entry["hash"]
    return True


def trace(journal, task):                      # the debugging view
    def depth(entry):
        return 0 if entry["parent"] is None else 1 + depth(journal[entry["parent"]])
    spans = [entry for entry in journal if entry["task"] == task]
    return ["  " * depth(e) + f"{e['kind']}:{e['name']}" for e in spans]


def cost_per_task(journal):                    # the operations view
    tasks = {entry["task"] for entry in journal}
    return {task: round(sum(e["cost"] for e in journal if e["task"] == task), 4)
            for task in sorted(tasks)}
# --- end ---


def demo():
    versions = {"model": "m-2026-07", "prompt": "v14", "tools": "v3"}
    journal = []
    agent = record(journal, versions, "T1", "agent", "support-bot", {})
    step = record(journal, versions, "T1", "step", "1", {}, parent=agent)
    record(journal, versions, "T1", "llm", "plan", {"prompt": "refund order 7 for "
           "eva@example.com, key sk-abcdef123456"}, parent=step, cost=0.012)
    record(journal, versions, "T1", "tool", "refund", {"order": 7, "amount": 40},
           parent=step, who="agent:support-bot, approved by user:ops-lead", cost=0.001)
    lines = trace(journal, "T1")
    lines.append(f"stored prompt: {json.loads(journal[2]['data'])['prompt']}")
    lines.append(f"cost per task: {cost_per_task(journal)}; versions on every entry: "
                 f"{journal[3]['versions']}")
    lines.append(f"journal intact: {intact(journal)}")
    journal[3]["data"] = journal[3]["data"].replace("40", "4000")
    lines.append(f"after someone edits the refund amount: intact = {intact(journal)}")
    return lines
