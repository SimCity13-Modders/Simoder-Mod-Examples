"""@summary Validate every Schema 4 region example with the single schema-4 validator.

Runs the DevTools `simoder-convert inspect` command (which calls
`simoder-mods::schema4::load_region_mod`, the runtime's own validator) against every
`examples/RegionExample*` mod, checks that no `.package`/`.scmod`/DBPF container exists anywhere in
`examples/`, and runs three negative checks (non-square v1 extent -> `invalid-extent`, a map box
smaller than the city extent -> `invalid-map-box`, `.package` container -> `disallowed-container`).
Exit code 0 means every example validated and every negative check was rejected as expected.

Usage:
    python scripts/validate_schema4_examples.py
    python scripts/validate_schema4_examples.py --convert <path-to-simoder-convert>
    python scripts/validate_schema4_examples.py --check-generate
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"
EXPECTED_EXAMPLES = [
    "RegionExampleSuperFlat",
]


def find_convert(explicit: Path | None) -> Path:
    """@summary Locate the `simoder-convert` executable.

    @param explicit Optional explicit path.
    @return Executable path.
    """
    candidates: list[Path] = []
    if explicit:
        candidates.append(explicit)
    env = os.environ.get("SIMODER_CONVERT")
    if env:
        candidates.append(Path(env))
    for sibling in ("debug", "release"):
        candidates.append(ROOT.parent / "Simoder-DevTools" / "target" / sibling / "simoder-convert.exe")
    for candidate in candidates:
        if candidate.is_file():
            return candidate.resolve()
    found = shutil.which("simoder-convert")
    if found:
        return Path(found)
    raise SystemExit(
        "simoder-convert not found; pass --convert <path>, set SIMODER_CONVERT, or build "
        "Simoder-DevTools (`cargo build -p simoder-convert --offline`)."
    )


def run_inspect(convert: Path, mod: Path, report: Path) -> subprocess.CompletedProcess[str]:
    """@summary Run `simoder-convert inspect --mods <mod> --json <report>`.

    @param convert Validator executable.
    @param mod Mod directory.
    @param report JSON report destination.
    @return Completed process.
    """
    return subprocess.run(
        [str(convert), "inspect", "--mods", str(mod), "--json", str(report)],
        text=True,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
    )


def check_containers() -> list[str]:
    """@summary Assert no `.package`/`.scmod`/DBPF container exists under `examples/`.

    @return List of violations (empty when clean).
    """
    violations: list[str] = []
    for path in EXAMPLES.rglob("*"):
        if not path.is_file():
            continue
        if path.suffix.lower() in (".package", ".scmod"):
            violations.append(f"forbidden container file: {path.relative_to(ROOT)}")
            continue
        with path.open("rb") as handle:
            magic = handle.read(4)
        if magic == b"DBPF":
            violations.append(f"DBPF magic in {path.relative_to(ROOT)}")
    return violations


def negative_checks(convert: Path, temporary: Path) -> list[str]:
    """@summary Verify the validator rejects a non-square extent, a shrunk map box and a `.package`
    container.

    @param convert Validator executable.
    @param temporary Scratch directory.
    @return List of failures (empty when all checks behaved).
    """
    failures: list[str] = []
    # 1. Non-square v1 extent -> invalid-extent.
    rectangular = temporary / "RegionExampleRectangular"
    shutil.copytree(EXAMPLES / "RegionExampleSuperFlat", rectangular)
    region_toml = rectangular / "regions" / "superflat" / "region.toml"
    region_toml.write_text(
        region_toml.read_text(encoding="utf-8").replace("heightMeters = 8192", "heightMeters = 4096"),
        encoding="utf-8",
        newline="\n",
    )
    report = temporary / "rectangular.json"
    result = run_inspect(convert, rectangular, report)
    text = result.stdout + result.stderr
    report_text = report.read_text(encoding="utf-8") if report.exists() else ""
    if result.returncode == 0 or "invalid-extent" not in text + report_text:
        failures.append(
            f"negative non-square extent: expected non-zero exit with invalid-extent, got exit "
            f"{result.returncode}"
        )
    # 2. A map box smaller than the city extent -> invalid-map-box (a city's box is its real
    #    terrain extent; a fake small footprint must not hide an overlap).
    shrunk = temporary / "RegionExampleShrunkBox"
    shutil.copytree(EXAMPLES / "RegionExampleSuperFlat", shrunk)
    region_toml = shrunk / "regions" / "onecity" / "region.toml"
    region_toml.write_text(
        region_toml.read_text(encoding="utf-8").replace(
            "yMeters = 0.0\n",
            "yMeters = 0.0\nwidthMeters = 2560.0\nheightMeters = 2560.0\n",
        ),
        encoding="utf-8",
        newline="\n",
    )
    report = temporary / "shrunk-box.json"
    result = run_inspect(convert, shrunk, report)
    text = result.stdout + result.stderr
    report_text = report.read_text(encoding="utf-8") if report.exists() else ""
    if result.returncode == 0 or "invalid-map-box" not in text + report_text:
        failures.append(
            f"negative shrunk map box: expected non-zero exit with invalid-map-box, got exit "
            f"{result.returncode}"
        )
    # 3. A `.package` container anywhere in the mod -> disallowed-container / rejected mod.
    contained = temporary / "RegionExampleContainer"
    shutil.copytree(EXAMPLES / "RegionExampleSuperFlat", contained)
    (contained / "assets").mkdir(parents=True, exist_ok=True)
    (contained / "assets" / "stray.package").write_bytes(b"DBPF" + b"\x00" * 32)
    report = temporary / "container.json"
    result = run_inspect(convert, contained, report)
    text = result.stdout + result.stderr
    report_text = report.read_text(encoding="utf-8") if report.exists() else ""
    if result.returncode == 0 or "disallowed-container" not in text + report_text:
        failures.append(
            f"negative package container: expected non-zero exit with disallowed-container, got exit "
            f"{result.returncode}"
        )
    return failures


def main(argv: list[str] | None = None) -> int:
    """@summary CLI entry point.

    @param argv Argument list (defaults to ``sys.argv[1:]``).
    @return Process exit code.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--convert", type=Path, help="path to simoder-convert")
    parser.add_argument("--check-generate", action="store_true", help="also verify deterministic regeneration")
    args = parser.parse_args(argv)
    convert = find_convert(args.convert)

    present = sorted(p.name for p in EXAMPLES.iterdir() if p.is_dir() and p.name.startswith("RegionExample"))
    missing = [name for name in EXPECTED_EXAMPLES if name not in present]
    unexpected = [name for name in present if name not in EXPECTED_EXAMPLES]
    failures: list[str] = []
    if missing:
        failures.append(f"missing examples: {missing}")
    if unexpected:
        failures.append(f"unexpected RegionExample dirs: {unexpected}")

    violations = check_containers()
    failures += violations

    with tempfile.TemporaryDirectory(prefix="simoder-schema4-validate-") as temp:
        temporary = Path(temp)
        for name in EXPECTED_EXAMPLES:
            mod = EXAMPLES / name
            if not mod.is_dir():
                continue
            report = temporary / f"{name}.json"
            result = run_inspect(convert, mod, report)
            if result.returncode != 0:
                failures.append(f"{name}: inspect exit {result.returncode}\n{result.stdout}\n{result.stderr}")
                continue
            if not report.exists():
                failures.append(f"{name}: inspect wrote no JSON report")
                continue
            data = json.loads(report.read_text(encoding="utf-8"))
            regions = data.get("regions") or data.get("mods", [{}])[0].get("regions", [])
            print(f"ok {name}: {len(regions)} region(s), inspect exit 0")
        failures += negative_checks(convert, temporary)

    if args.check_generate:
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "generate_schema4_examples.py"), "--check"],
            text=True,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
        )
        print(result.stdout.strip())
        if result.returncode != 0:
            failures.append(f"deterministic regeneration check failed:\n{result.stdout}\n{result.stderr}")

    if failures:
        print("FAILED:", *failures, sep="\n  ", file=sys.stderr)
        return 1
    print(
        f"validated {len(EXPECTED_EXAMPLES)} schema-4 examples (inspect exit 0); "
        "no .package/.scmod/DBPF in examples/; negative checks rejected invalid-extent, "
        "invalid-map-box and disallowed-container"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
