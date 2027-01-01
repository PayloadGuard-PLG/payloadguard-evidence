"""Phase C, Gate C1: Dafny capture parser tests.

Covers the real committed captures (clean + broken), the false-zero
guard's core property (a substring match on "0 errors" elsewhere in the
output must not fool the parser - only the verifier's own summary line's
parsed error count matters), and the structural boundary that this
adapter does NOT reopen assert_no_realized_proven - constructing a
VerificationResult with Strength.PROVEN in Python is not the same as it
ever reaching a rendered matrix row.
"""

import json
import pathlib
import sys

import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from evidence.dafny_adapter import parse_dafny_capture  # noqa: E402
from evidence.dafny_solver import solver_manifest_fields  # noqa: E402
from evidence.model import Strength  # noqa: E402
from evidence.render.matrix_variants import assert_no_realized_proven  # noqa: E402

ART_DIR = REPO_ROOT / "examples" / "dosage_calculator"


def test_parses_real_committed_clean_capture():
    raw = (ART_DIR / "raw_dafny_output.txt").read_text()
    manifest = json.loads((ART_DIR / "run_manifest_dafny.json").read_text())
    result = parse_dafny_capture(raw, manifest)
    assert result.strength is Strength.PROVEN
    assert result.method == "dafny"
    assert result.code_location == "dosage.dfy"
    assert result.verifier_completion_status == "completed"
    # 2 verified (the ExpectedDose function + the method), not 1 - the
    # spec grew a pinning function as part of Gate C4's STP fix
    # (2026-07-07); see dosage.dfy's header comment and
    # dosage_stp_suite.dfy for why.
    assert result.raw_status == "2 verified, 0 errors"


def test_refuses_real_committed_broken_capture():
    """The real broken capture fails on exit code alone (Dafny exits 4
    on a postcondition failure, confirmed in KNOWN_LIMITATIONS.md Gate
    C1) - refused at the cheapest, most definitive check before the
    summary line is ever parsed."""
    raw = (ART_DIR / "raw_dafny_output_broken.txt").read_text()
    manifest = json.loads((ART_DIR / "run_manifest_dafny_broken.json").read_text())
    assert manifest["exit_code"] != 0
    with pytest.raises(SystemExit, match="does not report a clean pass"):
        parse_dafny_capture(raw, manifest)


def test_refuses_nonzero_exit_code_before_parsing_output():
    manifest = {"target": "whatever.dfy", "exit_code": 1, "started_utc": "x"}
    with pytest.raises(SystemExit, match="does not report a clean pass"):
        parse_dafny_capture("irrelevant", manifest)


def test_refuses_missing_summary_line():
    """A crash, a timeout, or a subcommand that never attempted
    verification (confirmed real: `dafny audit` prints exactly "Dafny
    program verifier did not attempt verification" on some inputs) must
    be refused, not silently treated as success just because exit_code
    happens to be 0."""
    manifest = {"target": "whatever.dfy", "exit_code": 0, "started_utc": "x"}
    raw = "Dafny auditor completed with 0 findings\n\nDafny program verifier did not attempt verification"
    with pytest.raises(SystemExit, match="no verifier summary line"):
        parse_dafny_capture(raw, manifest)


def test_false_zero_guard_is_not_fooled_by_a_substring_trap():
    """The core false-zero property: a literal "0 errors" substring
    appearing anywhere else in the output must not cause a false
    accept - only the verifier's own summary line's parsed count
    matters. Constructed so a blind `"0 errors" in raw_output` check
    would incorrectly pass this; the regex-based check must not."""
    manifest = {"target": "whatever.dfy", "exit_code": 0, "started_utc": "x"}
    raw = (
        "Note: historically this file had 0 errors before a regression.\n"
        "Dafny program verifier finished with 3 verified, 2 errors"
    )
    assert "0 errors" in raw  # confirms the trap is real, not accidental
    with pytest.raises(SystemExit, match="reports 2 error"):
        parse_dafny_capture(raw, manifest)


def test_producing_a_proven_result_does_not_reopen_the_matrix_gate():
    """Belt and suspenders: even after constructing a real PROVEN
    VerificationResult via this adapter, assert_no_realized_proven still
    hard-blocks PROVEN from ever appearing in a rendered matrix row -
    Gate C2 (not built) is what would have to change that, not this
    module."""
    raw = (ART_DIR / "raw_dafny_output.txt").read_text()
    manifest = json.loads((ART_DIR / "run_manifest_dafny.json").read_text())
    result = parse_dafny_capture(raw, manifest)
    assert result.strength is Strength.PROVEN

    fake_matrix = {
        "rows": [
            {
                "requirement_id": "REQ-FIXTURE",
                "strength": result.strength.value,
            }
        ]
    }
    with pytest.raises(AssertionError, match="structural PROVEN check failed"):
        assert_no_realized_proven(fake_matrix)


# Solver pinning (2027-01-01): Dafny 4.11.0 bundles Z3 4.12.1 and
# 4.14.1 and the renal spec verifies under one, not the other, so new
# manifests record the solver actually used; legacy manifests are
# flagged solver-unrecorded, never backfilled.

_CLEAN_RAW = "Dafny program verifier finished with 7 verified, 0 errors"


def _pinned_manifest(**overrides):
    manifest = {
        "target": "renal_adjustment.dfy",
        "tool_version": "4.11.0+fcb2042d6d043a2634f0854338c08feeaaaf4ae2",
        "command": [
            "dafny", "verify", "--solver-path", "/opt/dafny/z3/bin/z3-4.14.1",
            "renal_adjustment.dfy",
        ],
        "exit_code": 0,
        "started_utc": "2027-01-01T00:00:00+00:00",
        "solver_name": "z3",
        "solver_version": "4.14.1",
        "solver_path_selection": "explicit",
        "solver_path": "/opt/dafny/z3/bin/z3-4.14.1",
        "dafny_build_hash": "fcb2042d6d043a2634f0854338c08feeaaaf4ae2",
        "verification_time_limit_seconds": None,
    }
    manifest.update(overrides)
    return manifest


def test_new_solver_pinned_manifest_accepted():
    result = parse_dafny_capture(_CLEAN_RAW, _pinned_manifest())
    assert result.strength is Strength.PROVEN
    assert result.solver_recording == "solver-pinned"


def test_solver_fields_inconsistent_with_command_refused():
    # Claims 4.14.1 in the fields, names 4.12.1 in the command.
    manifest = _pinned_manifest(
        command=[
            "dafny", "verify", "--solver-path", "/opt/dafny/z3/bin/z3-4.12.1",
            "renal_adjustment.dfy",
        ]
    )
    with pytest.raises(SystemExit, match="refusing to bind"):
        parse_dafny_capture(_CLEAN_RAW, manifest)


def test_legacy_manifest_flagged_solver_unrecorded():
    manifest = {"target": "whatever.dfy", "exit_code": 0, "started_utc": "x"}
    result = parse_dafny_capture(_CLEAN_RAW, manifest)
    assert result.solver_recording == "solver-unrecorded"


def test_runner_refuses_undetermined_solver(tmp_path):
    # Explicit solver path that does not exist: version undeterminable,
    # so no manifest fields are produced at all.
    with pytest.raises(SystemExit, match="refusing to write"):
        solver_manifest_fields(
            ["dafny", "verify", "--solver-path", str(tmp_path / "z3-9.9.9"), "x.dfy"],
            "4.11.0+fcb2042d6d043a2634f0854338c08feeaaaf4ae2",
        )


def test_vacuous_zero_verified_capture_is_refused():
    """0 verified, 0 errors discharges no verification task; it must not
    bind PROVEN (README Gate C1 N > 0 claim, enforced 2027-01-01)."""
    raw = "Dafny program verifier finished with 0 verified, 0 errors\n"
    manifest = {"target": "spec.dfy", "exit_code": 0, "started_utc": "2027-01-01T00:00:00Z"}
    with pytest.raises(SystemExit, match="0 verified"):
        parse_dafny_capture(raw, manifest)
