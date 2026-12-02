"""Standalone boundary tests for book_listings.py (listings printed on pp. 190-193)."""
import ast
import json
import logging
import subprocess
import sys
import time
from pathlib import Path

import pytest

import book_listings as bl

HERE = Path(__file__).parent
TASK = "Explain why chains need gates"


def test_book_listings_runs_standalone_and_deterministically_under_O():
    normal = subprocess.run([sys.executable, "book_listings.py"], cwd=HERE,
                            capture_output=True, text=True, check=True)
    opt = subprocess.run([sys.executable, "-O", "book_listings.py"], cwd=HERE,
                         capture_output=True, text=True, check=True)
    assert normal.stdout == opt.stdout
    for title in ("3. Prompt Chaining", "4. Routing", "5. Parallelization",
                  "6. Orchestrator-Workers", "7. Evaluator-Optimizer",
                  "8. The ReAct agent loop"):
        assert f"=== {title} ===" in normal.stdout


def test_book_listings_respects_package_hygiene_rules():
    source = (HERE / "book_listings.py").read_text()
    assert max(map(len, source.splitlines())) <= 99
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, ast.Assert):
            raise AssertionError("book_listings.py must not guard with assert")


def test_ch03_gate_retries_escalates_and_logs(caplog):
    caplog.set_level(logging.INFO, logger="patterns")
    llm = bl.ScriptedLLM("bad", bl.OUTLINE, bl.DRAFT, bl.FINAL)
    assert bl.chain(llm, TASK) == bl.FINAL
    assert len(llm.calls) == 4
    assert "step=outline attempt=1" in caplog.text and "gate=pass" in caplog.text

    bad = bl.ScriptedLLM(bl.OUTLINE, "no sections", "still no", "final try")
    with pytest.raises(bl.EscalationNeeded, match="'draft'"):
        bl.chain(bad, TASK)
    assert not any(instr.startswith("Edit") for instr, _ in bad.calls)


def test_ch04_route_separates_classification_and_escalates_unknown_or_low_conf():
    cheap, flagship = bl.ScriptedLLM("c"), bl.ScriptedLLM("f")
    models = {"cheap": cheap, "flagship": flagship}
    assert bl.route(lambda r: ("faq", 0.8), models, lambda r, m: m, "h?") == "c"
    low = bl.route(lambda r: ("refund", 0.5), models, lambda r, m: f"human:{m}", "r?")
    assert low.startswith("human:label=refund, confidence=0.50")
    assert flagship.calls == []
    with pytest.raises(TypeError):
        bl.ROUTES["faq"] = ("flagship", "x")


def test_ch05_section_and_vote_enforce_deadlines_and_strict_majority():
    def slow_or_fast(instruction, data):
        if instruction == "slow":
            time.sleep(0.5)
        return "ok"

    with pytest.raises(bl.EscalationNeeded, match="late"):
        bl.section(slow_or_fast, {"fast": "fast", "late": "slow"}, "d", timeout=0.1)

    ties = iter(["a", "a", "b", "b"])
    with pytest.raises(bl.EscalationNeeded, match="no majority"):
        bl.vote(lambda i, d: next(ties), "q", "d", n=4, quorum=3)


def test_ch06_orchestrate_enforces_brief_isolation_and_gates():
    brief = {"goal": "g", "output_format": "json", "boundaries": "ro", "max_calls": 2}
    planner = bl.ScriptedLLM(json.dumps([brief]), "done")
    seen = []

    def worker(instruction, payload):
        seen.append(payload)
        return json.dumps({"summary": "ok", "artifact": "s3://x/1.md"})

    assert bl.orchestrate(planner, worker, "SECRET_FULL_TASK") == "done"
    assert "SECRET_FULL_TASK" not in seen[0]
    with pytest.raises(bl.EscalationNeeded, match="artifact"):
        bl.orchestrate(bl.ScriptedLLM(json.dumps([brief])),
                       lambda i, p: '{"summary": "only summary"}', "t")


def test_ch07_refine_enforces_distinct_judge_plateau_and_skipped_criterion():
    same = bl.ScriptedLLM("v1")
    with pytest.raises(ValueError):
        bl.refine(same, same, "t", {"c": 4})

    gen = bl.ScriptedLLM("v1", "v2", "v3")
    ev = bl.ScriptedLLM('{"c": {"score": 3, "finding": "f"}}',
                        '{"c": {"score": 3, "finding": "f"}}')
    assert bl.refine(gen, ev, "t", {"c": 4}) == ("v1", "plateau")

    with pytest.raises(KeyError):
        bl.refine(bl.ScriptedLLM("v1"), bl.ScriptedLLM("{}"), "t", {"c": 4})


def test_ch08_react_handles_malformed_unknown_tool_errors_and_budget():
    llm = bl.ScriptedLLM("not json", '{"thought":"t","tool":"missing","args":{}}',
                         '{"thought":"done","answer":7}')
    status, ans, trace = bl.react(llm, {"ok": lambda: "hi"}, "g", max_steps=5)
    assert (status, ans) == ("ok", 7) and len(trace) == 2
    assert "no tool '<unreadable reply>'" in trace[0]["observation"]
    assert "available: ['ok']" in trace[1]["observation"]

    exhausted = bl.react(bl.ScriptedLLM('{"tool":"ok"}', '{"tool":"ok"}'),
                         {"ok": lambda: "x"}, "g", max_steps=2)
    assert exhausted[0] == "budget_exhausted" and exhausted[1] is None and len(exhausted[2]) == 2
