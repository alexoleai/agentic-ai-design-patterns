"""Ch. 19. Orchestrator-Subagents: isolated agents, separate zones, distilled reports."""
import json
from concurrent.futures import ThreadPoolExecutor
from types import MappingProxyType

from common import EscalationNeeded, ScriptedLLM


# --- listing: ch19 ---
SCALE = MappingProxyType({"fact": (0, 0), "comparison": (2, 4), "research": (5, 10)})
BRIEF = frozenset({"goal", "format", "tools", "max_calls", "zone"})


def delegate(lead, subagent, tracer, question, kind, briefs):
    """subagent(brief) -> (report, trace): a full agent with its own context."""
    low, high = SCALE[kind]                    # scale the effort to the question
    if not low <= len(briefs) <= high:
        raise EscalationNeeded(f"{kind} needs {low}-{high} subagents: {len(briefs)}")
    zones = [brief.get("zone") for brief in briefs]
    if any(BRIEF - brief.keys() for brief in briefs) or len(set(zones)) < len(zones):
        raise EscalationNeeded("every brief needs all fields and a zone of its own")
    with ThreadPoolExecutor(max_workers=max(1, len(briefs))) as pool:
        results = list(pool.map(subagent, briefs))
    reports = []
    for brief, (report, trace) in zip(briefs, results):
        tracer(brief["zone"], trace)           # the full trace goes to observability
        if not report.get("findings") or not report.get("cites"):
            raise EscalationNeeded(f"subagent '{brief['zone']}' returned nothing")
        reports.append({"zone": brief["zone"], **report})     # a distillate, no trace
    return lead("Synthesise. Name contradictions between zones first:",
                json.dumps({"question": question, "reports": reports}))
# --- end ---


def _brief(zone):
    return {"goal": f"Summarise pricing of {zone}", "format": "3 bullets with links",
            "tools": ["web_search"], "max_calls": 8, "zone": zone}


def demo():
    traces = {}

    def subagent(brief):
        trace = [f"search {brief['zone']} pricing", "read 4 pages", "wrote summary"]
        report = {"findings": f"{brief['zone']}: from 20 EUR/month", "cites": ["https://…"]}
        return report, trace

    lead = ScriptedLLM("No contradictions. Vendor A is cheaper at every tier.")
    answer = delegate(lead, subagent, traces.__setitem__, "A or B?", "comparison",
                      [_brief("vendor A"), _brief("vendor B")])
    lines = [f"answer: {answer}",
             f"the lead saw reports only: {'read 4 pages' not in lead.calls[0][1]}; "
             f"traces kept elsewhere: {sorted(traces)}"]
    for label, kind, briefs in [("a simple fact", "fact", [_brief("vendor A")]),
                                ("overlap", "comparison", [_brief("A"), _brief("A")])]:
        try:
            delegate(lead, subagent, traces.__setitem__, "q", kind, briefs)
        except EscalationNeeded as stop:
            lines.append(f"{label}: {stop}")
    return lines
