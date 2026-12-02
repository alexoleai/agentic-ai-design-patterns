"""Chapters 65-69: every boundary a chapter claims is a test here."""
import pytest

import ch65_lease as ch65
import ch66_wait_for_detection as ch66
import ch67_backpressure as ch67
import ch68_result_vs_diagnostics as ch68
import ch69_progress_watchdog as ch69
from common import EscalationNeeded, FakeClock


# --------------------------------------------------------------------------- ch. 65 Lease
def test_ch65_a_conflict_is_reported_not_blocked_and_the_write_set_is_all_or_nothing():
    leases = ch65.Leases(FakeClock())
    token, _ = leases.acquire("a", ["x", "y"])
    assert leases.acquire("b", ["y", "z"]) == (None, [("y", "a")])
    assert "z" not in leases.held and token == 1


def test_ch65_a_dead_holder_never_keeps_an_artifact_forever():
    clock = FakeClock()
    leases = ch65.Leases(clock, ttl=10)
    leases.acquire("a", ["x"])
    clock.advance(11)
    assert leases.acquire("b", ["x"]) == (2, [])


def test_ch65_the_fence_rejects_a_stale_writer_whose_lease_expired():
    resource = {"fence": 0, "value": None}
    ch65.write(resource, 1, "first")
    ch65.write(resource, 2, "second")
    with pytest.raises(PermissionError, match="stale lease 1"):
        ch65.write(resource, 1, "late")
    assert resource == {"fence": 2, "value": "second"}


def test_ch65_release_and_reacquire_and_tokens_only_grow():
    leases = ch65.Leases(FakeClock())
    first, _ = leases.acquire("a", ["x"])
    again, _ = leases.acquire("a", ["x"])          # the holder may renew
    leases.release("a")
    third, _ = leases.acquire("b", ["x"])
    assert first < again < third


# -------------------------------------------------------------- ch. 66 Wait-for detection
def test_ch66_cycle_found_and_bystanders_left_out():
    waits = {"a": ["b"], "b": ["c"], "c": ["a"], "d": ["a"]}
    assert sorted(ch66.find_cycle(waits)) == ["a", "b", "c"]


def test_ch66_a_tree_of_waits_has_no_cycle():
    assert ch66.find_cycle({"parent": ["c1", "c2"], "c1": [], "c2": ["leaf"]}) is None
    assert ch66.find_cycle({}) is None


def test_ch66_self_wait_and_two_party_wait():
    assert ch66.find_cycle({"a": ["a"]}) == ["a"]
    assert sorted(ch66.find_cycle({"a": ["b"], "b": ["a"]})) == ["a", "b"]


def test_ch66_livelock_is_a_revisit_count_and_is_distinct_from_deadlock():
    ping_pong = [("t", "x"), ("t", "y")] * 3
    assert ch66.find_livelock(ping_pong) == ("t", "x")
    assert ch66.find_livelock([("t", "x"), ("t", "y"), ("t", "z")]) is None


def test_ch66_the_victim_is_the_cheapest_to_restart():
    assert ch66.pick_victim(["a", "b", "c"], {"a": 5, "b": 1, "c": 9}.get) == "b"


# -------------------------------------------------------------------- ch. 67 Backpressure
def test_ch67_a_full_buffer_refuses_and_never_grows():
    buffer = ch67.Buffer(FakeClock(), capacity=2, staleness=60)
    assert [buffer.offer(n) for n in range(4)] == [True, True, False, False]
    assert len(buffer.items) == 2
    assert buffer.take() == 0 and buffer.offer(9) is True     # space frees, producer resumes


def test_ch67_stale_work_is_dropped_and_counted_not_run_late():
    clock = FakeClock()
    buffer = ch67.Buffer(clock, capacity=5, staleness=60)
    buffer.offer("old")
    clock.advance(61)
    buffer.offer("fresh")
    assert buffer.take() == "fresh" and buffer.dropped == 1 and buffer.take() is None


def test_ch67_one_retry_budget_for_the_whole_tree():
    budget = {"retries": 3}
    assert [ch67.may_retry(budget) for _ in range(5)] == [True, True, True, False, False]


def test_ch67_the_planner_is_told_it_was_throttled():
    note = ch67.resume_note(42.4)
    assert note.startswith("[control]") and "42s" in note and "fewer, larger" in note


# -------------------------------------------------------- ch. 68 Result vs diagnostics
def test_ch68_diagnostics_never_reach_the_consumer_but_qualifiers_do():
    reply = ch68.envelope("ok", 42, ["thinking...", "ERROR-looking text"], unit="EUR")
    assert ch68.consume(reply) == (42, {"unit": "EUR"})


@pytest.mark.parametrize("status", ["partial", "refused", "needs_human", "killed",
                                    "budget_exhausted"])
def test_ch68_a_consumer_reads_the_result_only_on_a_status_it_accepts(status):
    reply = ch68.envelope(status, "half a result")
    with pytest.raises(EscalationNeeded, match=status):
        ch68.consume(reply)
    if status == "partial":
        assert ch68.consume(reply, accept=("ok", "partial"))[0] == "half a result"


def test_ch68_status_is_the_closed_vocabulary():
    with pytest.raises(ValueError):
        ch68.envelope("done-ish", 1)


def test_ch68_a_failed_stage_fails_the_chain_and_later_stages_do_not_run():
    ran, log = [], []

    def stage(name, status):
        def run(value):
            ran.append(name)
            return ch68.envelope(status, f"{value}>{name}", [f"{name} note"])
        return name, run

    with pytest.raises(EscalationNeeded, match="stage 'b'"):
        ch68.pipeline([stage("a", "ok"), stage("b", "refused"), stage("c", "ok")], "in", log)
    assert ran == ["a", "b"] and log == ["a: a note", "b: b note"]
    assert ch68.pipeline([stage("a", "ok"), stage("c", "ok")], "in", []) == "in>a>c"


# -------------------------------------------------------------- ch. 69 Progress watchdog
def _descriptor():
    return {"last_beat": 0, "last_progress": 0, "progress": None, "alarms": 0}


def test_ch69_busy_without_progress_is_a_hang_and_the_ladder_escalates():
    descriptor = _descriptor()
    verdicts = []
    for now in (700, 800, 900, 1000):
        ch69.beat(descriptor, now)                 # alive: it beats on every iteration
        verdicts.append(ch69.watch(descriptor, now))
    assert verdicts == [ch69.LADDER[0], ch69.LADDER[1], ch69.LADDER[2], ch69.LADDER[2]]


def test_ch69_a_long_healthy_step_is_not_killed():
    descriptor = _descriptor()
    ch69.beat(descriptor, 500, boundary="checkpoint")
    ch69.beat(descriptor, 1000)
    assert ch69.watch(descriptor, 1000) == "healthy"


def test_ch69_progress_resets_the_alarm_count():
    descriptor = _descriptor()
    ch69.beat(descriptor, 700)
    assert ch69.watch(descriptor, 700) == ch69.LADDER[0]
    ch69.beat(descriptor, 710, boundary="step accepted")
    assert ch69.watch(descriptor, 710) == "healthy" and descriptor["alarms"] == 0


def test_ch69_no_heartbeat_is_dead_whatever_the_progress_token_says():
    descriptor = _descriptor()
    ch69.beat(descriptor, 100, boundary="fresh progress")
    assert ch69.watch(descriptor, 131).startswith("dead")


def test_ch69_spin_detector():
    assert ch69.spinning(["a", "grep", "b", "grep", "c", "grep"]) == "grep"
    assert ch69.spinning(["a", "b", "c", "d"]) is None
    assert ch69.spinning(["grep"] * 3 + list("abcdefghij")) is None    # outside the window


# ------------------------------------------------------------ added by the code review
def test_ch66_a_cycle_is_found_wherever_it_starts():
    assert sorted(ch66.find_cycle({"a": [], "b": ["c"], "c": ["b"]})) == ["b", "c"]
    assert sorted(ch66.find_cycle({"a": ["x", "b"], "b": ["a"], "x": []})) == ["a", "b"]


def test_ch66_the_search_expands_each_agent_once():
    names = [f"n{i:02d}" for i in range(40)]
    dense = {name: names[i + 1:] for i, name in enumerate(names)}    # no cycle
    assert ch66.find_cycle(dense) is None          # 2**39 paths without the visited set
    dense[names[-1]] = [names[0]]
    assert len(ch66.find_cycle(dense)) >= 2


def test_ch66_no_handoffs_no_livelock():
    assert ch66.find_livelock([]) is None


def test_ch69_no_steps_yet_is_not_spinning():
    assert ch69.spinning([]) is None


# --------------------------------------------- exact boundaries (second review pass)
def test_ch65_the_holder_may_write_again_and_a_lease_ends_at_its_expiry():
    resource = {"fence": 0, "value": None}
    ch65.write(resource, 3, "first")
    ch65.write(resource, 3, "second")
    assert resource["value"] == "second"
    clock = FakeClock()
    leases = ch65.Leases(clock, ttl=10)
    leases.acquire("a", ["x"])
    clock.advance(10)
    assert leases.acquire("b", ["x"]) == (2, [])


def test_ch67_work_exactly_at_the_staleness_bound_still_runs():
    clock = FakeClock()
    buffer = ch67.Buffer(clock, capacity=2, staleness=60)
    buffer.offer("edge")
    clock.advance(60)
    assert buffer.take() == "edge" and buffer.dropped == 0


def test_ch69_the_two_timers_are_exact():
    descriptor = _descriptor()
    ch69.beat(descriptor, 0, boundary="start")
    assert ch69.watch(descriptor, 30) == "healthy"         # 30 s without a beat: alive
    ch69.beat(descriptor, 600)
    assert ch69.watch(descriptor, 600) == "healthy"        # 600 s without progress: fine
    ch69.beat(descriptor, 601)
    assert ch69.watch(descriptor, 601) == ch69.LADDER[0]


def test_ch65_release_is_token_scoped_and_ignores_expired_leases():
    clock = FakeClock()
    leases = ch65.Leases(clock, ttl=10)
    t1, _ = leases.acquire("a", ["x"])
    t2, _ = leases.acquire("a", ["y"])
    leases.release("a", token=t1)
    assert "x" not in leases.held and "y" in leases.held
    clock.advance(11)
    leases.acquire("a", ["z"])
    leases.release("a", token=t2)
    assert "z" in leases.held
    with pytest.raises(PermissionError, match="stale lease 0"):
        ch65.write({"fence": 0, "value": None}, 0, "bad")
