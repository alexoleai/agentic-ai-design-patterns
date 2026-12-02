"""Chapters 75-86: every boundary a chapter claims is a test here."""
import pytest

import ch75_adaptive_clarification as ch75
import ch76_shadow_execution as ch76
import ch77_record_replay_fork as ch77
import ch78_reconciliation as ch78
import ch79_speculative_tools as ch79
import ch80_async_tool_call as ch80
import ch81_reasoning_effort as ch81
import ch82_fault_injection as ch82
import ch83_child_reaper as ch83
import ch84_spawn_context as ch84
import ch85_validity_cache as ch85
import ch86_attested_delegate as ch86
from ch28_circuit_breaker import BudgetExhausted
from common import EscalationNeeded, FakeClock


# --------------------------------------------------------- ch. 75 Adaptive clarification
def _gap(name="region", scope="staging", consequential=True):
    return {"name": name, "scope": scope, "question": "Which?", "why": "x",
            "consequential": consequential}


def _never(question):
    raise AssertionError("the user must not be asked")


def test_ch75_context_and_earlier_answers_come_before_a_question():
    assert ch75.resolve(_gap(), {"region": "eu"}, {}, {}, _never)[0] == "eu"
    answers = {("region", "staging"): "us"}
    assert ch75.resolve(_gap(), {}, answers, {}, _never) == ("us", "answered earlier")


def test_ch75_a_default_is_used_only_for_routine_choices():
    defaults = {"region": "eu"}
    assert ch75.resolve(_gap(consequential=False), {}, {}, defaults, _never)[0] == "eu"
    asked = []
    ch75.resolve(_gap(consequential=True), {}, {}, defaults,
                 lambda q: asked.append(q) or "us")
    assert len(asked) == 1 and "It decides x." in asked[0]


def test_ch75_an_answer_is_remembered_for_its_scope_only():
    answers, asked = {}, []
    ask = lambda q: asked.append(q) or "eu"                    # noqa: E731
    ch75.resolve(_gap(scope="staging"), {}, answers, {}, ask)
    ch75.resolve(_gap(scope="staging"), {}, answers, {}, ask)
    ch75.resolve(_gap(scope="production"), {}, answers, {}, ask)
    assert len(asked) == 2 and set(answers) == {("region", "staging"),
                                                ("region", "production")}


def test_ch75_no_answer_on_a_consequential_gap_blocks_instead_of_guessing():
    with pytest.raises(EscalationNeeded, match="blocked on 'region'"):
        ch75.resolve(_gap(), {}, {}, {"region": "eu"}, lambda q: None)


# ----------------------------------------------------------------- ch. 76 Shadow execution
def _active(request, act):
    act(f"reply:{request}")
    return "v1"


def test_ch76_only_the_active_version_has_effects():
    executed = []
    result, comparison = ch76.shadow(_active, lambda r, act: act("wire money"), "hi",
                                     executed.append, {"shadow_calls": 5})
    assert result == "v1" and executed == ["reply:hi"]
    assert comparison["candidate"] == ["wire money"] and comparison["agree"] is False


def test_ch76_a_crashing_candidate_cannot_hurt_the_live_path():
    def broken(request, act):
        raise RuntimeError("boom")

    result, comparison = ch76.shadow(_active, broken, "hi", lambda a: None,
                                     {"shadow_calls": 5})
    assert result == "v1" and "candidate failed" in comparison["candidate"][0]


def test_ch76_shadow_work_has_its_own_budget():
    budget, calls = {"shadow_calls": 1}, []
    candidate = lambda r, act: calls.append(r)                 # noqa: E731
    ch76.shadow(_active, candidate, "a", lambda a: None, budget)
    result, comparison = ch76.shadow(_active, candidate, "b", lambda a: None, budget)
    assert calls == ["a"] and result == "v1" and comparison is None


def _comparisons(n, agree=True, candidate=("reply",)):
    return [{"agree": agree, "candidate": list(candidate)}] * n


def test_ch76_promotion_needs_coverage_agreement_and_no_prohibited_action():
    assert "canary" in ch76.promotion_gate(_comparisons(50), prohibited={"wire"})
    for bad in (_comparisons(49), _comparisons(40) + _comparisons(10, agree=False),
                _comparisons(49) + _comparisons(1, candidate=("wire",))):
        with pytest.raises(EscalationNeeded):
            ch76.promotion_gate(bad, prohibited={"wire"})


# -------------------------------------------------------------- ch. 77 Record-replay, fork
def _agent(io):
    return [io("model", "plan"), io("tool", "charge"), io("tool", "notify")]


def _live(effects):
    def live(kind, request):
        effects.append(request)
        return f"{kind}:{request}:{len(effects)}"
    return live


def test_ch77_playback_returns_the_recorded_run_and_touches_nothing():
    effects = []
    run, io = ch77.recording("r1", _live(effects))
    original = _agent(io)
    assert ch77.playback(_agent, run) == original and len(effects) == 3


def test_ch77_an_unrecorded_call_stops_the_replay():
    run, io = ch77.recording("r1", _live([]))
    _agent(io)

    def different(io):
        return [io("model", "plan"), io("tool", "refund")]

    with pytest.raises(EscalationNeeded, match="replay diverged at tool 'refund'"):
        ch77.playback(different, run)


def test_ch77_a_fork_is_a_new_run_and_leaves_history_untouched():
    run, io = ch77.recording("r1", _live([]))
    _agent(io)
    branch = ch77.fork(run, "r1-fork", at=2, diff="notify by SMS instead")
    assert branch["run"] == "r1-fork" and branch["parent"] == "r1"
    assert branch["mode"] == "isolated fork" and len(branch["events"]) == 2
    branch["events"].append("x")
    assert len(run["events"]) == 3


def test_ch77_beyond_the_recording_a_fork_runs_only_a_permitted_simulation():
    effects = []
    run, io = ch77.recording("r1", _live(effects))
    _agent(io)
    branch = ch77.fork(run, "f", at=2, diff="d")
    out = ch77.playback(_agent, branch, then=lambda kind, request: "simulated")
    assert out[2] == "simulated" and len(effects) == 3
    with pytest.raises(EscalationNeeded):
        ch77.playback(_agent, branch)


# ------------------------------------------------------------------ ch. 78 Reconciliation
def _setup(value=1, now=0):
    clock, world = FakeClock(now), {"value": value, "version": 1, "writes": []}
    mandate = {"owner": "me", "expires": 1000, "cancelled": False, "corrections": 0,
               "last": -999}
    desired = {"field": "replicas", "value": 3, "tolerance": 0}

    def correct(gap, version):
        world["writes"].append((gap, version))
        world["value"] += gap

    def tick(owners=None, **kw):
        return ch78.reconcile(desired, lambda: dict(world), correct, clock,
                              owners or {"replicas": "me"}, mandate, **kw)
    return clock, world, mandate, desired, tick


def test_ch78_corrects_toward_the_desired_state_then_rests():
    clock, world, mandate, desired, tick = _setup(value=1)
    assert tick() == "corrected by +2 at version 1" and world["value"] == 3
    assert tick() == "in target" and world["writes"] == [(2, 1)]


def test_ch78_a_field_with_another_owner_is_left_alone():
    clock, world, mandate, desired, tick = _setup()
    with pytest.raises(PermissionError):
        tick(owners={"replicas": "hpa"})
    assert world["writes"] == []


def test_ch78_cooldown_and_tolerance_damp_oscillation():
    clock, world, mandate, desired, tick = _setup(value=1)
    tick()
    world["value"] = 2
    assert tick() == "cooling down"
    clock.advance(31)
    assert tick().startswith("corrected by +1")
    desired["tolerance"] = 1
    world["value"] = 2
    clock.advance(31)
    assert tick() == "in target"


def test_ch78_an_expired_or_cancelled_mandate_stops_acting_and_deletes_nothing():
    clock, world, mandate, desired, tick = _setup(value=0)
    mandate["cancelled"] = True
    assert tick().startswith("mandate ended") and world["writes"] == []
    mandate["cancelled"] = False
    clock.advance(1000)
    assert tick().startswith("mandate ended") and world["value"] == 0


def test_ch78_no_convergence_escalates():
    clock, world, mandate, desired, tick = _setup(value=0)
    for _ in range(2):
        tick(cooldown=0, max_corrections=2)
        world["value"] = 0                         # something keeps undoing it
    with pytest.raises(EscalationNeeded, match="does not converge"):
        tick(cooldown=0, max_corrections=2)


# ---------------------------------------------------------------- ch. 79 Speculative tools
CLASSES = {"read": "read-only", "pay": "effectful"}


def _spec(predicted, actual, budget=None):
    ran, telemetry = [], []
    budget = {"calls": 9} if budget is None else budget
    run = lambda name, args: ran.append((name, args)) or f"{name}!"     # noqa: E731
    cached = ch79.speculate(predicted, CLASSES, run, budget, telemetry)
    result = ch79.resolve(actual, cached, run, budget, telemetry)
    return result, ran, telemetry, budget


def test_ch79_an_exact_hit_serves_the_cached_observation_with_one_execution():
    result, ran, telemetry, _ = _spec(("read", {"id": "A7 "}), ("read", {"id": "a7"}))
    assert result == "read!" and len(ran) == 1
    assert telemetry == [("speculative", "read"), ("hit", "read")]


def test_ch79_a_near_miss_is_a_miss():
    result, ran, telemetry, budget = _spec(("read", {"id": 7}), ("read", {"id": 8}))
    assert [args for _, args in ran] == [{"id": 7}, {"id": 8}]
    assert ("wasted", "read") in telemetry and budget["calls"] == 7


def test_ch79_effectful_tools_are_never_speculated():
    result, ran, telemetry, _ = _spec(("pay", {"eur": 5}), ("pay", {"eur": 5}))
    assert ran == [("pay", {"eur": 5})] and telemetry == [("call", "pay")]


def test_ch79_speculation_cannot_bypass_the_tool_budget():
    with pytest.raises(BudgetExhausted, match="budget spent"):
        _spec(("read", {}), ("read", {}), budget={"calls": 0})


def test_ch79_a_wasted_guess_is_paid_from_the_same_budget():
    with pytest.raises(BudgetExhausted):           # 1 call left: the wrong guess took it
        _spec(("read", {"id": 1}), ("read", {"id": 2}), budget={"calls": 1})
    result, ran, _, budget = _spec(("read", {"id": 1}), ("read", {"id": 1}),
                                   budget={"calls": 1})
    assert result == "read!" and budget == {"calls": 0}      # a hit costs one call


# ----------------------------------------------------------------- ch. 80 Async tool call
def test_ch80_a_pending_task_returns_none_and_keeps_its_handle():
    handles = {}
    task = ch80.start(handles, "a", lambda: "t1", now=0, ttl=10)
    assert ch80.collect(handles, task, lambda t: {"status": "working"}, now=5) is None
    assert handles["t1"] == {"owner": "a", "expires": 10, "cancelled": False}


def test_ch80_a_domain_error_is_an_observation_and_a_protocol_failure_an_exception():
    handles = {}
    ch80.start(handles, "a", lambda: "t1", now=0)
    out = ch80.collect(handles, "t1", lambda t: {"status": "completed", "isError": True,
                                                 "result": "tests failed"}, now=1)
    assert out == {"status": "completed", "observation": "error", "result": "tests failed"}
    ch80.start(handles, "a", lambda: "t2", now=0)
    with pytest.raises(ConnectionError):
        ch80.collect(handles, "t2", lambda t: {"status": "failed", "result": "-32000"}, 1)
    assert handles == {}


def test_ch80_a_cancelled_task_is_still_collected():
    handles, requests = {}, []
    ch80.start(handles, "a", lambda: "t1", now=0)
    ch80.cancel(handles, "t1", requests.append)
    assert requests == ["t1"] and handles["t1"]["cancelled"] is True
    done = ch80.collect(handles, "t1", lambda t: {"status": "completed", "result": "x"}, 1)
    assert done["status"] == "completed" and handles == {}


def test_ch80_handles_have_a_ttl_and_exit_drains_only_its_own():
    handles = {}
    ch80.start(handles, "a", lambda: "t1", now=0, ttl=10)
    ch80.start(handles, "b", lambda: "t2", now=0, ttl=10)
    assert ch80.drain(handles, "a", lambda t: None) == ["t1"]
    assert handles["t2"]["cancelled"] is False
    with pytest.raises(TimeoutError):
        ch80.collect(handles, "t1", lambda t: {"status": "working"}, now=10)
    assert "t1" not in handles


def test_ch80_large_results_stay_out_of_the_context():
    handles = {}
    ch80.start(handles, "a", lambda: "t1", now=0)
    out = ch80.collect(handles, "t1", lambda t: {"status": "completed",
                                                 "result": "x" * 5000}, now=1)
    assert len(out["result"]) == 200


# ---------------------------------------------------------------- ch. 81 Reasoning effort
def _sampler(answers):
    taken = []

    def sample(step, n):
        start = len(taken)
        taken.extend([step] * n)
        return answers[start:start + n]
    return sample, taken


def test_ch81_agreement_on_the_probe_stops_there():
    sample, taken = _sampler(["a"] * 8)
    log = []
    assert ch81.decide(sample, "s", log) == "a" and len(taken) == 3
    assert log[0]["mode"] == "probe agreed" and log[0]["agreement"] == 1.0


def test_ch81_scattered_samples_buy_more_and_the_plurality_decides():
    sample, taken = _sampler(["a", "b", "a", "b", "b", "b", "a", "b"])
    log = []
    assert ch81.decide(sample, "s", log) == "b" and len(taken) == 8
    assert log[0]["mode"].startswith("deep") and log[0]["agreement"] == 5 / 8


def test_ch81_there_is_a_floor_next_to_an_irreversible_action():
    sample, taken = _sampler(["a"] * 8)
    log = []
    ch81.decide(sample, "s", log, before_irreversible=True)
    assert len(taken) == 8 and log[0]["mode"] == "deep (floor)"


# ---------------------------------------------------------------- ch. 82 Fault injection
def test_ch82_each_fault_does_what_its_class_says():
    fired = []
    with pytest.raises(ConnectionError):
        ch82.inject(lambda: "reply", "5xx", fired)()
    with pytest.raises(TimeoutError):
        ch82.inject(lambda: "reply", "429", fired)()
    assert ch82.inject(lambda: "reply!", "truncation", fired)() == "rep"
    assert ch82.inject(lambda: "reply", "schema drift", fired)() == {"data": "reply"}
    assert fired == ["5xx", "429", "truncation", "schema drift"]


def test_ch82_an_untriggered_run_is_not_a_pass():
    def agent(llm, tool):
        return llm("q")                            # never touches the tool boundary

    report = ch82.campaign(agent, lambda p: "ok", lambda n: "x", ["5xx"],
                           lambda outcome: True)
    assert report == {"llm/5xx": "FAILED", "tool/5xx": "untriggered"}


def test_ch82_silent_faults_are_the_ones_a_crash_handler_misses():
    def agent(llm, tool):
        try:
            return tool("get").upper()
        except ConnectionError:
            return "DEGRADED"

    report = ch82.campaign(agent, lambda p: "", lambda n: "ok", ["5xx", "schema drift"],
                           lambda outcome: outcome in ("OK", "DEGRADED"))
    assert report["tool/5xx"] == "survived" and report["tool/schema drift"] == "FAILED"


# -------------------------------------------------------------------- ch. 83 Child reaper
def _reap(registry, alive):
    stored, killed = {}, []
    orphans = ch83.reap(registry, alive, "harness",
                        store=lambda c, artifact, parent: stored.update({c: (artifact, parent)}),
                        kill=killed.append, cancel=lambda c: "partial")
    return stored, killed, orphans


def test_ch83_no_spawn_without_a_slot():
    registry = {}
    ch83.register(registry, "c1", "p", slots=1)
    with pytest.raises(EscalationNeeded):
        ch83.register(registry, "c2", "p", slots=1)


def test_ch83_children_of_a_living_parent_are_left_to_it():
    registry = {}
    ch83.register(registry, "c1", "p", slots=4)
    registry["c1"].update(state="exited", artifact="result")
    stored, killed, orphans = _reap(registry, alive={"p"})
    assert stored == {} and "c1" in registry and orphans == {}


def test_ch83_orphan_results_are_stored_with_the_dead_parents_id_never_deleted():
    registry = {}
    for child, state in (("done", "exited"), ("idle", "idle"), ("stuck", "wedged"),
                         ("busy", "running")):
        ch83.register(registry, child, "p", slots=9)
        registry[child].update(state=state, artifact="A" if state == "exited" else None)
    stored, killed, orphans = _reap(registry, alive=set())
    assert stored == {"done": ("A", "p"), "idle": ("partial", "p"), "stuck": (None, "p")}
    assert killed == ["stuck"] and orphans == {"busy": "p"} and list(registry) == ["busy"]


def test_ch83_a_later_pass_collects_the_orphan_that_was_still_running():
    registry = {}
    ch83.register(registry, "busy", "p", slots=9)
    _reap(registry, alive=set())
    registry["busy"].update(state="exited", artifact="late result")
    stored, _, orphans = _reap(registry, alive=set())
    assert stored == {"busy": ("late result", "p")} and registry == {} and orphans == {}


# ------------------------------------------------------------------ ch. 84 Spawn context
PARENT = {"version": 3, "tools": ["db_write"],
          "state": {"a": [1], "b": "x", "secret": "sk"}}


def test_ch84_isolate_project_fork():
    audit = []
    assert ch84.spawn_context(PARENT, "isolate", "t", audit)["context"] == {}
    projected = ch84.spawn_context(PARENT, "project", "t", audit, names=["a"])
    assert projected["context"] == {"a": [1]}
    forked = ch84.spawn_context(PARENT, "fork", "t", audit)
    assert forked["context"] == PARENT["state"]
    assert [e["context_mode"] for e in audit] == ["isolate", "project", "fork"]
    assert audit[1]["inherited"] == ["a"] and audit[2]["parent_version"] == 3


def test_ch84_a_snapshot_is_a_copy_not_a_shared_reference():
    forked = ch84.spawn_context(PARENT, "fork", "t", [])
    forked["context"]["a"].append(2)
    projected = ch84.spawn_context(PARENT, "project", "t", [], names=["a"])
    projected["context"]["a"].append(3)
    assert PARENT["state"]["a"] == [1]


def test_ch84_text_is_inherited_tool_authority_is_not():
    assert ch84.spawn_context(PARENT, "fork", "t", [])["tools"] == []


@pytest.mark.parametrize("mode", ["project", "fork"])
def test_ch84_verifiers_and_children_across_a_boundary_start_isolated(mode):
    audit = []
    with pytest.raises(PermissionError):
        ch84.spawn_context(PARENT, mode, "verify", audit, names=["a"], isolated_role=True)
    assert audit == []


def test_ch84_unknown_mode():
    with pytest.raises(ValueError):
        ch84.spawn_context(PARENT, "share-everything", "t", [])


def test_ch84_workspace_trust_is_never_inherited_even_on_a_fork():
    trusted_parent = {
        "version": 4, "tools": ["shell"],
        "state": {"draft": "ok", "workspace_trusted": True},
    }
    audit = []
    forked = ch84.spawn_context(trusted_parent, "fork", "child", audit)
    projected = ch84.spawn_context(trusted_parent, "project", "child2", audit,
                                   names=["draft", "workspace_trusted"])
    assert forked["workspace_trusted"] is False
    assert "workspace_trusted" not in forked["context"]
    assert projected["workspace_trusted"] is False
    assert "workspace_trusted" not in projected["context"]


# ------------------------------------------------------------------ ch. 85 Validity cache
V1 = {"source": "s@1", "tool": "t@1", "policy": "p@1"}
SCOPE = {"tenant": "a", "resource": "r", "versions": V1}


def _cache():
    cache = []
    ch85.put(cache, "key", "result", SCOPE, valid_until=10, effect_free=True)
    return cache


def _get(cache, scope=SCOPE, now=5, similar=lambda q, k: True):
    stats = {"candidates": 0, "accepted": 0}
    return ch85.get(cache, "query", similar, scope, now, stats), stats


def test_ch85_a_similar_and_valid_entry_is_reused():
    assert _get(_cache()) == ("result", {"candidates": 1, "accepted": 1})


@pytest.mark.parametrize("scope, now", [
    ({**SCOPE, "tenant": "b"}, 5), ({**SCOPE, "resource": "other"}, 5),
    ({**SCOPE, "versions": {**V1, "policy": "p@2"}}, 5), (SCOPE, 11)])
def test_ch85_similarity_alone_never_decides(scope, now):
    assert _get(_cache(), scope, now) == (None, {"candidates": 1, "accepted": 0})


def test_ch85_effects_are_never_cached():
    with pytest.raises(ValueError):
        ch85.put([], "refund", "done", SCOPE, 10, effect_free=False)


def test_ch85_a_source_change_tombstones_at_once():
    cache = _cache()
    v2 = {**V1, "source": "s@2"}
    assert ch85.invalidate(cache, "r", v2) == 1 and ch85.invalidate(cache, "r", v2) == 0
    assert _get(cache) == (None, {"candidates": 0, "accepted": 0})
    assert ch85.invalidate(_cache(), "another resource", v2) == 0


# -------------------------------------------------------------- ch. 86 Attested delegate
def _ledger(**outcomes):
    ledger = {}
    for key, results in outcomes.items():
        delegate, version, skill = key.split("__")
        for ok in results:
            ch86.attest(ledger, delegate, version, skill, ok, cost=1.0)
    return ledger


def test_ch86_the_self_claim_never_enters_the_choice():
    ledger = _ledger(honest__v1__sql=[1] * 9 + [0], boaster__v1__sql=[1, 0] * 5)
    chosen, why = ch86.select(ledger, [("boaster", "v1", 1.0), ("honest", "v1", 0.1)],
                              "sql", "fallback")
    assert chosen == "honest@v1" and "attested" in why


def test_ch86_reputation_is_per_skill_and_cannot_be_laundered():
    ledger = _ledger(star__v1__summarise=[1] * 50)
    assert ch86.select(ledger, [("star", "v1", 1.0)], "legal", "fallback")[0] == "fallback"


def test_ch86_a_new_version_starts_from_zero_evidence():
    ledger = _ledger(a__v1__sql=[1] * 50)
    assert ch86.select(ledger, [("a", "v2", 1.0)], "sql", "fallback") == (
        "fallback", "zero evidence: neutral fallback")


def test_ch86_sparse_evidence_is_not_enough():
    ledger = _ledger(a__v1__sql=[1] * 4)
    assert ch86.select(ledger, [("a", "v1", 1.0)], "sql", "fallback")[0] == "fallback"
    ch86.attest(ledger, "a", "v1", "sql", True, 1.0)
    assert ch86.select(ledger, [("a", "v1", 1.0)], "sql", "fallback")[0] == "a@v1"


def test_ch86_equal_success_goes_to_the_cheaper_delegate():
    ledger = {}
    for _ in range(6):
        ch86.attest(ledger, "dear", "v1", "sql", True, cost=9.0)
        ch86.attest(ledger, "cheap", "v1", "sql", True, cost=1.0)
    candidates = [("dear", "v1", 0.5), ("cheap", "v1", 0.5)]
    assert ch86.select(ledger, candidates, "sql", "fallback")[0] == "cheap@v1"


# ------------------------------------------------------------ added by the code review
def test_ch80_a_clean_result_is_an_ok_observation():
    handles = {}
    ch80.start(handles, "a", lambda: "t1", now=0)
    out = ch80.collect(handles, "t1", lambda t: {"status": "completed", "result": "x"}, 1)
    assert out == {"status": "completed", "observation": "ok", "result": "x"}


def test_ch82_a_misspelt_fault_is_an_error_not_a_silent_pass():
    with pytest.raises(ValueError, match="unknown fault 'trucation'"):
        ch82.inject(lambda: "reply", "trucation", [])()


def test_ch82_a_crash_that_the_fault_did_not_cause_is_not_charged_to_the_fault():
    def agent(llm, tool):
        raise RuntimeError("broken before any call")

    report = ch82.campaign(agent, lambda p: "", lambda n: "", ["5xx"], lambda o: True)
    assert report == {"llm/5xx": "untriggered", "tool/5xx": "untriggered"}


def test_ch83_the_subreapers_own_child_is_collected_too():
    registry = {}
    ch83.register(registry, "own", "harness", slots=4)
    registry["own"].update(state="exited", artifact="result")
    stored, _, orphans = _reap(registry, alive=set())
    assert stored == {"own": ("result", None)} and registry == {} and orphans == {}


# --------------------------------------------- exact boundaries (second review pass)
def test_ch76_agreement_is_judged_on_the_recorded_actions():
    executed = []
    same = lambda request, act: act(f"reply:{request}")           # noqa: E731
    _, comparison = ch76.shadow(_active, same, "hi", executed.append, {"shadow_calls": 1})
    assert comparison["agree"] is True and comparison["active"] == ["reply:hi"]


def test_ch76_agreement_exactly_at_the_minimum_promotes():
    comparisons = _comparisons(95) + _comparisons(5, agree=False)
    assert "canary" in ch76.promotion_gate(comparisons, prohibited=set())


def test_ch80_on_exit_every_own_handle_gets_a_cancel_request():
    handles, requests = {}, []
    ch80.start(handles, "a", lambda: "t1", now=0)
    ch80.start(handles, "a", lambda: "t2", now=0)
    assert ch80.drain(handles, "a", requests.append) == ["t1", "t2"]
    assert requests == ["t1", "t2"] and all(h["cancelled"] for h in handles.values())


def test_ch85_an_entry_is_valid_through_its_last_moment():
    assert _get(_cache(), SCOPE, now=10)[0] == "result"


def test_ch86_the_estimate_is_calibrated_and_cost_is_an_average():
    ledger = _ledger(a__v1__sql=[1] * 9 + [0])
    assert ch86.select(ledger, [("a", "v1", 0.0)], "sql", "f") == (
        "a@v1", "attested success 83% on 'sql'")
    ledger = {}
    for n in range(6):
        ch86.attest(ledger, "few", "v1", "sql", n < 3, cost=3.0)
    for n in range(10):
        ch86.attest(ledger, "many", "v1", "sql", n < 5, cost=2.0)
    candidates = [("few", "v1", 0.0), ("many", "v1", 0.0)]
    assert ch86.select(ledger, candidates, "sql", "f")[0] == "many@v1"


def test_ch80_unknown_handle_raises_key_error():
    handles = {}
    with pytest.raises(KeyError, match="missing-1"):
        ch80.collect(handles, "missing-1", lambda k: {}, now=0)
    with pytest.raises(KeyError, match="missing-2"):
        ch80.cancel(handles, "missing-2", lambda k: None)


def test_ch85_auth_context_isolation_and_version_dict_copy():
    v_mut = {"source": "s@1", "tool": "t@1", "policy": "p@1"}
    cache = []
    s_u1 = {"tenant": "t1", "resource": "r1", "versions": v_mut, "auth_context": "u1"}
    s_u2 = {"tenant": "t1", "resource": "r1", "versions": dict(v_mut), "auth_context": "u2"}
    ch85.put(cache, "q", "secret-u1", s_u1, valid_until=100, effect_free=True)
    v_mut["source"] = "tampered"
    assert _get(cache, {**s_u1, "versions": {"source": "s@1", "tool": "t@1", "policy": "p@1"}})[0] == "secret-u1"
    assert _get(cache, s_u2)[0] is None
