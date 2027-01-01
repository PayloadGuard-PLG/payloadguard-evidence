"""Unit tests for evidence/gate_c5_runner.py - the sanctioned Gate C5
runner that composes mutation generation with caller-isolation.

No real Dafny invocation (mirroring test_dafny_mutate.py /
test_dafny_isolate.py): the mutation generators, the isolation slicer,
and the Z3-backed precondition check all run for real (they are fast and
Dafny-free), and the single Dafny-verify step is monkeypatched so the
composition - filtering, the vacuous-precondition filter, unconditional
isolation, and the tally - is exercised without shelling out to the
verifier. The real end-to-end numbers are locked in against committed
captures by tests/test_renal_mutation_report.py, which the renal runner
regenerates through this very module."""

import pathlib
import sys

import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from evidence import gate_c5_runner  # noqa: E402
from evidence.gate_c5_runner import in_file_callers, mutants_with_outcomes, run_gate_c5  # noqa: E402

RENAL = REPO_ROOT / "examples" / "renal_adjustment" / "renal_adjustment.dfy"
RENAL_SRC = RENAL.read_text()

# A tiny self-contained spec: Leaf has one in-file caller (Caller); Caller
# has none. Small enough that the generators produce a handful of mutants.
SYNTHETIC = """
function Leaf(x: int): int
  requires x >= 0
  ensures Leaf(x) >= 0
{ x }
function Caller(y: int): int
  requires y >= 0
  ensures Caller(y) >= 0
{ Leaf(y) }
"""

# The dosage shape: a top-level `method` (clause target) pinned to a
# companion `function` whose body supplies the arithmetic. TopLevel has no
# in-file caller; Companion's only caller is TopLevel (so isolating
# TopLevel keeps the pin, isolating Companion alone would drop it).
SYNTHETIC_METHOD = """
function Companion(x: int): int
  requires x >= 0
{ x * 2 }
method TopLevel(x: int) returns (y: int)
  requires x >= 0
  ensures y == Companion(x)
{
  y := x * 2;
}
"""


def test_in_file_callers_reverse_lookup_matches_the_real_spec():
    # ComposedCeiling is called by nothing; the two called functions are
    # reached from AssessRenalFunction / AssessRenalFunctionFromInputs.
    assert in_file_callers(RENAL_SRC, "ComposedCeiling") == set()
    assert in_file_callers(RENAL_SRC, "RoundHalfUp") >= {"AssessRenalFunction"}
    assert in_file_callers(RENAL_SRC, "CockcroftGaultCrClMlPerMin") == {
        "AssessRenalFunctionFromInputs"
    }
    assert in_file_callers(RENAL_SRC, "AssessRenalFunctionFromInputs") == set()


def test_in_file_callers_refuses_unknown_function():
    with pytest.raises(SystemExit, match="no function or method named"):
        in_file_callers(RENAL_SRC, "NoSuchFunction")


def test_every_verified_mutant_is_isolated(monkeypatch):
    """The hard constraint: anything that reaches real verification is
    verified in isolation - there is no whole-file path. With the verify
    step stubbed, every non-filtered record must still carry
    isolation_status == 'isolated'."""
    calls = {"n": 0}

    def fake_verify(source):
        calls["n"] += 1
        # The source handed to the verifier must be the ISOLATED unit -
        # Leaf's caller must never appear in it.
        assert "Caller" not in source
        return "survived", "1 verified, 0 errors", 0

    monkeypatch.setattr(gate_c5_runner, "_real_verify", fake_verify)
    records = mutants_with_outcomes(SYNTHETIC, "Leaf")
    verified = [r for r in records if r["outcome"] in ("killed", "survived", "unclassifiable")]
    assert verified, "expected some mutants to reach verification"
    assert calls["n"] == len(verified)
    for r in verified:
        assert r.get("isolation_status") == "isolated", r["description"]


def test_filtered_mutants_never_reach_verification(monkeypatch):
    """Statically filtered and vacuous-precondition mutants are tallied
    without a verify call and carry no isolation_status."""
    monkeypatch.setattr(
        gate_c5_runner, "_real_verify",
        lambda s: ("survived", "1 verified, 0 errors", 0),
    )
    records = mutants_with_outcomes(SYNTHETIC, "Leaf")
    filtered = [r for r in records if r["outcome"].startswith("filtered")]
    assert filtered, "the synthetic spec should produce at least one static-filtered mutant"
    for r in filtered:
        assert "isolation_status" not in r


def test_precondition_refusal_is_recorded_and_does_not_abort_the_run(monkeypatch):
    """A SystemExit from the Z3 precondition checker is an expected refusal
    (clause shapes it can't model, e.g. a datatype-vs-datatype comparison a
    ROR mutant introduces), not a fatal error. It must be recorded and the
    mutant sent on to real isolated verification - never allowed to abort
    the whole run. This mirrors the DDI runner's long-standing behavior;
    the sanctioned runner has to match it or reuse on a datatype-heavy spec
    breaks on the first untranslatable requires mutant."""

    def refuse(source, fn):
        raise SystemExit("unsupported Dafny parameter type - refusing")

    verified = {"n": 0}

    def fake_verify(source):
        verified["n"] += 1
        return "survived", "1 verified, 0 errors", 0

    monkeypatch.setattr(gate_c5_runner, "check_precondition_satisfiability", refuse)
    monkeypatch.setattr(gate_c5_runner, "_real_verify", fake_verify)

    records = mutants_with_outcomes(SYNTHETIC, "Leaf")
    assert records, "the run must still produce records despite the refusal"

    reached_verify = [
        r for r in records
        if r["keyword"] == "requires" and r.get("isolation_status") == "isolated"
    ]
    assert reached_verify, "at least one requires mutant should reach verification"
    for r in reached_verify:
        # refusal metadata recorded, not vacuous-filtered, and it still ran
        assert r["precondition_check_outcome"] == "z3_translation_refused"
        assert r["precondition_check_detail"]
        assert r["outcome"] != "filtered_vacuous"
    assert verified["n"] >= len(reached_verify)


def test_run_gate_c5_summary_shape_and_tally(monkeypatch, tmp_path):
    monkeypatch.setattr(
        gate_c5_runner, "_real_verify",
        lambda s: ("survived", "1 verified, 0 errors", 0),
    )
    spec = tmp_path / "s.dfy"
    spec.write_text(SYNTHETIC)
    summary = run_gate_c5(str(spec), "Leaf")

    assert summary["function"] == "Leaf"
    assert summary["isolation_used"] is True
    assert summary["had_in_file_callers"] is True
    assert summary["in_file_callers"] == ["Caller"]
    # tally self-consistency
    assert summary["tested"] == summary["killed"] + summary["survived"] + summary["unclassifiable"]
    assert summary["generated"] >= summary["filtered"] + summary["tested"]
    # every survivor row carries the reporting fields, no internals
    for s in summary["survivors"]:
        assert set(s) == {"operator", "keyword", "original_clause", "mutated_clause", "description", "site_start", "site_end"}


def test_body_function_mutates_a_distinct_companion_body(monkeypatch):
    """The dosage method+companion shape: clauses come from the clause
    target (TopLevel), body AOR/LVR from a distinct companion (Companion).
    Passing `body_function` must add the companion's body mutants, and the
    unit isolated for verification is still the clause target (with the
    companion pulled in as a callee, never a caller)."""
    seen = {"sources": []}

    def fake_verify(source):
        seen["sources"].append(source)
        return "killed", "0 verified, 1 error", 1

    monkeypatch.setattr(gate_c5_runner, "_real_verify", fake_verify)

    without_body = mutants_with_outcomes(SYNTHETIC_METHOD, "TopLevel")
    with_body = mutants_with_outcomes(SYNTHETIC_METHOD, "TopLevel", body_function="Companion")
    # the companion's `x * 2` body arithmetic adds mutants the clause-only
    # pass doesn't have
    assert len(with_body) > len(without_body)
    assert seen["sources"], "some mutant should have reached verification"
    # the isolated unit is the clause target plus its companion callee
    for src in seen["sources"]:
        assert "TopLevel" in src and "Companion" in src


def test_body_arithmetic_and_body_function_are_mutually_exclusive():
    with pytest.raises(SystemExit, match="not both"):
        mutants_with_outcomes(
            SYNTHETIC_METHOD, "TopLevel", body_arithmetic=True, body_function="Companion"
        )


def test_survivor_escalation_retags_killed_and_inconclusive(monkeypatch):
    """The DDI STP-escalation shape: a mutant that survives isolated
    verification is re-checked against a stronger oracle. A 'killed'
    escalation re-tags it `killed_via_stp_suite`; an inconclusive one
    `unclassifiable_via_stp_suite` - never silently folded back into
    survived. With no hook, survivors stand."""
    monkeypatch.setattr(
        gate_c5_runner, "_real_verify",
        lambda s: ("survived", "1 verified, 0 errors", 0),
    )

    killed = mutants_with_outcomes(
        SYNTHETIC, "Leaf", survivor_escalation=lambda src: ("killed", "0 verified, 1 error", 1)
    )
    verified = [r for r in killed if r.get("isolation_status") == "isolated"]
    assert verified
    assert all(r["outcome"] == "killed_via_stp_suite" for r in verified)
    assert all(r["stp_suite_outcome"] == "killed" for r in verified)

    inconclusive = mutants_with_outcomes(
        SYNTHETIC, "Leaf", survivor_escalation=lambda src: ("unclassifiable", "timeout", 1)
    )
    verified = [r for r in inconclusive if r.get("isolation_status") == "isolated"]
    assert verified
    assert all(r["outcome"] == "unclassifiable_via_stp_suite" for r in verified)

    # An unexpected label a future/buggy hook might return must NOT be left
    # as a confirmed survivor - it is inconclusive, so it retags too.
    unexpected = mutants_with_outcomes(
        SYNTHETIC, "Leaf", survivor_escalation=lambda src: ("timeout", "hook glitch", 1)
    )
    verified = [r for r in unexpected if r.get("isolation_status") == "isolated"]
    assert verified
    for r in verified:
        assert r["outcome"] != "survived"
        assert r["outcome"] == "unclassifiable_via_stp_suite"
        assert "unexpected outcome 'timeout'" in r["detail"]

    stood = mutants_with_outcomes(SYNTHETIC, "Leaf")
    verified = [r for r in stood if r.get("isolation_status") == "isolated"]
    assert verified
    assert all(r["outcome"] == "survived" for r in verified)


def test_run_gate_c5_reports_no_callers_for_a_leaf(monkeypatch, tmp_path):
    monkeypatch.setattr(
        gate_c5_runner, "_real_verify",
        lambda s: ("killed", "0 verified, 1 error", 1),
    )
    spec = tmp_path / "s.dfy"
    spec.write_text(SYNTHETIC)
    summary = run_gate_c5(str(spec), "Caller")
    assert summary["had_in_file_callers"] is False
    assert summary["in_file_callers"] == []
    assert summary["survived"] == 0  # every verified mutant "killed" under the stub
