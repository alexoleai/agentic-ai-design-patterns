"""Chapters 3-8: every boundary a chapter claims is a test here."""

import json
import logging
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

import ch03_prompt_chaining
import ch04_routing
import ch05_parallelization
import ch06_orchestrator_workers
import ch07_evaluator_optimizer
import ch08_react_loop
from common import EscalationNeeded, ScriptedLLM

bl = SimpleNamespace(**{name: value
                        for module in (ch03_prompt_chaining, ch04_routing,
                                       ch05_parallelization, ch06_orchestrator_workers,
                                       ch07_evaluator_optimizer, ch08_react_loop)
                        for name, value in vars(module).items()
                        if not name.startswith("_")})

HERE = Path(__file__).parent
TASK = "Explain why chains need gates"


# ---------------------------------------------------------------- ch. 3 Prompt Chaining
def test_ch03_happy_path_is_three_calls():
    llm = ScriptedLLM(bl.OUTLINE, bl.DRAFT, bl.FINAL)
    assert bl.chain(llm, TASK) == bl.FINAL
    assert len(llm.calls) == 3


def test_ch03_each_step_receives_only_the_previous_output():
    llm = ScriptedLLM(bl.OUTLINE, bl.DRAFT, bl.FINAL)
    bl.chain(llm, TASK)
    assert [data for _, data in llm.calls] == [TASK, bl.OUTLINE, bl.DRAFT]


def test_ch03_failed_gate_is_retried():
    llm = ScriptedLLM("not json", bl.OUTLINE, bl.DRAFT, bl.FINAL)
    assert bl.chain(llm, TASK) == bl.FINAL
    assert len(llm.calls) == 4


def test_ch03_exhausted_gate_escalates_and_names_step_and_reason():
    llm = ScriptedLLM(bl.OUTLINE, "x", "y", "z")
    with pytest.raises(EscalationNeeded) as stop:
        bl.chain(llm, TASK)
    assert "'draft'" in str(stop.value) and "not in the draft" in str(stop.value)


def test_ch03_garbage_never_reaches_the_next_step():
    llm = ScriptedLLM(bl.OUTLINE, "x", "y", "z")
    with pytest.raises(EscalationNeeded):
        bl.chain(llm, TASK)
    assert not any(instruction.startswith("Edit") for instruction, _ in llm.calls)


def test_ch03_every_attempt_is_logged_with_input_and_output(caplog):
    caplog.set_level(logging.INFO, logger="patterns")
    bl.chain(ScriptedLLM("not json", bl.OUTLINE, bl.DRAFT, bl.FINAL), TASK)
    messages = [r.getMessage() for r in caplog.records]
    assert len(messages) == 4
    assert "step=outline attempt=1" in messages[0] and "gate=not JSON" in messages[0]
    assert "step=outline attempt=2" in messages[1] and "gate=pass" in messages[1]
    assert repr(TASK) in messages[0] and repr(bl.OUTLINE) in messages[1]


def test_ch03_zero_attempts_still_escalates_cleanly():
    with pytest.raises(EscalationNeeded):
        bl.run_step(ScriptedLLM(), "s", "i", "d", bl.outline_gate, max_attempts=0)


def test_ch03_gates_survive_python_dash_O():
    code = ("import ch03_prompt_chaining as b\n"
            "try:\n"
            "    b.chain(b.ScriptedLLM(b.OUTLINE, 'x', 'y', 'z'), 't')\n"
            "except b.EscalationNeeded:\n"
            "    print('gate held')\n")
    run = subprocess.run([sys.executable, "-O", "-c", code], cwd=HERE,
                         capture_output=True, text=True, check=True)
    assert run.stdout.strip() == "gate held"


@pytest.mark.parametrize("output, passes", [
    ('{"sections": ["a", "b"]}', True),
    ('{"sections": ["a"]}', False),
    ('{"sections": "a, b"}', False),
    ('{"parts": ["a", "b"]}', False),
    ('["a", "b"]', False),
    ("Sure! Here is an outline", False),
])
def test_ch03_outline_gate(output, passes):
    assert (bl.outline_gate(TASK, output) is None) is passes


def test_ch03_edit_gate_catches_a_lost_figure():
    assert bl.edit_gate("77% of 1,642 traces.", "Most of 1,642 traces.") is not None
    assert bl.edit_gate("77% of 1,642 traces.", "Of 1,642 traces, 77%.") is None


def test_ch03_a_gate_returns_a_reason_and_never_crashes_on_odd_sections():
    for outline in ('{"sections": [1, 2]}', '{"sections": ["a", ""]}',
                    '{"sections": ["a", null]}'):
        assert bl.outline_gate(TASK, outline) == "every section needs a title"
    llm = ScriptedLLM('{"sections": [1, 2]}', bl.OUTLINE, bl.DRAFT, bl.FINAL)
    assert bl.chain(llm, TASK) == bl.FINAL             # retried, not a TypeError


# ------------------------------------------------------------------------ ch. 4 Routing
def _router():
    cheap, flagship = ScriptedLLM("cheap answer"), ScriptedLLM("flagship answer")
    escalated = []

    def fallback(request, reason):
        escalated.append((request, reason))
        return "human"

    def ask(classify, request, **kw):
        return bl.route(classify, {"cheap": cheap, "flagship": flagship},
                        fallback, request, **kw)

    return ask, cheap, flagship, escalated


def test_ch04_known_label_goes_to_its_own_model_and_instruction():
    ask, cheap, flagship, escalated = _router()
    assert ask(lambda r: ("faq", 0.95), "hours?") == "cheap answer"
    assert cheap.calls == [("Answer briefly from the FAQ:", "hours?")]
    assert flagship.calls == [] and escalated == []


def test_ch04_unknown_label_goes_to_the_fallback_and_calls_no_model():
    ask, cheap, flagship, escalated = _router()
    assert ask(lambda r: ("poetry", 0.99), "write a poem") == "human"
    assert cheap.calls == flagship.calls == [] and len(escalated) == 1


def test_ch04_low_confidence_is_itself_a_routing_signal():
    ask, cheap, flagship, escalated = _router()
    assert ask(lambda r: ("refund", 0.55), "maybe a refund?") == "human"
    assert flagship.calls == [] and "confidence=0.55" in escalated[0][1]


def test_ch04_label_distribution_is_logged(caplog):
    caplog.set_level(logging.INFO, logger="patterns")
    ask, *_ = _router()
    ask(lambda r: ("faq", 0.95), "hours?")
    assert "route label=faq confidence=0.95" in caplog.text


def test_ch04_route_table_is_read_only():
    with pytest.raises(TypeError):
        bl.ROUTES["faq"] = ("flagship", "x")


# --------------------------------------------------------------- ch. 5 Parallelization
def _slow(seconds, reply):
    def llm(instruction, data):
        time.sleep(seconds)
        return reply
    return llm


def test_ch05_section_returns_one_part_per_aspect():
    parts = bl.section(lambda i, d: i.upper(), {"a": "x", "b": "y"}, "data")
    assert parts == {"a": "X", "b": "Y"}


def test_ch05_section_runs_branches_side_by_side():
    started = time.perf_counter()
    bl.section(_slow(0.3, "ok"), {"a": "x", "b": "y", "c": "z"}, "data")
    assert time.perf_counter() - started < 0.7        # ~0.3 s, not 0.9 s


def test_ch05_section_escalates_on_a_late_branch_without_waiting_for_it():
    def llm(instruction, data):
        time.sleep(1.0 if instruction == "slow" else 0.0)
        return "ok"

    started = time.perf_counter()
    with pytest.raises(EscalationNeeded) as stop:
        bl.section(llm, {"fast": "fast", "late": "slow"}, "data", timeout=0.2)
    assert time.perf_counter() - started < 0.8 and "late" in str(stop.value)


def test_ch05_vote_counts_the_majority_in_code():
    replies = iter(["A", "b", "a ", "a", "B"])
    assert bl.vote(lambda i, d: next(replies), "q", "d") == ("a", 0.6)


def test_ch05_vote_without_a_majority_escalates():
    replies = iter(["a", "a", "b", "b", "c"])
    with pytest.raises(EscalationNeeded, match="no majority"):
        bl.vote(lambda i, d: next(replies), "q", "d")


def test_ch05_vote_k_of_n_ignores_a_straggler_and_a_failure():
    plan = iter(["a", "a", "a", "boom", "slow"])

    def llm(instruction, data):
        kind = next(plan)
        if kind == "boom":
            raise ConnectionError("provider 500")
        if kind == "slow":
            time.sleep(1.0)
        return kind

    started = time.perf_counter()
    assert bl.vote(llm, "q", "d", timeout=0.2) == ("a", 1.0)
    assert time.perf_counter() - started < 0.8


def test_ch05_vote_below_quorum_escalates():
    def llm(instruction, data):
        raise ConnectionError("provider 500")

    with pytest.raises(EscalationNeeded, match="only 0 of 5"):
        bl.vote(llm, "q", "d")


def test_ch05_nothing_to_run_is_not_a_crash():
    assert bl.section(lambda i, d: "x", {}, "data") == {}
    with pytest.raises(EscalationNeeded, match="only 0 of 0"):
        bl.vote(lambda i, d: "x", "q", "d", n=0)


# ---------------------------------------------------------- ch. 6 Orchestrator-Workers
def _brief(goal, **changes):
    brief = {"goal": goal, "output_format": "table", "boundaries": "docs/ only",
             "max_calls": 5}
    return {k: v for k, v in (brief | changes).items() if v is not None}


def _worker_ok(instruction, brief):
    return json.dumps({"summary": "done", "artifact": "ref://1"})


def test_ch06_workers_receive_their_brief_not_the_whole_task():
    planner = ScriptedLLM(json.dumps([_brief("a"), _brief("b")]), "final")
    seen = []

    def worker(instruction, brief):
        seen.append(brief)
        return _worker_ok(instruction, brief)

    assert bl.orchestrate(planner, worker, "THE WHOLE TASK") == "final"
    assert len(seen) == 2 and all("THE WHOLE TASK" not in brief for brief in seen)


def test_ch06_synthesis_sees_summaries_and_references():
    planner = ScriptedLLM(json.dumps([_brief("a")]), "final")
    bl.orchestrate(planner, _worker_ok, "task")
    report = json.loads(planner.calls[-1][1])
    assert report == {"task": "task",
                      "results": [{"summary": "done", "artifact": "ref://1"}]}


def test_ch06_plan_wider_than_the_limit_escalates_before_any_worker_runs():
    wide = json.dumps([_brief(str(i)) for i in range(bl.MAX_WORKERS + 1)])
    called = []
    with pytest.raises(EscalationNeeded, match="1-5 subtasks"):
        bl.orchestrate(ScriptedLLM(wide, wide, wide),
                       lambda i, b: called.append(b), "task")
    assert called == []


def test_ch06_vague_brief_is_rejected():
    vague = json.dumps([_brief("a"), _brief("b", boundaries=None)])
    with pytest.raises(EscalationNeeded, match="1 brief"):
        bl.orchestrate(ScriptedLLM(vague, vague, vague), _worker_ok, "task")


def test_ch06_non_json_plan_is_retried():
    planner = ScriptedLLM("Here is my plan:", json.dumps([_brief("a")]), "final")
    assert bl.orchestrate(planner, _worker_ok, "task") == "final"


def test_ch06_worker_dump_without_reference_escalates():
    planner = ScriptedLLM(json.dumps([_brief("a")]))
    with pytest.raises(EscalationNeeded, match="artifact"):
        bl.orchestrate(planner, lambda i, b: '{"summary": "40 pages of text"}', "task")


# ----------------------------------------------------------- ch. 7 Evaluator-Optimizer
RUBRIC = {"facts": 4, "length": 4}


def _review(facts, length):
    return json.dumps({"facts": {"score": facts, "finding": "fix facts"},
                       "length": {"score": length, "finding": "fix length"}})


def test_ch07_accepted_in_round_one_costs_one_generation():
    generator, evaluator = ScriptedLLM("v1"), ScriptedLLM(_review(5, 4))
    assert bl.refine(generator, evaluator, "t", RUBRIC) == ("v1", "accepted")
    assert len(generator.calls) == 1


def test_ch07_findings_steer_the_next_round():
    generator = ScriptedLLM("v1", "v2")
    evaluator = ScriptedLLM(_review(2, 5), _review(5, 5))
    assert bl.refine(generator, evaluator, "t", RUBRIC) == ("v2", "accepted")
    assert json.loads(generator.calls[0][1])["findings"] == []
    assert json.loads(generator.calls[1][1])["findings"] == ["facts: fix facts"]


def test_ch07_plateau_stops_early_and_keeps_the_best():
    generator = ScriptedLLM("v1", "v2", "v3")
    evaluator = ScriptedLLM(_review(3, 3), _review(3, 2), _review(5, 5))
    assert bl.refine(generator, evaluator, "t", RUBRIC) == ("v1", "plateau")
    assert len(generator.calls) == 2                  # round 3 was never paid for


def test_ch07_hard_limit_returns_best_with_a_status():
    generator = ScriptedLLM("v1", "v2", "v3", "v4")
    evaluator = ScriptedLLM(_review(1, 1), _review(2, 1), _review(2, 2), _review(5, 5))
    assert bl.refine(generator, evaluator, "t", RUBRIC) == ("v3", "limit")
    assert len(generator.calls) == 3


def test_ch07_judge_must_not_be_the_author():
    model = ScriptedLLM("v1")
    with pytest.raises(ValueError):
        bl.refine(model, model, "t", RUBRIC)
    assert model.calls == []


def test_ch07_skipped_criterion_fails_loudly():
    evaluator = ScriptedLLM('{"facts": {"score": 5, "finding": ""}}')
    with pytest.raises(KeyError):
        bl.refine(ScriptedLLM("v1"), evaluator, "t", RUBRIC)


# ---------------------------------------------------------- ch. 8 The ReAct agent loop
def _act(tool, **args):
    return json.dumps({"thought": "t", "tool": tool, "args": args})


ANSWER = '{"thought": "done", "answer": 42}'


def test_ch08_answer_ends_the_loop():
    assert bl.react(ScriptedLLM(ANSWER), {}, "goal") == ("ok", 42, [])


def test_ch08_trace_keeps_thought_action_observation_and_is_fed_back():
    llm = ScriptedLLM(_act("add", a=2, b=3), ANSWER)
    status, answer, trace = bl.react(llm, {"add": lambda a, b: a + b}, "goal")
    assert trace == [{"thought": "t", "action": {"add": {"a": 2, "b": 3}},
                      "observation": "5"}]
    assert json.loads(llm.calls[1][1])["trace"] == trace


def test_ch08_unknown_tool_is_a_meaningful_observation():
    llm = ScriptedLLM(_act("delete_all"), ANSWER)
    _, _, trace = bl.react(llm, {"add": None, "read": None}, "goal")
    assert trace[0]["observation"] == (
        "error: no tool 'delete_all'; available: ['add', 'read']")


def test_ch08_tool_error_is_an_observation_not_silence():
    def read(path):
        raise FileNotFoundError(f"{path} not found")

    llm = ScriptedLLM(_act("read", path="a.txt"), ANSWER)
    status, _, trace = bl.react(llm, {"read": read}, "goal")
    assert status == "ok" and trace[0]["observation"] == "error: a.txt not found"


def test_ch08_step_limit_ends_the_loop_with_a_status_and_the_trace():
    llm = ScriptedLLM(*[_act("noop")] * 10)
    status, answer, trace = bl.react(llm, {"noop": lambda: "same"}, "goal", max_steps=4)
    assert (status, answer) == ("budget_exhausted", None)
    assert len(trace) == len(llm.calls) == 4


def test_ch08_observation_is_bounded():
    llm = ScriptedLLM(_act("dump"), ANSWER)
    _, _, trace = bl.react(llm, {"dump": lambda: "x" * 10_000}, "goal",
                           max_observation=100)
    assert len(trace[0]["observation"]) == 100


@pytest.mark.parametrize("reply", ["Sure! I will read it.", "[1, 2, 3]", "42", ""])
def test_ch08_a_malformed_reply_costs_a_step_and_does_not_end_the_run(reply):
    llm = ScriptedLLM(reply, ANSWER)
    status, answer, trace = bl.react(llm, {"read": None}, "goal")
    assert (status, answer) == ("ok", 42) and len(trace) == 1
    assert trace[0]["observation"] == (
        "error: no tool '<unreadable reply>'; available: ['read']")


# --------------------------------------------- exact boundaries (second review pass)
def test_ch03_seven_sections_pass_and_eight_do_not():
    seven = json.dumps({"sections": [f"s{i}" for i in range(7)]})
    eight = json.dumps({"sections": [f"s{i}" for i in range(8)]})
    assert bl.outline_gate(TASK, seven) is None
    assert bl.outline_gate(TASK, eight) == "expected 2-7 sections"


def test_ch04_confidence_exactly_at_the_minimum_is_enough():
    ask, cheap, flagship, escalated = _router()
    assert ask(lambda r: ("faq", 0.8), "hours?") == "cheap answer" and escalated == []


def test_ch05_exactly_half_is_not_a_majority():
    replies = iter(["a", "a", "b", "b"])
    with pytest.raises(EscalationNeeded, match="no majority"):
        bl.vote(lambda i, d: next(replies), "q", "d", n=4)


def test_ch07_an_equal_score_is_a_plateau():
    generator = ScriptedLLM("v1", "v2", "v3")
    evaluator = ScriptedLLM(_review(3, 3), _review(3, 3), _review(5, 5))
    assert bl.refine(generator, evaluator, "t", RUBRIC) == ("v1", "plateau")
    assert len(generator.calls) == 2


def test_ch08_non_dict_args_becomes_error_observation():
    llm = ScriptedLLM('{"thought": "t", "tool": "add", "args": [1, 2]}', ANSWER)
    status, answer, trace = bl.react(llm, {"add": lambda a, b: a + b}, "goal")
    assert (status, answer) == ("ok", 42)
    assert trace[0]["observation"] == "error: tool 'args' must be a JSON object"
