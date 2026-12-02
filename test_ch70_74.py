"""Chapters 70-74: every boundary a chapter claims is a test here."""
import random

import pytest

import ch70_priced_allocation as ch70
import ch71_commons_governance as ch71
import ch72_incentive_contracts as ch72
import ch73_contract_net as ch73
import ch74_credit_assignment as ch74
from common import EscalationNeeded


# -------------------------------------------------------------- ch. 70 Priced allocation
def test_ch70_measured_bids_win_over_declared_and_declared_are_rectified():
    assert ch70.bid(measured=7.0, declared=99.0) == 7.0
    assert ch70.bid(declared=40.0, calibration=0.25) == 10.0


def test_ch70_winners_pay_the_best_losing_bid_and_losers_pay_nothing():
    budgets = {"a": 100.0, "b": 100.0, "c": 100.0}
    winners, price = ch70.clear(2, {"a": 9.0, "b": 5.0, "c": 3.0}, budgets)
    assert (winners, price) == (["a", "b"], 3.0)
    assert budgets == {"a": 97.0, "b": 97.0, "c": 100.0}


def test_ch70_no_contention_means_zero_price():
    budgets = {"a": 10.0}
    assert ch70.clear(3, {"a": 9.0}, budgets) == (["a"], 0.0) and budgets == {"a": 10.0}


def test_ch70_a_bid_cannot_exceed_the_budget_behind_it():
    budgets = {"rich": 50.0, "broke": 1.0}
    winners, price = ch70.clear(1, {"rich": 5.0, "broke": 1000.0}, budgets)
    assert winners == ["rich"] and price == 1.0


def test_ch70_overbidding_and_underbidding_never_beat_the_true_value():
    others = {"b": 6.0, "c": 4.0}
    value = 8.0

    def utility(my_bid):
        budgets = {"a": 100.0, "b": 100.0, "c": 100.0}
        winners, price = ch70.clear(1, {"a": my_bid, **others}, budgets)
        return value - price if "a" in winners else 0.0

    honest = utility(value)
    assert all(utility(lie) <= honest for lie in (0.0, 3.0, 5.9, 6.1, 7.0, 20.0, 99.0))


# ------------------------------------------------------------- ch. 71 Commons governance
def _pool():
    return ch71.new_pool("api", "platform", capacity=100, quotas={"t1": 60, "t2": 60},
                         reserve=20)


def test_ch71_every_draw_is_attributed():
    pool = _pool()
    ch71.draw(pool, "t1", 5)
    ch71.draw(pool, "t2", 7, service="interactive")
    assert pool["ledger"] == [("t1", "batch", 0, 5), ("t2", "interactive", 0, 7)]
    assert pool["used"] == {"t1": 5, "t2": 7} and pool["left"] == 88


def test_ch71_retries_are_taxed_progressively_and_the_third_is_refused():
    pool = _pool()
    assert [ch71.draw(pool, "t1", 4, retry=r) for r in (0, 1, 2)] == [4, 8, 16]
    with pytest.raises(ch71.Throttled, match="backoff"):
        ch71.draw(pool, "t1", 4, retry=3)


def test_ch71_quota_is_per_tenant():
    pool = _pool()
    ch71.draw(pool, "t1", 60, service="interactive")
    with pytest.raises(ch71.Throttled, match="t1 is over its quota"):
        ch71.draw(pool, "t1", 1, service="interactive")
    assert ch71.draw(pool, "t2", 1, service="interactive") == 1


def test_ch71_at_exhaustion_the_written_policy_protects_interactive_traffic():
    pool = _pool()
    ch71.draw(pool, "t1", 50)
    ch71.draw(pool, "t2", 30)                      # 20 left: the reserve
    with pytest.raises(ch71.Throttled, match="reserved for interactive"):
        ch71.draw(pool, "t2", 1)
    assert ch71.draw(pool, "t2", 20, service="interactive") == 20
    with pytest.raises(ch71.Throttled):
        ch71.draw(pool, "t1", 1, service="interactive")


# ------------------------------------------------------------ ch. 72 Incentive contracts
TERMS = ch72.contract("g", lambda run: run["closed"], lambda run: "refund(" in run["calls"],
                      "close without paying")


@pytest.mark.parametrize("closed, calls, expected", [
    (True, "refund(40)", 1.0), (True, "", 0.0), (False, "refund(40)", 0.0), (False, "", 0.0)])
def test_ch72_outcome_counts_only_with_its_paired_process_measure(closed, calls, expected):
    assert ch72.score({"closed": closed, "calls": calls}, TERMS) == expected


def test_ch72_the_audit_exposes_a_proxy_that_can_be_gamed():
    gamed = {"closed": True, "calls": "", "truth": False}
    real = {"closed": True, "calls": "refund(1)", "truth": True}
    naive = ch72.contract("g", lambda run: run["closed"], lambda run: True, "s")
    runs = [gamed, real, gamed, real]
    assert ch72.audit_gap(runs, naive, lambda run: run["truth"], every=1) == 0.5
    assert ch72.audit_gap(runs, TERMS, lambda run: run["truth"], every=1) == 0.0


def test_ch72_the_audit_reads_a_sample():
    seen = []
    ch72.audit_gap(list(range(10)), ch72.contract("g", bool, bool, "s"),
                   lambda run: seen.append(run) or True, every=5)
    assert seen == [0, 5]


# ------------------------------------------------------------------ ch. 73 Contract Net
TASK = {"id": "t", "deadline": 10}


def _bidder(cost, done_by=5, drops_by=0):
    return lambda task, round_no: {"cost": cost - drops_by * (round_no - 1),
                                   "done_by": done_by, "note": ""}


def test_ch73_cheapest_valid_bid_wins_and_the_award_is_recorded():
    awards, load = {}, {"a": 0, "b": 0}
    winner, offer, round_no = ch73.contract_net(TASK, {"a": _bidder(30), "b": _bidder(20)},
                                                50, awards, load)
    assert (winner, offer["cost"], round_no) == ("b", 20, 1)
    assert awards == {"t": "b"} and load == {"a": 0, "b": 1}


def test_ch73_the_same_task_cannot_be_awarded_twice():
    awards = {"t": "b"}
    with pytest.raises(EscalationNeeded, match="already awarded to b"):
        ch73.contract_net(TASK, {"a": _bidder(1)}, 50, awards, {"a": 0})


def test_ch73_bids_over_the_reservation_value_late_or_from_a_loaded_bidder_are_out():
    bidders = {"dear": _bidder(99), "late": _bidder(5, done_by=11), "busy": _bidder(1),
               "ok": _bidder(40)}
    load = {"dear": 0, "late": 0, "busy": 3, "ok": 0}
    assert ch73.contract_net(TASK, bidders, 50, {}, load)[0] == "ok"


def test_ch73_rounds_are_bounded_and_bidders_may_revise_within_them():
    calls = []

    def stubborn(task, round_no):
        calls.append(round_no)
        return {"cost": 99, "done_by": 1, "note": ""}

    with pytest.raises(EscalationNeeded, match="in 3 rounds"):
        ch73.contract_net(TASK, {"s": stubborn}, 50, {}, {"s": 0})
    assert calls == [1, 2, 3]
    winner, offer, round_no = ch73.contract_net(TASK, {"r": _bidder(70, drops_by=15)}, 50,
                                                {}, {"r": 0})
    assert (offer["cost"], round_no) == (40, 3)


# -------------------------------------------------------------- ch. 74 Credit assignment
def test_ch74_shares_add_up_to_the_joint_value():
    agents = ["researcher", "writer", "checker"]
    shares = ch74.shapley(agents, ch74.value)
    assert sum(shares.values()) == pytest.approx(ch74.value(frozenset(agents)))


def test_ch74_an_agent_that_adds_nothing_gets_nothing_and_equals_get_equal():
    def value(team):
        return 1.0 if {"a", "b"} <= team else 0.0

    shares = ch74.shapley(["a", "b", "idle"], value)
    assert shares == pytest.approx({"a": 0.5, "b": 0.5, "idle": 0.0})


def test_ch74_prevention_earns_credit_although_it_produces_no_output():
    shares = ch74.shapley(["researcher", "writer", "checker"], ch74.value)
    assert shares["checker"] > shares["researcher"] > 0


def test_ch74_sampling_approaches_the_exact_value():
    agents = ["researcher", "writer", "checker"]
    exact = ch74.shapley(agents, ch74.value)
    approx = ch74.sampled_shapley(agents, ch74.value, random.Random(3), samples=600)
    assert approx == pytest.approx(exact, abs=0.03)


def test_ch74_a_fixed_budget_is_split_by_the_shares():
    assert ch74.settle(90, {"a": 0.2, "b": 0.1}) == {"a": 60.0, "b": 30.0}


# ------------------------------------------------------------ added by the code review
def test_ch72_an_audit_needs_runs():
    with pytest.raises(ValueError):
        ch72.audit_gap([], TERMS, lambda run: True)


def test_ch74_no_joint_value_no_payout():
    assert ch74.settle(100, {"a": 0.0, "b": 0.0}) == {"a": 0.0, "b": 0.0}


# --------------------------------------------- exact boundaries (second review pass)
def test_ch70_as_many_bidders_as_slots_is_no_contention():
    budgets = {"a": 10.0, "b": 10.0}
    assert ch70.clear(2, {"a": 5.0, "b": 3.0}, budgets) == (["a", "b"], 0.0)
    assert budgets == {"a": 10.0, "b": 10.0}


def test_ch73_a_bid_exactly_at_the_reservation_value_and_the_deadline_is_valid():
    winner, _, _ = ch73.contract_net(TASK, {"edge": _bidder(50, done_by=10)}, 50, {},
                                     {"edge": 0})
    assert winner == "edge"


def test_ch74_sampled_shares_add_up_to_the_joint_value_too():
    agents = ["researcher", "writer", "checker"]
    shares = ch74.sampled_shapley(agents, ch74.value, random.Random(9), samples=50)
    assert sum(shares.values()) == pytest.approx(ch74.value(frozenset(agents)), abs=1e-9)
