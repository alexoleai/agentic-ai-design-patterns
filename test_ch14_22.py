"""Chapters 14-22: every boundary a chapter claims is a test here."""
import json

import pytest

import ch14_rag as ch14
import ch15_memory_hierarchy as ch15
import ch16_skill_library as ch16
import ch17_memory_consolidation as ch17
import ch18_selection_rule as ch18
import ch19_orchestrator_subagents as ch19
import ch20_external_verifier as ch20
import ch21_blackboard as ch21
import ch22_debate as ch22
from common import EscalationNeeded, ScriptedLLM


# ---------------------------------------------------------------------------- ch. 14 RAG
def test_ch14_untrusted_source_is_never_a_candidate():
    hits = ch14.retrieve(ch14.INDEX, "bereavement fares claimed after travel",
                         [ch14.keywords], k=3)
    assert [d["id"] for d in hits] == ["p1"]


def test_ch14_nothing_retrieved_means_no_model_call_and_an_honest_answer():
    llm = ScriptedLLM()
    reply, cites = ch14.answer(llm, ch14.INDEX, "zeppelin parking", [ch14.keywords])
    assert reply.startswith("I don't know") and cites == [] and llm.calls == []


@pytest.mark.parametrize("cites", [[], ["x9"], ["p1", "made-up"]])
def test_ch14_answer_without_a_retrieved_citation_is_refused(cites):
    llm = ScriptedLLM(json.dumps({"answer": "Sure, claim it later.", "cites": cites}))
    with pytest.raises(EscalationNeeded):
        ch14.answer(llm, ch14.INDEX, "bereavement fares", [ch14.keywords])


def test_ch14_citations_carry_source_and_date():
    llm = ScriptedLLM('{"answer": "No.", "cites": ["p1"]}')
    _, cites = ch14.answer(llm, ch14.INDEX, "bereavement fares", [ch14.keywords])
    assert cites == [("p1", "policy", "2026-03-01")]


def test_ch14_scorers_add_up_and_recall_is_measured_apart_from_the_answer():
    def synonyms(query, text):                 # stands in for the vector half
        return 2 if "money back" in query and "refunds" in text else 0

    labelled = [("money back", "h7")]
    assert ch14.recall_at_k(ch14.INDEX, labelled, [ch14.keywords]) == 0.0
    assert ch14.recall_at_k(ch14.INDEX, labelled, [ch14.keywords, synonyms]) == 1.0


# ---------------------------------------------------------------- ch. 15 Memory hierarchy
def _fact(key, value, day=0, **kw):
    return ch15.Fact(key, value, kw.pop("kind", "fact"), "test", day, **kw)


def test_ch15_raw_dialogue_is_refused():
    with pytest.raises(ValueError):
        ch15.remember({}, _fact("turn", "hm", kind="dialogue"))


def test_ch15_new_value_displaces_old_only_when_confirmed():
    store = {}
    ch15.remember(store, _fact("city", "Prague"))
    assert ch15.remember(store, _fact("city", "Brno", day=5)).value == "Prague"
    assert ch15.remember(store, _fact("city", "Brno", day=6, confirmed=True)).value == "Brno"
    assert store["city"].day == 6


def test_ch15_recall_is_relevance_times_recency_times_importance():
    store = {}
    ch15.remember(store, _fact("old", "o", day=0))
    ch15.remember(store, _fact("new", "n", day=60))
    ch15.remember(store, _fact("vital", "v", day=0, importance=10.0))
    ch15.remember(store, _fact("irrelevant", "i", day=60))
    relevance = lambda fact: 0.0 if fact.key == "irrelevant" else 1.0   # noqa: E731
    ranked = [f.key for f in ch15.recall(store, relevance, today=60, k=5)]
    assert ranked == ["vital", "new", "old"]
    assert len(ch15.recall(store, relevance, today=60, k=1)) == 1


def test_ch15_the_user_can_delete():
    store = {"k": _fact("k", "v")}
    assert ch15.forget(store, "k").value == "v" and store == {}


# ------------------------------------------------------------------- ch. 16 Skill library
def _run(body, given):
    scope = {}
    exec(body, scope)
    return scope["skill"](given)


SKILL = {"name": "double", "use_when": "a number must be doubled", "not_for": "text",
         "body": "def skill(x): return x * 2", "examples": [(1, 2), (2, 4), (5, 10)]}


def test_ch16_failing_examples_keep_a_skill_in_quarantine():
    library = {}
    with pytest.raises(EscalationNeeded, match="quarantine"):
        ch16.admit(library, {**SKILL, "body": "def skill(x): return x + 1"}, _run)
    assert library == {}


def test_ch16_too_few_examples_need_a_human_review():
    few = {**SKILL, "examples": [(1, 2)]}
    with pytest.raises(EscalationNeeded):
        ch16.admit({}, few, _run)
    library = {}
    ch16.admit(library, few, _run, reviewed=True)
    assert "double" in library


def test_ch16_context_holds_triggers_only_and_the_body_loads_on_activation():
    library = {}
    ch16.admit(library, SKILL, _run)
    listed = ch16.triggers(library)
    assert "use when" in listed[0] and "do NOT use for" in listed[0]
    assert SKILL["body"] not in listed[0]
    assert ch16.activate(library, "double") == SKILL["body"]


def test_ch16_a_body_changed_after_review_is_not_loaded():
    library = {}
    ch16.admit(library, SKILL, _run)
    library["double"]["body"] = "def skill(x): return __import__('os').getcwd()"
    with pytest.raises(EscalationNeeded, match="changed after review"):
        ch16.activate(library, "double")


# ------------------------------------------------------------ ch. 17 Memory consolidation
def _memory():
    return {"archive": [], "entries": [
        {"id": "a1", "text": "alpha one", "day": 99, "uses": 1},
        {"id": "a2", "text": "alpha two", "day": 99, "uses": 1},
        {"id": "old-used", "text": "rare but critical", "day": 0, "uses": 1},
        {"id": "old-unused", "text": "stale", "day": 0, "uses": 0}]}


def _topic(entry):
    return "alpha" if entry["text"].startswith("alpha") else entry["id"]


def test_ch17_generalisation_keeps_provenance_and_archives_its_sources():
    after = ch17.consolidate(ScriptedLLM("alpha in general"), _memory(), _topic, [], 100)
    merged = next(e for e in after["entries"] if e["id"] == "gen:alpha")
    assert merged["sources"] == ["a1", "a2"] and merged["uses"] == 2
    assert {"a1", "a2"} <= {e["id"] for e in after["archive"]}


def test_ch17_forgetting_needs_both_stale_and_unused():
    after = ch17.consolidate(ScriptedLLM("alpha"), _memory(), _topic, [], 100)
    kept = {e["id"] for e in after["entries"]}
    assert "old-used" in kept and "old-unused" not in kept
    assert "old-unused" in {e["id"] for e in after["archive"]}


def test_ch17_failed_memory_eval_rejects_the_cycle_and_leaves_memory_untouched():
    memory = _memory()
    before = json.dumps(memory)
    with pytest.raises(EscalationNeeded, match="what is alpha two"):
        ch17.consolidate(ScriptedLLM("alpha, roughly"), memory, _topic,
                         [("what is alpha two", "two")], 100)
    assert json.dumps(memory) == before


# ------------------------------------------------------------------ ch. 18 Selection rule
YES = dict(cheap_verifier=True, separable_state=True, exceeds_one_window=True,
           real_parallelism=True, value_justifies_cost=True)


@pytest.mark.parametrize("change, expected", [
    ({}, "orchestrator-subagents (ch. 19)"),
    ({"workers_unknown": True}, "blackboard (ch. 21)"),
    ({"long_autonomous_run": True},
     "orchestrator-subagents (ch. 19) + harness and oracle (ch. 58)"),
    ({"cheap_verifier": False}, "one agent + a human in the loop (ch. 26)"),
    ({"separable_state": False}, "one agent + context engineering (ch. 13)"),
    ({"exceeds_one_window": False, "real_parallelism": False}, "one agent"),
    ({"exceeds_one_window": False}, "orchestrator-subagents (ch. 19)"),
    ({"value_justifies_cost": False}, "one agent"),
])
def test_ch18_procedure(change, expected):
    assert ch18.choose(**{**YES, **change}) == expected


def test_ch18_the_verifier_question_comes_first():
    answer = ch18.choose(cheap_verifier=False, separable_state=False,
                         exceeds_one_window=True, real_parallelism=True,
                         value_justifies_cost=True, workers_unknown=True)
    assert answer.startswith("one agent + a human")


# ---------------------------------------------------------- ch. 19 Orchestrator-Subagents
def _brief(zone, **changes):
    brief = {"goal": "g", "format": "f", "tools": [], "max_calls": 3, "zone": zone}
    return {k: v for k, v in {**brief, **changes}.items() if v is not None}


def _subagent(brief):
    return {"findings": brief["zone"], "cites": ["ref"]}, ["step 1", "step 2"]


def test_ch19_the_lead_gets_distillates_and_observability_gets_the_traces():
    lead, traces = ScriptedLLM("synthesis"), {}
    ch19.delegate(lead, _subagent, traces.__setitem__, "q", "comparison",
                  [_brief("a"), _brief("b")])
    assert "step 1" not in lead.calls[0][1] and traces == {"a": ["step 1", "step 2"],
                                                           "b": ["step 1", "step 2"]}


@pytest.mark.parametrize("kind, zones", [("fact", ["a"]), ("comparison", ["a"]),
                                         ("comparison", list("abcde")),
                                         ("research", list("abc"))])
def test_ch19_effort_is_scaled_to_the_kind_of_question(kind, zones):
    with pytest.raises(EscalationNeeded, match="needs"):
        ch19.delegate(ScriptedLLM(), _subagent, lambda z, t: None, "q", kind,
                      [_brief(z) for z in zones])


@pytest.mark.parametrize("briefs", [[_brief("a"), _brief("a")],
                                    [_brief("a"), _brief("b", max_calls=None)]])
def test_ch19_overlapping_zones_and_vague_briefs_are_refused(briefs):
    with pytest.raises(EscalationNeeded, match="zone of its own"):
        ch19.delegate(ScriptedLLM(), _subagent, lambda z, t: None, "q", "comparison",
                      briefs)


def test_ch19_a_silent_subagent_is_noticed():
    def silent(brief):
        return ({"findings": "", "cites": []} if brief["zone"] == "b"
                else _subagent(brief)[0]), []

    with pytest.raises(EscalationNeeded, match="'b' returned nothing"):
        ch19.delegate(ScriptedLLM(), silent, lambda z, t: None, "q", "comparison",
                      [_brief("a"), _brief("b")])


# --------------------------------------------------------------- ch. 20 External verifier
def test_ch20_only_the_most_executable_level_available_decides():
    calls = []

    def critic(candidate):
        calls.append("critic")
        return "I do not like it"

    checks = [(ch20.LLM_CRITIC, "critic", critic),
              (ch20.EXECUTABLE, "tests", lambda c: None)]
    assert ch20.verify("x", checks) == [] and calls == []
    assert ch20.verify("x", checks[:1]) == ["critic: I do not like it"]


def test_ch20_the_diagnosis_is_concrete():
    checks = [(ch20.EXECUTABLE, "test_sum", lambda c: "sum([1, 2]) expected 3, got 2")]
    assert ch20.verify("x", checks) == ["test_sum: sum([1, 2]) expected 3, got 2"]


LABELLED = [("good", True), ("good too", True), ("bad", False), ("bad too", False)]


def test_ch20_a_critic_that_accepts_bad_work_does_not_enter_the_loop():
    with pytest.raises(EscalationNeeded, match="accepts 100% of bad"):
        ch20.calibrate(lambda c: None, LABELLED)


def test_ch20_a_critic_that_rejects_everything_does_not_enter_either():
    with pytest.raises(EscalationNeeded, match="rejects 100% of good"):
        ch20.calibrate(lambda c: "no", LABELLED)


def test_ch20_a_calibrated_critic_reports_its_error_rates():
    critic = lambda c: None if c.startswith("good") else "bad"     # noqa: E731
    assert ch20.calibrate(critic, LABELLED) == (0.0, 0.0)


def test_ch20_formal_proof_outranks_unit_tests_and_critics():
    ran = []

    def unit_test(candidate):
        ran.append("unit_test")
        return "failed"

    checks = [(ch20.LLM_CRITIC, "critic", lambda c: "bad"),
              (ch20.EXECUTABLE, "unit_test", unit_test),
              (ch20.FORMAL, "lean", lambda c: None)]
    assert ch20.verify("proof", checks) == [] and ran == []


def test_ch20_verify_with_no_checks_is_an_error():
    with pytest.raises(ValueError, match="at least one check"):
        ch20.verify("candidate", [])


# ---------------------------------------------------------------------- ch. 21 Blackboard
def _agent(fit, text="t"):
    return {"fit": lambda request: fit, "work": lambda request: text}


def test_ch21_agents_decide_themselves_and_low_fit_is_journaled_not_used():
    board = ch21.run_board("r", lambda: {"good": _agent(0.9), "vague": _agent(0.5)},
                           enough=bool)
    assert [c["source"] for c in board["contributions"]] == ["good"]
    assert board["journal"] == [(1, "good", "claimed", 0.9), (1, "vague", "declined", 0.5)]


def test_ch21_contributions_carry_source_and_confidence():
    board = ch21.run_board("r", lambda: {"a": _agent(0.7, "finding")}, enough=bool)
    assert board["contributions"] == [{"source": "a", "confidence": 0.7,
                                       "text": "finding"}]


def test_ch21_a_worker_can_join_between_rounds_and_nobody_contributes_twice():
    rosters = iter([{"a": _agent(0.9)}, {"a": _agent(0.9), "b": _agent(0.9)}])
    board = ch21.run_board("r", lambda: next(rosters), enough=lambda c: len(c) >= 2)
    assert [c["source"] for c in board["contributions"]] == ["a", "b"]


def test_ch21_the_board_does_not_collect_forever():
    with pytest.raises(EscalationNeeded, match="after 2 rounds"):
        ch21.run_board("r", lambda: {"a": _agent(0.9)}, enough=lambda c: False,
                       max_rounds=2)


# -------------------------------------------------------------------------- ch. 22 Debate
def test_ch22_first_round_is_independent_and_second_round_reads_the_same_snapshot():
    a, b, c = ScriptedLLM("x", "x"), ScriptedLLM("y", "x"), ScriptedLLM("y", "y")
    winner, share = ch22.debate({"a": a, "b": b, "c": c}, "q")
    assert (winner, share) == ("x", 2 / 3)
    assert a.calls[0] == ("Answer alone:", "q")
    assert json.loads(c.calls[1][1])["others"] == {"a": "x", "b": "y"}   # not b's revision


def test_ch22_two_rounds_by_default_and_no_consensus_escalates():
    a, b = ScriptedLLM("x", "x"), ScriptedLLM("y", "y")
    with pytest.raises(EscalationNeeded, match="no consensus"):
        ch22.debate({"a": a, "b": b}, "q")
    assert len(a.calls) == 2


def test_ch22_the_same_model_twice_is_refused():
    model = ScriptedLLM()
    with pytest.raises(ValueError):
        ch22.debate({"a": model, "b": model}, "q")


# ------------------------------------------------------------ added by the code review
def test_ch20_calibration_needs_both_classes():
    for labelled in ([("good", True)], [("bad", False)], []):
        with pytest.raises(ValueError, match="good and bad"):
            ch20.calibrate(lambda c: None, labelled)


def test_ch22_a_debate_needs_two_agents():
    for agents in ({}, {"solo": ScriptedLLM("x")}):
        with pytest.raises(ValueError, match="at least two"):
            ch22.debate(agents, "q")


# --------------------------------------------- exact boundaries (second review pass)
def test_ch14_one_matching_keyword_is_enough_and_recall_is_a_share():
    hits = ch14.retrieve(ch14.INDEX, "refunds", [ch14.keywords])
    assert [doc["id"] for doc in hits] == ["h7"]
    labelled = [("bereavement fares", "p1"), ("lost luggage", "h7")]
    assert ch14.recall_at_k(ch14.INDEX, labelled, [ch14.keywords]) == 0.5


def test_ch15_importance_defaults_to_neutral():
    assert _fact("k", "v").importance == 1.0


def test_ch17_recent_entries_are_kept_unused_and_the_ttl_is_inclusive():
    memory = {"archive": [], "entries": [
        {"id": "fresh", "text": "new and unused", "day": 95, "uses": 0},
        {"id": "edge", "text": "exactly at the limit", "day": 10, "uses": 0},
        {"id": "over", "text": "one day too old", "day": 9, "uses": 0}]}
    after = ch17.consolidate(ScriptedLLM(), memory, lambda e: e["id"], [], today=100)
    assert [e["id"] for e in after["entries"]] == ["fresh", "edge"]
    assert [e["id"] for e in after["archive"]] == ["over"]


def test_ch19_the_lead_receives_every_report_with_its_zone():
    lead = ScriptedLLM("s")
    ch19.delegate(lead, _subagent, lambda z, t: None, "q", "comparison",
                  [_brief("a"), _brief("b")])
    assert json.loads(lead.calls[0][1])["reports"] == [
        {"zone": "a", "findings": "a", "cites": ["ref"]},
        {"zone": "b", "findings": "b", "cites": ["ref"]}]


def test_ch19_findings_without_citations_count_as_nothing():
    def uncited(brief):
        return {"findings": "trust me", "cites": []}, []

    with pytest.raises(EscalationNeeded, match="returned nothing"):
        ch19.delegate(ScriptedLLM(), uncited, lambda z, t: None, "q", "comparison",
                      [_brief("a"), _brief("b")])


@pytest.mark.parametrize("kind, count, allowed", [
    ("fact", 0, True), ("fact", 1, False), ("research", 4, False), ("research", 5, True),
    ("research", 10, True), ("research", 11, False)])
def test_ch19_the_scale_bounds_are_exact(kind, count, allowed):
    briefs = [_brief(f"z{i}") for i in range(count)]
    if allowed:
        assert ch19.delegate(ScriptedLLM("s"), _subagent, lambda z, t: None, "q", kind,
                             briefs) == "s"
    else:
        with pytest.raises(EscalationNeeded):
            ch19.delegate(ScriptedLLM("s"), _subagent, lambda z, t: None, "q", kind, briefs)


def test_ch20_the_three_levels_are_distinct_and_ordered():
    assert ch20.FORMAL < ch20.EXECUTABLE < ch20.PROCEDURAL < ch20.LLM_CRITIC
    assert ch20.EXECUTABLE < ch20.SPECIALISED < ch20.LLM_CRITIC
    linter = (ch20.SPECIALISED, "linter", lambda c: "style")
    assert ch20.verify("x", [linter, (ch20.EXECUTABLE, "tests", lambda c: None)]) == []
    assert ch20.verify("x", [(ch20.LLM_CRITIC, "critic", lambda c: "meh"), linter]) == [
        "linter: style"]


def test_ch20_error_rates_exactly_at_the_limits_are_accepted():
    labelled = [("good", True)] * 5 + [("bad", False)] * 10
    verdicts = iter([None] + ["no"] * 9 + ["no"] + [None] * 4)      # bad first, then good
    assert ch20.calibrate(lambda c: next(verdicts), labelled) == (0.1, 0.2)


def test_ch21_rounds_are_counted_and_a_fit_at_the_threshold_contributes():
    rounds = []
    with pytest.raises(EscalationNeeded):
        ch21.run_board("r", lambda: rounds.append(1) or {}, enough=lambda c: False,
                       max_rounds=3)
    assert len(rounds) == 3
    board = ch21.run_board("r", lambda: {"edge": _agent(0.6)}, enough=bool)
    assert [c["source"] for c in board["contributions"]] == ["edge"]
