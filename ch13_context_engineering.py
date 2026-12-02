"""Ch. 13. Context engineering: compact on a threshold, keep ids and load on demand."""
import json

from common import EscalationNeeded, ScriptedLLM


# --- listing: ch13 ---
KEEP = ("decisions", "state", "open_questions")
SUMMARISE = f"Summarise as JSON with the keys {list(KEEP)}; drop raw tool output:"


def compact(llm, context, window, threshold=0.75, keep_last=2):
    """context: [{"role", "text"}]. Characters stand in for tokens."""
    if sum(len(entry["text"]) for entry in context) < threshold * window:
        return context                         # under the threshold: leave it alone
    old, recent = context[:-keep_last], context[-keep_last:]
    summary = json.loads(llm(SUMMARISE, json.dumps(old)))
    missing = [key for key in KEEP if not summary.get(key)]
    if missing:                                # a summary without open questions
        raise EscalationNeeded(f"the summary lost: {missing}")  # forgets the goal
    return [{"role": "summary", "text": json.dumps(summary)}] + recent


def load(store, ref, max_chars=200):
    """Just in time: the context holds the id, a tool reads the data when needed."""
    return store[ref][:max_chars]
# --- end ---


def demo():
    context = [{"role": "user", "text": "Migrate the billing tables."},
               {"role": "tool", "text": "row " * 400},
               {"role": "agent", "text": "Decision: migrate invoices first."},
               {"role": "tool", "text": "ref: dumps/invoices.sql"},
               {"role": "user", "text": "Go on."}]
    summary = {"decisions": ["invoices first"], "state": "schema copied",
               "open_questions": ["what about refunds?"]}
    before = sum(len(e["text"]) for e in context)
    after = compact(ScriptedLLM(json.dumps(summary)), context, window=2000)
    lines = [f"{before} -> {sum(len(e['text']) for e in after)} characters; "
             f"roles now: {[e['role'] for e in after]}"]
    try:
        compact(ScriptedLLM('{"decisions": ["x"], "state": "y"}'), context, window=2000)
    except EscalationNeeded as stop:
        lines.append(f"rejected: {stop}")
    store = {"dumps/invoices.sql": "INSERT INTO invoices ..."}
    lines.append(f"loaded on demand: {load(store, 'dumps/invoices.sql')}")
    return lines
