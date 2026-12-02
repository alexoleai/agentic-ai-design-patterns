"""Ch. 17. Memory consolidation: merge, generalise, forget; then re-run the eval."""
import json
from collections import defaultdict

from common import EscalationNeeded, ScriptedLLM


# --- listing: ch17 ---
def consolidate(llm, memory, topic, memory_eval, today, ttl=90):
    """A background job. Returns new memory; on a failed eval the old one stays."""
    groups = defaultdict(list)
    for entry in memory["entries"]:
        groups[topic(entry)].append(entry)     # cluster similar episodes
    entries, archive = [], list(memory["archive"])
    for name, group in groups.items():
        if len(group) == 1:
            entries.append(group[0])
            continue
        text = llm("Generalise these episodes into one entry:",
                   json.dumps([entry["text"] for entry in group]))
        entries.append({"id": f"gen:{name}", "text": text, "day": today,
                        "uses": sum(entry["uses"] for entry in group),
                        "sources": [entry["id"] for entry in group]})   # provenance
        archive += group                       # archived, not deleted
    kept = [e for e in entries if today - e["day"] <= ttl or e["uses"] > 0]
    archive += [e for e in entries if e not in kept]    # forgotten: stale and unused
    lost = [question for question, must in memory_eval
            if not any(must in entry["text"] for entry in kept)]
    if lost:                                   # consolidation smoothed something away
        raise EscalationNeeded(f"the memory eval fails after consolidation: {lost}")
    return {"entries": kept, "archive": archive}
# --- end ---


def demo():
    memory = {"archive": [], "entries": [
        {"id": "e1", "text": "deploy failed: forgot the DB migration", "day": 90, "uses": 2},
        {"id": "e2", "text": "deploy failed again: migration not run", "day": 95, "uses": 1},
        {"id": "e3", "text": "prod freezes on the last Friday of a quarter", "day": 3,
         "uses": 4},
        {"id": "e4", "text": "the old VPN needed a token", "day": 2, "uses": 0}]}
    evals = [("what precedes a deploy?", "migration"), ("when is prod frozen?", "Friday")]

    def topic(entry):
        return "deploy" if "deploy" in entry["text"] else entry["id"]

    good = ScriptedLLM("run the DB migration before every deploy")
    after = consolidate(good, memory, topic, evals, today=100)
    lines = [f"entries {len(memory['entries'])} -> {len(after['entries'])}: "
             f"{[e['id'] for e in after['entries']]}",
             f"provenance of the generalisation: {after['entries'][0]['sources']}",
             f"archived, not deleted: {[e['id'] for e in after['archive']]}"]
    try:
        consolidate(ScriptedLLM("deploys sometimes fail"), memory, topic, evals, today=100)
    except EscalationNeeded as stop:
        lines.append(str(stop))
    return lines
