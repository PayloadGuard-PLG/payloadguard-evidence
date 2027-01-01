# Duplicate of run_verify_dafny.py targeting the deliberately broken
# variant (Sample B equivalent for Gate C1), kept separate so
# run_verify_dafny.py stays identical to the reviewed original - same
# rationale as run_verify_broken.py for the CrossHair captures.
import json, subprocess, sys, datetime, pathlib

HERE = pathlib.Path(__file__).parent
sys.path.insert(0, str(HERE.parent.parent))
from evidence.dafny_solver import solver_manifest_fields  # noqa: E402
TARGET = HERE / "dosage_broken.dfy"


def _version():
    r = subprocess.run(["dafny", "--version"], capture_output=True, text=True)
    return (r.stdout.strip() or r.stderr.strip())


def main():
    cmd = ["dafny", "verify", str(TARGET)]
    started = datetime.datetime.now(datetime.timezone.utc).isoformat()
    proc = subprocess.run(cmd, capture_output=True, text=True)
    (HERE / "raw_dafny_output_broken.txt").write_text(
        (proc.stdout or "") + (proc.stderr or "")
    )
    manifest = {
        "tool": "dafny",
        "tool_version": _version(),
        **solver_manifest_fields(cmd, _version()),
        "command": cmd,
        "exit_code": proc.returncode,
        "started_utc": started,
        "target": str(TARGET.relative_to(HERE)),
    }
    (HERE / "run_manifest_dafny_broken.json").write_text(json.dumps(manifest, indent=2))
    print(f"captured; exit_code={proc.returncode}")


if __name__ == "__main__":
    sys.exit(main())
