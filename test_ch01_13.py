"""Chapters 1, 2 and 9-13: every boundary a chapter claims is a test here."""
import json
from functools import partial

import pytest

import ch01_augmented_llm as ch01
import ch02_complexity_ladder as ch02
import ch09_tool_interface as ch09
import ch10_plan_and_execute as ch10
import ch11_reflexion as ch11
import ch12_self_consistency as ch12
import ch13_context_engineering as ch13
from common import EscalationNeeded, ScriptedLLM


# ------------------------------------------------------------------ ch. 1 Augmented LLM
def test_ch01_every_result_reenters_the_context():
    llm = ScriptedLLM('{"search": "q"}', '{"answer": "done"}')
    assert ch01.augmented(llm, lambda q: "hit", {}, [], "question") == "done"
    assert json.loads(llm.calls[1][1])["context"] == ['{"search": "q"} -> hit']


def test_ch01_tool_failure_comes_back_as_text_not_as_a_crash():
    def broken():
        raise TimeoutError("upstream took 30 s")

    llm = ScriptedLLM('{"tool": "broken"}', '{"answer": "gave up politely"}')
    ch01.augmented(llm, None, {"broken": broken}, [], "question")
    assert "upstream took 30 s" in json.loads(llm.calls[1][1])["context"][0]


def test_ch01_the_model_decides_what_is_stored_and_the_loop_is_bounded():
    memory = []
    llm = ScriptedLLM(*['{"remember": "x"}'] * 3)
    with pytest.raises(EscalationNeeded):
        ch01.augmented(llm, None, {}, memory, "question", max_turns=3)
    assert memory == ["x", "x", "x"] and len(llm.calls) == 3


# -------------------------------------------------------------- ch. 2 Complexity Ladder
CASES = [("a", "A"), ("b", "B")]


def test_ch02_stops_at_the_first_rung_that_passes_and_never_runs_a_higher_one():
    def agent(given):
        raise AssertionError("the agent rung must not run")

    rung, scores = ch02.lowest_rung({"single call": str.upper, "agent": agent}, CASES)
    assert (rung, scores) == ("single call", {"single call": 1.0})


def test_ch02_climbs_only_when_the_lower_rung_misses_the_threshold():
    rung, scores = ch02.lowest_rung({"single call": str.lower, "workflow": str.upper},
                                    CASES)
    assert rung == "workflow" and scores["single call"] == 0.0


def test_ch02_order_is_the_ladder_not_the_order_of_the_dict():
    rung, _ = ch02.lowest_rung({"multi-agent": str.upper, "workflow": str.upper}, CASES)
    assert rung == "workflow"


def test_ch02_no_rung_passes_escalates_with_the_scores():
    with pytest.raises(EscalationNeeded, match="single call"):
        ch02.lowest_rung({"single call": str.lower}, CASES)


# ---------------------------------------------------------- ch. 9 Tool interface design
INDEX = [{"id": f"d{i}", "text": "password reset " * 20} for i in range(5)]
TOOLS = {"search_docs": partial(ch09.search_docs, INDEX)}


def test_ch09_output_is_bounded_and_can_be_continued():
    first = ch09.call_tool(TOOLS, "search_docs", {"query": "password", "limit": 2})
    assert len(first["results"]) == 2 and first["total"] == 5
    assert all(len(r["snippet"]) <= 60 for r in first["results"])
    rest = ch09.call_tool(TOOLS, "search_docs", {"query": "password", "limit": 3,
                                                 "cursor": first["next_cursor"]})
    assert [r["id"] for r in rest["results"]] == ["d2", "d3", "d4"]
    assert rest["next_cursor"] is None


@pytest.mark.parametrize("name, args, hint", [
    ("search", {"query": "password"}, "available: ['search_docs']"),
    ("search_docs", {"q": "password"}, "signature is search_docs(query"),
    ("search_docs", {"query": "pw", "depth": 3}, "unexpected keyword"),
    ("search_docs", {"query": "p"}, "try the key noun"),
])
def test_ch09_every_error_says_what_to_try(name, args, hint):
    assert hint in ch09.call_tool(TOOLS, name, args)["error"]


def test_ch09_the_description_states_when_to_use_and_when_not():
    doc = ch09.search_docs.__doc__
    assert "Use for" in doc and "not for" in doc and "Example:" in doc


# ------------------------------------------------------------- ch. 10 Plan-and-Execute
def _step(name, needs=(), expect="ok"):
    return {"id": name, "do": name, "expect": expect, "needs": list(needs)}


def test_ch10_steps_run_in_dependency_order_with_only_their_inputs():
    plan = [_step("c", ["a", "b"]), _step("b", ["a"]), _step("a")]
    seen = []

    def execute(step, inputs):
        seen.append((step["id"], sorted(inputs)))
        return "ok"

    ch10.plan_and_execute(ScriptedLLM(json.dumps(plan)), execute, lambda p: True, "g")
    assert seen == [("a", []), ("b", ["a"]), ("c", ["a", "b"])]


def test_ch10_unapproved_plan_executes_nothing():
    ran = []
    with pytest.raises(EscalationNeeded, match="not approved"):
        ch10.plan_and_execute(ScriptedLLM(json.dumps([_step("a")])),
                              lambda s, i: ran.append(s), lambda p: False, "g")
    assert ran == []


def test_ch10_no_replan_while_observations_match():
    planner = ScriptedLLM(json.dumps([_step("a"), _step("b", ["a"])]))
    ch10.plan_and_execute(planner, lambda s, i: "ok", lambda p: True, "g")
    assert len(planner.calls) == 1


def test_ch10_dead_plan_is_not_executed_blindly_forever():
    plan = json.dumps([_step("a")])
    planner = ScriptedLLM(plan, plan, plan)
    with pytest.raises(EscalationNeeded, match="3 replans"):
        ch10.plan_and_execute(planner, lambda s, i: "boom", lambda p: True, "g")


def test_ch10_unmet_dependencies_escalate():
    with pytest.raises(EscalationNeeded, match="dead plan"):
        ch10.plan_and_execute(ScriptedLLM(json.dumps([_step("a", ["ghost"])])),
                              lambda s, i: "ok", lambda p: True, "g")


# ----------------------------------------------------------------------- ch. 11 Reflexion
def test_ch11_no_external_signal_no_reflexion():
    with pytest.raises(ValueError):
        ch11.reflexion(ScriptedLLM(), None, "task")


def test_ch11_pass_on_first_attempt_spends_no_reflection_call():
    llm = ScriptedLLM("good")
    assert ch11.reflexion(llm, lambda a: None, "task") == ("good", [])
    assert len(llm.calls) == 1


def test_ch11_the_failure_report_reaches_the_reflection_and_the_lesson_the_retry():
    llm = ScriptedLLM("v1", "lesson one", "v2")
    verdicts = iter(["test_x: expected 7, got -7", None])
    attempt, lessons = ch11.reflexion(llm, lambda a: next(verdicts), "task")
    assert (attempt, lessons) == ("v2", ["lesson one"])
    assert "expected 7, got -7" in llm.calls[1][1]
    assert json.loads(llm.calls[2][1]) == {"task": "task", "lessons": ["lesson one"]}


def test_ch11_attempts_are_capped():
    llm = ScriptedLLM("v1", "l1", "v2", "l2")
    with pytest.raises(EscalationNeeded, match="2 attempts failed; last: nope"):
        ch11.reflexion(llm, lambda a: "nope", "task", max_attempts=2)


# ---------------------------------------------------------------- ch. 12 Self-Consistency
def _sampler(answers):
    replies = iter(json.dumps({"reasoning": str(i), "answer": a})
                   for i, a in enumerate(answers))
    return lambda instruction, question: next(replies)


def test_ch12_majority_wins_and_the_share_is_reported():
    assert ch12.self_consistent(_sampler(["7", " 7", "8"]), "q", n=3) == ("7", 2 / 3)


def test_ch12_no_majority_escalates_or_goes_to_the_fallback():
    with pytest.raises(EscalationNeeded, match="no majority"):
        ch12.self_consistent(_sampler(["a", "b", "c"]), "q", n=3)
    answer = ch12.self_consistent(_sampler(["a", "b", "c"]), "q", n=3,
                                  fallback=lambda q: "human")
    assert answer == ("human", 0.0)


def test_ch12_identical_samples_are_not_a_vote():
    same = '{"reasoning": "r", "answer": "7"}'
    with pytest.raises(EscalationNeeded, match="identical"):
        ch12.self_consistent(lambda i, q: same, "q", n=5)


# --------------------------------------------------------------- ch. 13 Context engineering
CONTEXT = [{"role": "user", "text": "goal"}, {"role": "tool", "text": "x" * 900},
           {"role": "agent", "text": "decided"}, {"role": "user", "text": "next"}]
SUMMARY = '{"decisions": ["d"], "state": "s", "open_questions": ["q"]}'


def test_ch13_below_the_threshold_nothing_is_summarised():
    llm = ScriptedLLM()
    assert ch13.compact(llm, CONTEXT, window=10_000) is CONTEXT and llm.calls == []


def test_ch13_compaction_keeps_the_recent_turns_and_drops_raw_tool_output():
    after = ch13.compact(ScriptedLLM(SUMMARY), CONTEXT, window=1000)
    assert [e["role"] for e in after] == ["summary", "agent", "user"]
    assert "x" * 900 not in json.dumps(after)


@pytest.mark.parametrize("lost", ["decisions", "state", "open_questions"])
def test_ch13_a_summary_that_lost_a_section_is_rejected(lost):
    summary = json.loads(SUMMARY)
    summary[lost] = []
    with pytest.raises(EscalationNeeded, match=lost):
        ch13.compact(ScriptedLLM(json.dumps(summary)), CONTEXT, window=1000)


def test_ch13_load_on_demand_is_bounded():
    assert ch13.load({"big.txt": "y" * 10_000}, "big.txt", max_chars=50) == "y" * 50


# ------------------------------------------------------------ added by the code review
def test_ch02_no_eval_cases_justify_no_rung():
    with pytest.raises(ValueError, match="no eval cases"):
        ch02.lowest_rung({"single call": str.upper}, [])


def test_ch12_a_malformed_sample_loses_its_vote_and_does_not_crash_the_count():
    replies = iter(['{"reasoning": "a", "answer": "7"}', "Sure! The answer is 7.",
                    '{"reasoning": "b", "answer": "7"}', '{"reasoning": "c"}',
                    '{"reasoning": "d", "answer": "7"}'])
    assert ch12.self_consistent(lambda i, q: next(replies), "q") == ("7", 0.6)


def test_ch12_the_majority_is_of_all_samples_not_of_the_readable_ones():
    replies = iter(['{"reasoning": "a", "answer": "7"}', "garbage 1", "garbage 2",
                    '{"reasoning": "b", "answer": "7"}', "garbage 3"])
    with pytest.raises(EscalationNeeded, match="no majority"):
        ch12.self_consistent(lambda i, q: next(replies), "q")


def test_ch12_no_readable_sample_at_all_escalates():
    replies = iter(["a", "b", "c"])
    with pytest.raises(EscalationNeeded, match="no majority"):
        ch12.self_consistent(lambda i, q: next(replies), "q", n=3)


# --------------------------------------------- exact boundaries (second review pass)
def test_ch02_a_score_exactly_at_the_threshold_passes():
    cases = [(str(i), str(i)) for i in range(10)]
    nine_of_ten = lambda given: given if given != "0" else "?"          # noqa: E731
    rung, scores = ch02.lowest_rung({"single call": nine_of_ten, "agent": str}, cases)
    assert rung == "single call" and scores == {"single call": 0.9}


def test_ch09_a_three_character_query_is_long_enough():
    assert "error" not in ch09.call_tool(TOOLS, "search_docs", {"query": "pas"})
    assert "error" in ch09.call_tool(TOOLS, "search_docs", {"query": "pa"})


def test_ch10_exactly_max_replans_are_allowed():
    plan = json.dumps([_step("a")])
    planner = ScriptedLLM(plan, plan, plan)
    outcomes = iter(["boom", "boom", "ok"])
    done = ch10.plan_and_execute(planner, lambda s, i: next(outcomes), lambda p: True, "g")
    assert done == {"a": "ok"} and len(planner.calls) == 3


def test_ch11_a_lesson_is_kept_short():
    llm = ScriptedLLM("v1", "x" * 1000, "v2")
    verdicts = iter(["failed", None])
    _, lessons = ch11.reflexion(llm, lambda a: next(verdicts), "task")
    assert lessons == ["x" * 400]


def test_ch12_exactly_half_is_not_a_majority():
    with pytest.raises(EscalationNeeded, match="no majority"):
        ch12.self_consistent(_sampler(["a", "a", "b", "b"]), "q", n=4)


def test_ch12_one_sample_is_allowed():
    assert ch12.self_consistent(_sampler(["a"]), "q", n=1) == ("a", 1.0)


def test_ch13_compaction_starts_exactly_at_the_threshold():
    size = sum(len(entry["text"]) for entry in CONTEXT)
    after = ch13.compact(ScriptedLLM(SUMMARY), CONTEXT, window=size, threshold=1.0)
    assert after is not CONTEXT
    assert ch13.compact(ScriptedLLM(), CONTEXT, window=size + 1, threshold=1.0) is CONTEXT


def test_ch12_two_identical_samples_are_already_not_a_vote():
    same = '{"reasoning": "r", "answer": "7"}'
    with pytest.raises(EscalationNeeded, match="identical"):
        ch12.self_consistent(lambda i, q: same, "q", n=2)


def test_ch12_one_unreadable_sample_is_no_answer():
    with pytest.raises(EscalationNeeded, match="no majority"):
        ch12.self_consistent(lambda i, q: "not json", "q", n=1)
