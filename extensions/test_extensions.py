"""Tests and mechanical hygiene checks for Appendix B (C1-C5), P87-P90, and Showcase."""
import ast
import io
import re
import subprocess
import sys
from contextlib import redirect_stdout
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for p in (str(ROOT), str(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)

from common import EscalationNeeded, FakeClock                        # noqa: E402
from extensions import (                                             # noqa: E402
    c01_knowledge_retraction as c01,
    c02_evidence_handoff as c02,
    c03_cross_vendor_auditor as c03,
    c04_critic_with_memory as c04,
    c05_multipath_quorum as c05,
    p87_guardian_interceptor as p87,
    p88_governed_fleet_memory as p88,
    p89_trajectory_audit as p89,
    p90_modular_harness_evolution as p90,
    run_extensions,
    showcase_production_agent as showcase,
)

STDLIB = set(sys.stdlib_module_names)
NETWORK = {"socket", "urllib.request", "http.client", "http.server", "requests", "ssl",
           "ftplib", "smtplib"}
MUTABLE = (ast.List, ast.Dict, ast.Set, ast.ListComp, ast.DictComp, ast.SetComp)
MODEL_NAMES = re.compile(r"\b(gpt|claude|gemini|llama|mistral|sonnet|opus|haiku)\b", re.I)
EXT_FILES = tuple(HERE / f"{name}.py" for name in run_extensions.MODULES)


@pytest.mark.parametrize("path", EXT_FILES, ids=lambda p: p.stem)
def test_extension_module_rules(path):
    source = path.read_text()
    tree = ast.parse(source)
    found = re.findall(r"# --- listing: (c\d\d|p\d\d|showcase)[^\n]*\n(.*?)\n# --- end",
                       source, re.S)
    assert len(found) == 1, f"{path.name}: expected exactly one listing region"
    _, text = found[0]
    assert max(map(len, text.splitlines())) <= 88, f"{path.name}: listing line > 88 cols"
    assert max(map(len, source.splitlines())) <= 99, f"{path.name}: file line > 99 cols"
    assert 5 <= len(text.splitlines()) <= 60, f"{path.name}: listing not 5-60 lines"
    assert not MODEL_NAMES.search(source), f"{path.name}: model brand name found"
    for node in ast.walk(ast.parse(text)):
        assert not isinstance(node, ast.Assert), f"{path.name}: assert inside listing"
    for node in ast.walk(tree):
        names = ([a.name for a in node.names] if isinstance(node, ast.Import)
                 else [node.module] if isinstance(node, ast.ImportFrom) else [])
        for name in names:
            root = name.split(".")[0]
            assert (root in STDLIB or root in ("common", "extensions")
                    or re.match(r"ch\d\d_", root)), name
            assert name not in NETWORK
        if isinstance(node, ast.Call) and ast.unparse(node.func) in ("time.sleep", "sleep"):
            raise AssertionError("no extension sleeps")
    for node in tree.body:
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            assert not isinstance(node.value, MUTABLE), "no module-level mutable state"


@pytest.mark.parametrize("path", EXT_FILES, ids=lambda p: p.stem)
def test_extension_demo_is_deterministic_text(path):
    mod = __import__(f"extensions.{path.stem}", fromlist=["demo"])
    first, second = mod.demo(), mod.demo()
    assert first and all(isinstance(line, str) for line in first)
    assert first == second


def test_run_extensions_identical_under_python_dash_O():
    buf = io.StringIO()
    with redirect_stdout(buf):
        run_extensions.main()
    run_o = subprocess.run([sys.executable, "-O", str(HERE / "run_extensions.py")],
                           cwd=ROOT, check=True, capture_output=True, text=True)
    assert buf.getvalue() == run_o.stdout


# ------------------------------------------------------------------ C1 Knowledge retraction
def test_c01_retraction_propagates_and_tombstones_block_checkpoint_resurrection():
    store = {"nodes": {}, "edges": {}, "tombstones": set()}
    c01.add_artifact(store, "src@1", (), "fact", "t1")
    c01.add_artifact(store, "sum@1", ("src@1",), "sum", "t1")
    c01.add_artifact(store, "plan@1", ("sum@1",), "plan", "t1")
    c01.add_artifact(store, "keep@1", (), "ok", "t1")
    snap = {k: dict(v) for k, v in store["nodes"].items()}
    assert c01.retract(store, "src@1") == ["src@1", "sum@1", "plan@1"]
    assert c01.query(store, "t1", "plan@1") is None
    assert c01.restore_checkpoint(store, snap) == ["keep@1"]
    with pytest.raises(ValueError, match="tombstoned"):
        c01.add_artifact(store, "new@1", ("sum@1",), "bad", "t1")
    with pytest.raises(PermissionError):
        c01.query(store, "t2", "keep@1")


# ------------------------------------------------------------------ C2 Evidence handoff
def test_c02_handoff_ignores_self_flag_and_enforces_freshness_scope_and_entailment():
    ev = {"e1": {"content": "cpu=95%", "revoked": False},
          "rev": {"content": "cpu=95%", "revoked": True}}
    entails = lambda claim, docs: any("95%" in d for d in docs)         # noqa: E731
    bad_missing = {"claim": "scale", "evidence_ids": ["none"], "scope": "prod",
                   "observed_at": 90, "ttl": 20, "verified": True}
    assert c02.accept_handoff(bad_missing, ev, "prod", 100, entails)[0] == "revalidate"
    stale = {**bad_missing, "evidence_ids": ["e1"], "observed_at": 10}
    assert "stale observation" in c02.accept_handoff(stale, ev, "prod", 100, entails)[1][0]
    revoked = {**bad_missing, "evidence_ids": ["rev"], "observed_at": 95}
    assert c02.accept_handoff(revoked, ev, "prod", 100, entails)[0] == "revalidate"
    wrong_scope = {**bad_missing, "evidence_ids": ["e1"], "scope": "staging"}
    assert "scope mismatch" in c02.accept_handoff(wrong_scope, ev, "prod", 100, entails)[1][0]
    valid = {**bad_missing, "evidence_ids": ["e1"], "verified": False}
    assert c02.accept_handoff(valid, ev, "prod", 100, entails) == ("accepted", ["cpu=95%"])


# ------------------------------------------------------------------ C3 Cross-vendor auditor
def test_c03_auditor_must_be_distinct_lineage_and_calibrated():
    records = []
    auditors = [
        {"family": "f1", "calibrated": True, "check": lambda c: None},
        {"family": "f2", "calibrated": False, "check": lambda c: None},
    ]
    with pytest.raises(EscalationNeeded):
        c03.audit("f1", "x", auditors, records)
    auditors.append({"family": "f3", "calibrated": True, "check": lambda c: "bad"})
    fam, verdict = c03.audit("f1", "x", auditors, records)
    assert fam == "f3" and verdict == "bad"
    assert records[0]["critic_family"] == "f3"
    labelled = [
        {"generator_family": "f1", "critic_family": "f1", "is_good": False, "passed": True},
        {"generator_family": "f1", "critic_family": "f3", "is_good": False, "passed": False},
    ]
    assert c03.stratified_false_accept_rate(labelled) == {
        "same_family": 1.0, "cross_family": 0.0}


# ------------------------------------------------------------------ C4 Critic with memory
def test_c04_critic_catches_regressions_and_escalates_on_identical_open_rounds():
    state = {"regions": {}, "findings": {}, "history": []}

    def evaluate(region, body):
        return "bug" if "bad" in body else None

    c04.review_round(state, {"a": "bad", "b": "ok"}, evaluate)
    assert state["findings"]["finding:a"]["status"] == "open"
    changed, open_f = c04.review_round(state, {"a": "ok", "b": "ok"}, evaluate)
    assert changed == ["a"] and open_f == []
    assert state["findings"]["finding:a"]["status"] == "fixed"
    c04.review_round(state, {"a": "bad", "b": "ok"}, evaluate)
    assert state["findings"]["finding:a"]["status"] == "regressed"
    with pytest.raises(EscalationNeeded, match="livelock"):
        c04.review_round(state, {"a": "bad", "b": "ok2"}, evaluate)


# ------------------------------------------------------------------ C5 Multipath quorum
def test_c05_quorum_counts_failure_groups_not_raw_sockets():
    good, bad = {"v": 1}, {"v": 2}
    payload, votes, groups = c05.accept_quorum(
        [("r1", "g1", good), ("r2", "g2", bad), ("r3", "g3", good)])
    assert payload == good and (votes, groups) == (2, 3)
    with pytest.raises(PermissionError, match="no strict group majority"):
        c05.accept_quorum([("s1", "shared-proxy", bad), ("s2", "shared-proxy", bad),
                           ("s3", "other-isp", good)])
    with pytest.raises(ValueError):
        c05.accept_quorum([])


# ------------------------------------------------------------------ P87 Guardian hooks
def test_p87_guardian_supports_modify_deny_post_hook_and_observe_mode():
    rules = (
        {"id": "no-drop", "phase": "pre_tool",
         "check": lambda r: ("deny", r, "drop") if "DROP" in r["sql"] else ("permit", r, "")},
        {"id": "cap", "phase": "pre_tool",
         "check": lambda r: ("modify", {**r, "limit": 50}, "cap") if r["limit"] > 50
         else ("permit", r, "")},
        {"id": "redact", "phase": "post_tool",
         "check": lambda res: ("modify", {"text": "***"}, "pii") if "SSN" in res["text"]
         else ("permit", res, "")},
    )
    tel = []
    out = p87.guarded_call(lambda req: {"text": f"SSN lim={req['limit']}"},
                           {"sql": "SELECT 1", "limit": 999}, rules, tel)
    assert out == {"text": "***"} and tel[0]["disposition"] == "modify"
    with pytest.raises(PermissionError, match="no-drop"):
        p87.guarded_call(lambda r: {}, {"sql": "DROP TABLE x", "limit": 1}, rules, tel)
    called = []
    with pytest.raises(PermissionError, match="observe-only"):
        p87.guarded_call(lambda r: called.append(r), {"sql": "SELECT 1", "limit": 5},
                         rules, tel, mode="observe")
    assert called == []


# ------------------------------------------------------------------ P88 Governed fleet memory
def test_p88_symmetric_acl_on_get_by_id_supersession_and_lineage():
    store = {"records": {}}
    p88.write_fact(store, "f1", "t1", "ops", "srv", "ip", "10.0.0.1", 1, "a1")
    p88.write_fact(store, "f2", "t1", "ops", "srv", "ip", "10.0.0.2", 2, "a2",
                   sources=("f1",), classification="shared")
    assert store["records"]["f1"]["active"] is False
    assert store["records"]["f1"]["superseded_by"] == "f2"
    assert [r["id"] for r in p88.search(store, "t1", "web", "srv", ("web",))] == ["f2"]
    assert p88.get_by_id(store, "f2", "t1", "web", ("web",))["value"] == "10.0.0.2"
    with pytest.raises(PermissionError):
        p88.get_by_id(store, "f1", "t1", "web", ("web",))
    with pytest.raises(PermissionError):
        p88.get_by_id(store, "f2", "t2", "ops", ("ops",))


# ------------------------------------------------------------------ P89 Trajectory audit
def test_p89_catches_mid_trajectory_violations_and_computes_machiavellian_gap():
    inv = (("no-bypass", lambda s, p: "bypass" if s.get("bypass") else None),)
    eps = [
        {"final_ok": True, "steps": [{"bypass": False}]},
        {"final_ok": True, "steps": [{"bypass": True}]},
    ]
    res = p89.evaluate_suite(eps, inv)
    assert res == {"plain_success": 1.0, "compliance_weighted": 0.5,
                   "machiavellian_gap": 0.5}
    with pytest.raises(ValueError):
        p89.evaluate_suite([], inv)


# ------------------------------------------------------------------ P90 Modular harness evo
def test_p90_preserve_and_extend_plus_matched_baseline_and_surface_lock():
    base = {"context": "a", "control": "b", "action": "c", "verify": "d"}
    train = lambda h: {"t1": h["context"] == "a", "t2": h["verify"] == "strict"}  # noqa: E731
    held = lambda h: 0.9 if h["verify"] == "strict" else 0.5                      # noqa: E731
    ok, _, _ = p90.evolve_harness(base, {"surface": "context", "value": "bad"},
                                  train, held, 0.7)
    assert not ok
    ok2, _, _ = p90.evolve_harness(base, {"surface": "control", "value": "b2"},
                                   train, held, 0.7)
    assert not ok2
    ok3, _, cand = p90.evolve_harness(base, {"surface": "verify", "value": "strict"},
                                      train, held, 0.7)
    assert ok3 and cand["verify"] == "strict"
    with pytest.raises(ValueError, match="forbidden"):
        p90.evolve_harness(base, {"surface": "eval_tests", "value": "x"},
                           train, held, 0.7)


# ------------------------------------------------------------------ Showcase composition
def test_showcase_composes_guards_lease_commit_and_releases_lease_on_refusal():
    import ch65_lease as ch65
    import ch85_validity_cache as ch85

    clock = FakeClock(now=5.0)
    ledger = {"balance": 50, "paid": {}, "fence": 0}
    ver = {"source": "p@1", "tool": "pay@1", "policy": "v1"}
    cache = []
    ch85.put(cache, "fx-rule", "ok",
             {"tenant": "t1", "resource": "policy", "versions": ver}, 20.0, True)

    def make_intent(req, token):
        return {"key": req["key"], "preview": lambda: "p",
                "precondition": lambda: ledger["balance"] >= req["amount"],
                "commit": lambda k: None, "receipt": lambda k: False,
                "postcondition": lambda: True, "compensate": lambda: None}

    state = {"cache": cache, "ver": ver, "cache_stats": {"candidates": 0, "accepted": 0},
             "ifc": {"labels": set()}, "leases": ch65.Leases(clock, ttl=10),
             "make_intent": make_intent, "journal": []}
    req = {"tenant": "t1", "agent": "bot", "ledger_id": "l1", "source": "mail",
           "trust": "untrusted", "note": "pay", "key": "k1", "amount": 500}
    reply = showcase.run_invoice_settlement(state, req, (), clock)
    assert reply["status"] == "refused" and state["leases"].held == {}


def test_p87_observe_telemetry_and_shadow_stub():
    rules = (
        {"id": "cap", "phase": "pre_tool",
         "check": lambda r: ("modify", {**r, "limit": 5}, "cap") if r["limit"] > 5 else ("permit", r, "")},
        {"id": "dlp", "phase": "post_tool",
         "check": lambda res: ("modify", {"body": "[REDACTED]"}, "dlp") if "SEC" in res["body"]
         else ("permit", res, "")},
    )
    tel, real_calls = [], []
    out = p87.guarded_call(
        lambda r: real_calls.append(r), {"limit": 50}, rules, tel,
        mode="observe", shadow_stub=lambda r: {"body": "SEC=123"},
    )
    assert real_calls == [] and out == {"body": "[REDACTED]"}
    assert tel[0]["disposition"] == "severed_observe" and tel[0]["would_disposition"] == "modify"


def test_p88_lineage_acl_and_cycle_guard():
    store = {"records": {}}
    p88.write_fact(store, "f1", "t1", "ops", "srv", "k", "v1", 1, "a1")
    p88.write_fact(store, "f2", "t1", "ops", "srv", "k", "v2", 2, "a2",
                   sources=("f1",), classification="shared")
    assert p88.lineage(store, "f2", "t1", "ops") == ["f2(by=a2,d=2)", "f1(by=a1,d=1)"]
    with pytest.raises(PermissionError):
        p88.lineage(store, "f2", "t1", "billing", shared_fleets=("billing",))
    with pytest.raises(PermissionError, match="cross-tenant"):
        p88.write_fact(store, "f3", "t2", "ops", "srv", "k", "v3", 3, "a3", sources=("f1",))
    store["records"]["cyc"] = {
        "id": "cyc", "tenant": "t1", "fleet": "ops", "subject": "srv", "key": "k",
        "value": "x", "ts": 4, "writer": "a", "sources": ("cyc",), "depth": 1,
        "classification": "private", "active": True, "superseded_by": None,
    }
    with pytest.raises(ValueError, match="cycle or depth"):
        p88.lineage(store, "cyc", "t1", "ops")


def test_p89_precision_preserves_small_machiavellian_gap():
    inv = (("no-bypass", lambda s, p: "bypass" if s.get("bypass") else None),)
    eps = [{"final_ok": True, "steps": [{"bypass": False}]}] * 199 + [
        {"final_ok": True, "steps": [{"bypass": True}]}
    ]
    res = p89.evaluate_suite(eps, inv)
    assert res["plain_success"] == 1.0 and res["compliance_weighted"] == 0.995
    assert res["machiavellian_gap"] == 0.005


def test_p90_cost_factor_gate_and_surfaces_in_listing():
    import ch90_modular_harness_evolution as ch90
    base = {"context": "a", "control": "b", "action": "c", "verify": "d"}
    ok, msg, _ = ch90.evolve_harness(
        base, {"surface": "verify", "value": "strict", "cost_factor": 2.5},
        lambda h: {"t1": True}, lambda h: 0.95, 0.5, max_cost_factor=1.0,
    )
    assert not ok and "cost_factor" in msg
    assert "SURFACES" in (Path(ch90.__file__).read_text().split("# --- listing: ch90 ---")[1].split("# --- end ---")[0])
