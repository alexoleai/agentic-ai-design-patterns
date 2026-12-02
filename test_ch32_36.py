"""Chapters 32-36: every boundary a chapter claims is a test here."""
import random

import pytest

import ch32_durable_execution as ch32
import ch33_finops as ch33
import ch34_goal_monitoring as ch34
import ch35_exception_handling as ch35
import ch36_agent_protocols as ch36
from common import EscalationNeeded

STEPS = [("a", "A"), ("b", "B"), ("c", "C")]


# ------------------------------------------------------------- ch. 32 Durable execution
def test_ch32_a_crash_after_the_effect_does_not_repeat_the_effect_on_resume():
    effects, ledger, store = [], {}, {}
    gateway = ch32.idempotent(lambda action: effects.append(action) or action, ledger)

    def dies_on_b(key, action):
        result = gateway(key, action)
        if action == "B":
            raise SystemError
        return result

    with pytest.raises(SystemError):
        ch32.run_durably(STEPS, store, "T", dies_on_b)
    assert store["T"]["next"] == 1 and store["T"]["in_flight"] == "T:1"   # written first
    done = ch32.run_durably(STEPS, store, "T", gateway)
    assert [name for name, _ in done] == ["a", "b", "c"] and effects == ["A", "B", "C"]
    assert store["T"]["in_flight"] is None


def test_ch32_a_finished_task_resumes_to_nothing():
    effects, store = [], {}
    gateway = ch32.idempotent(effects.append, {})
    ch32.run_durably(STEPS, store, "T", gateway)
    ch32.run_durably(STEPS, store, "T", gateway)
    assert effects == ["A", "B", "C"]


def test_ch32_tasks_do_not_share_deduplication_keys():
    effects, ledger = [], {}
    gateway = ch32.idempotent(effects.append, ledger)
    ch32.run_durably(STEPS[:1], {}, "T1", gateway)
    ch32.run_durably(STEPS[:1], {}, "T2", gateway)
    assert effects == ["A", "A"] and sorted(ledger) == ["T1:0", "T2:0"]


def test_ch32_a_checkpoint_from_another_schema_is_not_resumed_blindly():
    store = {"T": {"schema": ch32.SCHEMA - 1, "next": 1, "done": []}}
    with pytest.raises(EscalationNeeded, match="schema"):
        ch32.run_durably(STEPS, store, "T", lambda key, action: 1 / 0)


# ------------------------------------------------------------------------ ch. 33 FinOps
def test_ch33_unit_metric_is_per_solved_task():
    calls = [{"task": 1, "cost": 1.0, "solved": True}, {"task": 1, "cost": 1.0, "solved": True},
             {"task": 2, "cost": 2.0, "solved": False}]
    assert ch33.cost_per_solved_task(calls) == 4.0
    assert ch33.cost_per_solved_task(calls[2:]) == float("inf")


def test_ch33_biggest_waste_first_and_ties_go_to_the_cheaper_lever():
    assert ch33.next_lever({"routing": 9.0, "prefix cache": 1.0}) == "routing"
    assert ch33.next_lever({"self-hosting": 5.0, "prefix cache": 5.0}) == "prefix cache"
    assert ch33.next_lever({}) == "prefix cache"


def test_ch33_an_unstable_prefix_kills_the_cache():
    stable = "S" * 90
    assert ch33.cached_share([f"{n}{stable}" for n in "12"]) == 0.0
    assert ch33.cached_share([f"{stable}{n}" for n in "12"]) == pytest.approx(90 / 91)


def test_ch33_a_cache_read_costs_a_tenth():
    assert ch33.input_cost(1000, cached=0.0) == 1000
    assert ch33.input_cost(1000, cached=1.0) == pytest.approx(100)


# --------------------------------------------------------------- ch. 34 Goal monitoring
def _goal(state):
    return {"tasks": {}, "criteria": {"x": lambda: state["x"], "y": lambda: state["y"]}}


def test_ch34_done_is_a_claim_until_the_criteria_pass():
    state = {"x": True, "y": False}
    assert ch34.monitor(_goal(state), [], claims_done=True) == ("rejected", ["y"])
    state["y"] = True
    assert ch34.monitor(_goal(state), [], claims_done=True) == ("accepted", [])


def test_ch34_no_progress_for_n_checks_is_a_stall():
    state, history = {"x": False, "y": False}, []
    verdicts = [ch34.monitor(_goal(state), history)[0] for _ in range(3)]
    assert verdicts == ["in progress", "in progress", "stalled"]


def test_ch34_progress_resets_the_stall():
    state, history = {"x": False, "y": False}, []
    ch34.monitor(_goal(state), history)
    ch34.monitor(_goal(state), history)
    state["x"] = True
    assert ch34.monitor(_goal(state), history) == ("in progress", ["y"])


# ------------------------------------------------------------ ch. 35 Exception handling
def _calls(*outcomes):
    queue, made = iter(outcomes), []

    def call():
        made.append(1)
        outcome = next(queue)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome
    return call, made


def _run(primary, fallback=None, retries=3):
    slept, trace = [], []
    result = ch35.resilient(primary, fallback, slept.append, random.Random(1), trace,
                            retries=retries)
    return result, slept, trace


def test_ch35_transient_errors_are_retried_with_growing_jittered_delays():
    call, made = _calls(ch35.Transient("t"), ch35.Transient("t"), ch35.Transient("t"), "ok")
    result, slept, _ = _run(call)
    assert result == {"result": "ok", "degraded": None} and len(made) == 4
    assert 0.5 <= slept[0] < 1.0 <= slept[1] < 2.0 <= slept[2] < 4.0


def test_ch35_a_permanent_error_is_never_retried():
    call, made = _calls(ch35.Permanent("404"))
    result, slept, _ = _run(call)
    assert len(made) == 1 and slept == [] and result["result"] is None
    assert "could not verify" in result["degraded"]


def test_ch35_the_retry_budget_is_finite_and_the_fallback_is_marked():
    call, made = _calls(*[ch35.Transient("t")] * 10)
    result, slept, trace = _run(call, fallback=lambda: "B", retries=2)
    assert len(made) == 3 and len(slept) == 2
    assert result == {"result": "B", "degraded": "answered from the fallback source"}
    assert trace[-1] == "fallback used"


def test_ch35_a_policy_refusal_escalates_and_is_not_worked_around():
    call, _ = _calls(ch35.PolicyRefusal("no export"))
    fallback_used = []
    with pytest.raises(EscalationNeeded, match="no export"):
        _run(call, fallback=lambda: fallback_used.append(1))
    assert fallback_used == []


# -------------------------------------------------------------- ch. 36 Agent protocols
CARD = {"name": "acme", "skills": ["quote"], "signature": "valid"}
GOOD = {"schema": "quote/2", "state": "completed", "price_eur": 1.5, "valid_days": 7}


def _delegate(reply=GOOD, card=CARD, skill="quote"):
    journal = []
    result = ch36.delegate(card, lambda c: c["signature"] == "valid", lambda r: reply,
                           {"skill": skill}, ch36.CONTRACT, journal)
    return result, journal


def test_ch36_a_conforming_reply_passes_untouched():
    assert _delegate() == (GOOD, [])


@pytest.mark.parametrize("reply, problem", [
    ({**GOOD, "schema": "quote/3"}, "schema quote/3, not quote/2"),
    ({**GOOD, "price_eur": "1,50"}, "price_eur is not float"),
    ({k: v for k, v in GOOD.items() if k != "valid_days"}, "valid_days is not int"),
])
def test_ch36_a_contract_mismatch_degrades_and_is_journaled_as_its_own_class(reply, problem):
    result, journal = _delegate(reply)
    assert result["state"] == "failed" and "broke the contract" in result["degraded"]
    assert journal[0]["class"] == "contract mismatch" and problem in journal[0]["found"]


def test_ch36_an_unverifiable_card_or_an_undeclared_skill_is_refused_before_any_call():
    with pytest.raises(PermissionError):
        _delegate(card={**CARD, "signature": "forged"})
    with pytest.raises(ValueError):
        _delegate(skill="pay")


def test_ch36_the_task_lifecycle_is_a_state_machine():
    task = {"state": "submitted"}
    for state in ("working", "input-required", "working", "completed"):
        task = ch36.advance(task, state)
    for illegal in ("working", "failed", "submitted"):
        with pytest.raises(ValueError):
            ch36.advance(task, illegal)


# ------------------------------------------------------------ added by the code review
def test_ch33_no_prompts_no_cache():
    assert ch33.cached_share([]) == 0.0 and ch33.cached_share(["", ""]) == 0.0


# --------------------------------------------- exact boundaries (second review pass)
def test_ch33_cost_is_divided_by_the_solved_tasks_and_price_scales_the_input():
    calls = [{"task": 1, "cost": 3.0, "solved": True},
             {"task": 2, "cost": 3.0, "solved": True}]
    assert ch33.cost_per_solved_task(calls) == 3.0
    assert ch33.input_cost(1000, cached=0.0, price=2.0) == 2000


def test_ch35_the_trace_names_every_decision():
    call, _ = _calls(ch35.Transient("503"), ch35.Permanent("404"))
    _, _, trace = _run(call)
    assert trace[0].startswith("transient: 503; retry in") and trace[1] == "permanent: 404"
    call, _ = _calls(*[ch35.Transient("503")] * 5)
    _, _, trace = _run(call, retries=1)
    assert trace[-1] == "gave up after 1 retries: 503"


def test_ch36_a_schema_mismatch_is_reported_first():
    _, journal = _delegate({"schema": "quote/9", "state": 1})
    assert journal[0]["found"][0] == "schema quote/9, not quote/2"


def test_ch33_a_lever_with_no_measured_waste_counts_as_zero():
    assert ch33.next_lever({"routing": 0.5}) == "routing"
