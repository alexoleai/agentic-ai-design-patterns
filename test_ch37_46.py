"""Chapters 37-46: every boundary a chapter claims is a test here."""
import random

import pytest

import ch37_learning_in_operation as ch37
import ch38_task_prioritization as ch38
import ch39_exploration as ch39
import ch40_confidence_cascade as ch40
import ch41_versioning as ch41
import ch42_drift_monitoring as ch42
import ch43_heuristic_baseline as ch43
import ch44_verifiable_rewards as ch44
import ch45_architecture_spectrum as ch45
import ch46_knowledge_graph as ch46
from common import EscalationNeeded


# ------------------------------------------------------- ch. 37 Learning in operation
def _change(what, delta):
    return {"what": what, "apply": lambda system: system + delta}


def test_ch37_a_change_needs_external_confirmation():
    registry = []
    with pytest.raises(EscalationNeeded, match="no external confirmation"):
        ch37.adopt(registry, "lesson", _change("x", 1), "", lambda s: s, 10)
    assert registry == []


def test_ch37_a_change_that_lowers_the_frozen_eval_is_rejected():
    registry = []
    with pytest.raises(EscalationNeeded, match="lowers the eval: 10 -> 9"):
        ch37.adopt(registry, "prompt", _change("worse", -1), "trace #1", lambda s: s, 10)
    assert registry == []


def test_ch37_adopted_changes_are_versioned_owned_and_reversible():
    registry = []
    system = ch37.adopt(registry, "skill", _change("a", 1), "review", lambda s: s, 10)
    system = ch37.adopt(registry, "prompt", _change("b", 5), "trace", lambda s: s, system)
    assert system == 16 and [e["version"] for e in registry] == [1, 2]
    assert [e["owner"] for e in registry] == ["library curator", "prompt owner"]
    assert ch37.roll_back(registry) == 11 and ch37.roll_back(registry) == 10


# ------------------------------------------------------------ ch. 38 Task prioritization
def _task(name, value=1, urgency=1, cost=1, queued=0, needs=()):
    return {"id": name, "title": name, "value": value, "urgency": urgency, "cost": cost,
            "queued": queued, "needs": list(needs)}


def test_ch38_cost_is_part_of_the_formula():
    cheap, dear = _task("cheap", value=3, cost=1), _task("dear", value=5, cost=10)
    assert ch38.next_task([dear, cheap], set(), now=0)["id"] == "cheap"


def test_ch38_aging_prevents_starvation():
    old = _task("old", queued=0)                   # a stream of fresh, better tasks

    def arriving(now):
        return _task("fresh", value=2, urgency=2, queued=now)

    assert ch38.next_task([old, arriving(5)], set(), now=5)["id"] == "fresh"
    assert ch38.next_task([old, arriving(101)], set(), now=101)["id"] == "old"


def test_ch38_dependencies_gate_readiness():
    blocked = _task("b", value=5, urgency=5, needs=["a"])
    queue = [blocked, _task("a")]
    assert ch38.next_task(queue, set(), now=0)["id"] == "a"
    assert ch38.next_task([blocked], {"a"}, now=0)["id"] == "b"
    assert ch38.next_task([blocked], set(), now=0) is None


@pytest.mark.parametrize("reply, expected", [("4", 4), (" 5 stars", 5), ("9", 5), ("0", 1)])
def test_ch38_the_model_only_rates_one_factor_and_the_rating_is_clamped(reply, expected):
    assert ch38.rate(lambda i, t: reply, _task("t"), "value") == expected


# -------------------------------------------------------------------- ch. 39 Exploration
def test_ch39_no_verifier_no_exploration():
    with pytest.raises(ValueError):
        ch39.explore(lambda lib, d: "g", lambda g, lib: 1, None, {}, budget=5)


def test_ch39_only_verified_results_enter_the_library_and_branches_are_bounded():
    goals = iter(["easy", "impossible", "late"])
    attempts = []

    def attempt(goal, library):
        attempts.append(goal)
        return goal

    library = {}
    dropped = ch39.explore(lambda lib, d: next(goals, None), attempt,
                           lambda goal, result: goal != "impossible", library, budget=10)
    assert library == {"easy": "easy", "late": "late"} and dropped == ["impossible"]
    assert attempts.count("impossible") == 3


def test_ch39_the_total_budget_is_hard_and_known_goals_are_not_redone():
    spent = []
    ch39.explore(lambda lib, d: f"g{len(d)}", lambda g, lib: spent.append(g),
                 lambda goal, result: False, {}, budget=7)
    assert len(spent) == 7
    library = {"known": 1}
    ch39.explore(lambda lib, d: "known", lambda g, lib: spent.append(g),
                 lambda goal, result: True, library, budget=5)
    assert len(spent) == 7


# ------------------------------------------------------------ ch. 40 Confidence cascade
def _tiers(small, large, calls):
    def tier(name, answer):
        def llm(instruction, request):
            calls.append(name)
            return answer
        return name, llm
    return [tier("S", small), tier("L", large)]


def _doubt(answer):
    return None if answer == "good" else "failed the validator"


def test_ch40_an_accepted_cheap_answer_never_reaches_the_expensive_tier():
    calls, trace = [], []
    assert ch40.cascade(_tiers("good", "good", calls), _doubt, "q", trace) == ("good", "S")
    assert calls == ["S"] and trace == [{"tier": "S", "accepted": True, "doubt": None}]


def test_ch40_escalation_is_one_tier_up_and_leaves_a_trace():
    calls, trace = [], []
    assert ch40.cascade(_tiers("bad", "good", calls), _doubt, "q", trace)[1] == "L"
    assert [(e["tier"], e["accepted"]) for e in trace] == [("S", False), ("L", True)]


def test_ch40_no_tier_is_sure_means_a_human_not_the_best_of_the_bad():
    with pytest.raises(EscalationNeeded):
        ch40.cascade(_tiers("bad", "bad", []), _doubt, "q", [])


def test_ch40_share_kept_at_the_cheap_tier():
    trace = []
    for small in ("good", "good", "bad", "good"):
        ch40.cascade(_tiers(small, "good", []), _doubt, "q", trace)
    assert ch40.kept_at(trace, "S") == 0.75


# --------------------------------------------------------------------- ch. 41 Versioning
CONFIG = {part: f"{part}@v1" for part in ch41.PARTS}


@pytest.mark.parametrize("change", [{"model": "m@latest"}, {"model": "m@Stable"},
                                    {"prompt": "support"}])
def test_ch41_aliases_and_unversioned_parts_are_refused(change):
    with pytest.raises(EscalationNeeded, match="floating"):
        ch41.pin({**CONFIG, **change})


def test_ch41_every_part_of_the_vector_is_required():
    with pytest.raises(EscalationNeeded, match="protocol"):
        ch41.pin({k: v for k, v in CONFIG.items() if k != "protocol"})


def test_ch41_the_vector_is_stable_hashable_and_diffable():
    one = ch41.pin(CONFIG)
    same = ch41.pin(dict(reversed(list(CONFIG.items()))))
    other = ch41.pin({**CONFIG, "tools": "tools@v2"})
    assert one == same and ch41.fingerprint(one) == ch41.fingerprint(same)
    assert ch41.fingerprint(one) != ch41.fingerprint(other)
    assert ch41.what_changed(one, other) == {"tools": ("tools@v1", "tools@v2")}
    assert ch41.what_changed(one, same) == {}


# ---------------------------------------------------------------- ch. 42 Drift monitoring
def test_ch42_irreversible_tasks_are_always_sampled():
    tasks = [{"label": "pay", "irreversible": True}] * 50 + \
            [{"label": "faq", "irreversible": False}] * 50
    picked = ch42.sample(tasks, {"*": 0.0}, random.Random(0))
    assert len(picked) == 50 and all(t["irreversible"] for t in picked)


def test_ch42_label_shift_is_a_distance():
    assert ch42.shift(["a"] * 10, ["a"] * 3) == 0.0
    assert ch42.shift(["a"] * 10, ["b"] * 10) == 1.0
    assert ch42.shift(["a"] * 10, ["a"] * 5 + ["b"] * 5) == 0.5


BASE = {"labels": ["a"] * 10, "escalation_rate": 0.1, "judge_pass": 0.9,
        "risky_calls": {("bot", "refund")}}
LIMITS = {"input": 0.2, "behaviour": 2.0, "quality": 0.05}


def test_ch42_a_quiet_window_raises_nothing():
    assert ch42.alerts(BASE, BASE, "me", LIMITS) == []


@pytest.mark.parametrize("change, expected", [
    ({"labels": ["a"] * 5 + ["new"] * 5}, "input drift"),
    ({"escalation_rate": 0.25}, "behaviour drift"),
    ({"judge_pass": 0.8}, "quality drift"),
    ({"risky_calls": {("bot", "refund"), ("bot", "wire")}}, "first use of high-risk tool"),
])
def test_ch42_each_layer_alerts_on_its_own_and_every_alert_has_an_owner(change, expected):
    found = ch42.alerts(BASE, {**BASE, **change}, "on-call", LIMITS)
    assert len(found) == 1 and found[0]["owner"] == "on-call"
    assert found[0]["alert"].startswith(expected)


# -------------------------------------------------------------- ch. 43 Heuristic baseline
def test_ch43_the_baseline_is_an_honest_attempt():
    solved = sum(ch43.regex_baseline(text) == want for text, want in ch43.CASES)
    assert solved == 4


def test_ch43_a_better_agent_still_loses_when_it_misses_the_agreed_margin():
    cases = [(n, n) for n in range(100)]
    agent = (lambda n: n, 5.0)
    weak = (lambda n: n if n < 97 else None, 1.0)
    assert ch43.justified(agent, weak, cases)["ship"] == "baseline"          # +3 points
    assert ch43.justified(agent, weak, cases, min_gain=0.02)["ship"] == "agent"
    report = ch43.justified((agent[0], 50.0), weak, cases, min_gain=0.02)    # 50x cost
    assert report == {"ship": "baseline", "delta_points": 3.0, "cost_ratio": 50.0}


# -------------------------------------------------------------- ch. 44 Verifiable rewards
def test_ch44_advantages_are_relative_to_the_group():
    assert ch44.advantages([1.0, 1.0, 1.0]) == [0.0, 0.0, 0.0]
    up, down = ch44.advantages([1.0, 0.0])
    assert up == 1.0 and down == -1.0


def test_ch44_the_policy_moves_toward_what_the_verifier_passes():
    weights = {"right": 0.0, "wrong": 0.0, "also wrong": 0.0}
    rng = random.Random(5)
    for _ in range(40):
        ch44.training_step(weights, lambda task, a: a == "right", "t", rng)
    assert weights["right"] > 2 and max(weights["wrong"], weights["also wrong"]) < 0


def test_ch44_no_ship_without_the_held_out_eval():
    assert "ship" in ch44.release_gate([0.2, 0.9], 0.8, 0.8)
    with pytest.raises(EscalationNeeded, match="reward hacking"):
        ch44.release_gate([0.2, 0.9], 0.8, 0.7)
    with pytest.raises(EscalationNeeded, match="regression"):
        ch44.release_gate([0.9, 0.5], 0.8, 0.7)


# ----------------------------------------------------------- ch. 45 Architecture spectrum
def _world(alarm_at=None):
    state = {"t": 0}

    def observe():
        return {"t": state["t"], "alarm": state["t"] == alarm_at}

    def act(action):
        state["t"] += 1
        return action
    return observe, act


def test_ch45_the_reflex_interrupts_the_plan_and_the_plan_is_rebuilt():
    observe, act = _world(alarm_at=1)
    plans = []

    def make_plan(observation):
        plans.append(observation["t"])
        return ["a", "b"]

    log = ch45.hybrid([(lambda o: o["alarm"], "brake")], make_plan, observe, act)
    assert log == [("plan", "a"), ("reflex", "brake"), ("plan", "a"), ("plan", "b")]
    assert plans == [0, 2]


def test_ch45_replanning_frequency_is_a_parameter():
    for every, expected in ((1, 3), (2, 2), (99, 1)):
        observe, act = _world()
        plans = []

        def make_plan(observation, plans=plans):
            plans.append(1)
            return ["x"] * (3 - observation["t"])

        ch45.hybrid([], make_plan, observe, act, replan_every=every)
        assert len(plans) == expected


def test_ch45_the_loop_is_bounded():
    observe, act = _world()
    log = ch45.hybrid([(lambda o: True, "panic")], lambda o: ["x"], observe, act,
                      max_steps=5)
    assert log == [("reflex", "panic")] * 5


# ---------------------------------------------------------------- ch. 46 Knowledge graph
def _graph():
    graph = []
    ch46.index(graph, "d1", [("A", "supplies", "B")])
    ch46.index(graph, "d2", [("B", "owns", "C"), ("C", "located_in", "D")])
    return graph


def test_ch46_relations_outside_the_schema_are_refused():
    with pytest.raises(ValueError):
        ch46.index([], "d", [("A", "likes", "B")])


def test_ch46_every_hop_of_a_path_cites_its_source():
    hops = ch46.path(_graph(), "A", "D")
    assert [(e["s"], e["r"], e["o"], e["source"]) for e in hops] == [
        ("A", "supplies", "B", "d1"), ("B", "owns", "C", "d2"), ("C", "located_in", "D", "d2")]


def test_ch46_traversal_is_bounded_and_undirected():
    assert ch46.path(_graph(), "D", "A") is not None
    assert ch46.path(_graph(), "A", "D", max_hops=2) is None
    assert ch46.path(_graph(), "A", "nowhere") is None


def test_ch46_reindexing_one_document_replaces_only_its_edges():
    graph = _graph()
    ch46.index(graph, "d2", [("B", "owns", "C")])
    assert [e["source"] for e in graph] == ["d1", "d2"]
    assert ch46.path(graph, "A", "D") is None and len(ch46.neighbourhood(graph, "B")) == 2


# ------------------------------------------------------------ added by the code review
@pytest.mark.parametrize("reply", ["five", "", "high!", "  "])
def test_ch38_an_unreadable_rating_is_neutral(reply):
    assert ch38.rate(lambda i, t: reply, _task("t"), "value") == 3


def test_ch38_a_free_task_does_not_divide_by_zero():
    assert ch38.priority(_task("free", value=2, urgency=2, cost=0), now=0) == 4.0


def test_ch40_nothing_accepted_yet():
    assert ch40.kept_at([], "S") == 0.0
    assert ch40.kept_at([{"tier": "S", "accepted": False, "doubt": "x"}], "S") == 0.0


def test_ch42_an_empty_window_is_an_alert_not_a_crash_and_not_a_pass():
    found = ch42.alerts(BASE, {**BASE, "labels": []}, "on-call", LIMITS)
    assert found == [{"owner": "on-call", "alert": "no traffic in the window"}]


def test_ch43_a_comparison_needs_cases_and_a_priced_baseline():
    agent = (lambda n: n, 1.0)
    with pytest.raises(ValueError):
        ch43.justified(agent, agent, [])
    with pytest.raises(ValueError):
        ch43.justified(agent, (lambda n: n, 0.0), [(1, 1)])


def test_ch46_the_search_visits_each_entity_once():
    import time
    graph = []
    names = [f"e{i}" for i in range(40)]
    ch46.index(graph, "d", [(a, "supplies", b) for a in names for b in names if a < b])
    started = time.perf_counter()
    assert ch46.path(graph, "e0", "nowhere") is None     # 40**4 paths without `seen`
    assert time.perf_counter() - started < 2.0


# --------------------------------------------- exact boundaries (second review pass)
def test_ch37_a_change_that_leaves_the_eval_equal_is_accepted():
    registry = []
    assert ch37.adopt(registry, "prompt", _change("neutral", 0), "trace", lambda s: 5, 10) == 10
    assert registry[0]["eval"] == (5, 5)


def test_ch41_the_fingerprint_is_twelve_characters():
    assert len(ch41.fingerprint(ch41.pin(CONFIG))) == 12


@pytest.mark.parametrize("change", [{"labels": ["a"] * 3 + ["new"]},
                                    {"escalation_rate": 0.2}, {"judge_pass": 0.5}])
def test_ch42_a_value_exactly_at_its_limit_raises_nothing(change):
    base = {**BASE, "labels": ["a"] * 4, "judge_pass": 0.75}
    limits = {"input": 0.25, "behaviour": 2.0, "quality": 0.25}
    assert ch42.alerts(base, {**base, **change}, "me", limits) == []


def test_ch43_the_margin_is_inclusive_and_the_ratio_is_a_ratio():
    cases = [(n, n) for n in range(4)]
    agent = (lambda n: n, 5.0)
    baseline = (lambda n: n if n else None, 0.5)       # 3 of 4 right, a tenth of the cost
    report = ch43.justified(agent, baseline, cases, min_gain=0.25, max_cost_ratio=10.0)
    assert report == {"ship": "agent", "delta_points": 25.0, "cost_ratio": 10.0}


def test_ch44_the_step_returns_the_mean_reward_and_flat_training_is_a_regression():
    weights = {"right": 0.0}
    assert ch44.training_step(weights, lambda t, a: True, "t", random.Random(0)) == 1.0
    with pytest.raises(EscalationNeeded, match="regression"):
        ch44.release_gate([0.5, 0.5], 0.8, 0.7)


def test_ch45_after_a_reflex_the_replan_counter_starts_again():
    observe, act = _world(alarm_at=0)
    plans = []

    def make_plan(observation):
        plans.append(observation["t"])
        return ["a", "b", "c"]

    ch45.hybrid([(lambda o: o["alarm"], "brake")], make_plan, observe, act,
                replan_every=2, max_steps=6)
    assert plans == [0, 1, 3]
