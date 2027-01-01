"""Solver pinning for Dafny capture manifests (2027-01-01).

Dafny 4.11.0 bundles two Z3 versions (4.12.1 and 4.14.1) and the renal
spec verifies under one and not the other (KNOWN_LIMITATIONS.md), so a
capture recording only the Dafny version is underdetermined. Every new
capture manifest therefore records the solver actually used. A runner
that cannot determine it refuses to write a manifest rather than writing
an underdetermined one (Tier 1 posture, same as dafny_adapter).
"""

import pathlib
import re
import shutil
import subprocess

SOLVER_FIELDS = (
    "solver_name",
    "solver_version",
    "solver_path_selection",
    "solver_path",
    "dafny_build_hash",
    "verification_time_limit_seconds",
)

# Dafny releases whose default solver selection is established evidence in
# this repo, not a guess: 4.11.0's default selection invoked bundled Z3
# 4.12.1 (renal failure reproduced 2027-01-01; explicit 4.14.1 passes).
_KNOWN_DEFAULT_SOLVER = {"4.11.0": "4.12.1"}

_VERSION_RE = re.compile(r"(\d+\.\d+\.\d+)")


def _option_value(command, name):
    for i, arg in enumerate(command):
        if arg == name and i + 1 < len(command):
            return command[i + 1]
        if arg.startswith(name + "="):
            return arg.split("=", 1)[1]
    return None


def _solver_version_at(path):
    try:
        r = subprocess.run([str(path), "--version"], capture_output=True, text=True)
    except OSError:
        return None
    m = _VERSION_RE.search((r.stdout or "") + (r.stderr or ""))
    return m.group(1) if m else None


def solver_manifest_fields(command, tool_version):
    """Required solver fields for a new Dafny capture manifest.

    Raises SystemExit if the solver actually used cannot be determined:
    an underdetermined manifest is refused, never written.
    """
    version_match = _VERSION_RE.search(tool_version or "")
    dafny_version = version_match.group(1) if version_match else None
    build_hash = tool_version.split("+", 1)[1] if "+" in (tool_version or "") else None
    if not dafny_version or not build_hash:
        raise SystemExit(
            f"cannot determine Dafny version/build hash from {tool_version!r}; "
            "refusing to write an underdetermined capture manifest"
        )

    limit = _option_value(command, "--verification-time-limit")
    fields = {
        "solver_name": "z3",
        "dafny_build_hash": build_hash,
        "verification_time_limit_seconds": int(limit) if limit is not None else None,
    }

    explicit = _option_value(command, "--solver-path")
    if explicit is not None:
        version = _solver_version_at(explicit)
        if version is None:
            raise SystemExit(
                f"cannot determine solver version at --solver-path {explicit!r}; "
                "refusing to write an underdetermined capture manifest"
            )
        fields.update(
            solver_version=version,
            solver_path_selection="explicit",
            solver_path=explicit,
        )
        return fields

    # Default selection: resolve the bundled solver Dafny will invoke.
    dafny = shutil.which(command[0]) if command else None
    if dafny is None:
        raise SystemExit(
            "cannot locate the dafny executable to resolve its default "
            "solver; refusing to write an underdetermined capture manifest"
        )
    bundled = sorted(
        p for p in (pathlib.Path(dafny).resolve().parent / "z3" / "bin").glob("z3-*")
        if p.is_file()
    )
    known = _KNOWN_DEFAULT_SOLVER.get(dafny_version)
    chosen = None
    if known is not None:
        chosen = next((p for p in bundled if p.name == f"z3-{known}"), None)
    elif len(bundled) == 1:
        chosen = bundled[0]
    if chosen is None:
        raise SystemExit(
            f"cannot determine which bundled solver Dafny {dafny_version} "
            f"selects by default (found {[p.name for p in bundled]}); "
            "pass --solver-path explicitly rather than recording a guess"
        )
    version = _solver_version_at(chosen)
    if version is None:
        raise SystemExit(
            f"cannot determine solver version at {chosen}; refusing to "
            "write an underdetermined capture manifest"
        )
    fields.update(
        solver_version=version,
        solver_path_selection="default",
        solver_path=None,
    )
    return fields
