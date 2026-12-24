"""@summary Deterministically generate the Schema 4 region examples.

Rebuilds the script-generated examples from plain data: flat 16-bit height fields and one
deterministic analytic relief field (see ``REGION_EXAMPLES``). The SuperFlat example is produced
only by the DevTools migration CLI (``simoder-convert migrate``) and is left untouched unless
``--legacy-mod`` is passed.

Usage:
    python scripts/generate_schema4_examples.py
    python scripts/generate_schema4_examples.py --out <dir>
    python scripts/generate_schema4_examples.py --legacy-mod <legacy-mod-dir> --convert <simoder-convert.exe>
    python scripts/generate_schema4_examples.py --check         # regenerate to temp and compare
    python scripts/generate_schema4_examples.py --dem-u16le <1024x1024 u16le>  # real DEM for the relief example

No third-party modules, no network, no OpenSCP, no binary carriers.
"""

from __future__ import annotations

import argparse
import hashlib
import math
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"
FLAT_WORD = 5696  # authored SuperFlat surface word (verified flat SuperFlat donor field)
RASTER_CLASS = 1024
REGION_FIELD_PX = 4096


def sha256(data: bytes) -> str:
    """@summary Lower-case SHA-256 hex digest.

    @param data Bytes to hash.
    @return Hex digest string.
    """
    return hashlib.sha256(data).hexdigest()


def png_chunk(kind: bytes, payload: bytes) -> bytes:
    """@summary One PNG chunk with its CRC.

    @param kind Four-byte chunk type.
    @param payload Chunk payload bytes.
    @return Framed chunk bytes.
    """
    return struct.pack(">I", len(payload)) + kind + payload + struct.pack(">I", zlib.crc32(kind + payload) & 0xFFFFFFFF)


def l16_png(width: int, height: int, row_words) -> bytes:
    """@summary Write a lossless 16-bit greyscale PNG (big-endian samples, filter 0).

    @param width Pixel width.
    @param height Pixel height.
    @param row_words Callable ``(row) -> list[int]`` returning one row of words.
    @return PNG bytes.
    """
    raw = bytearray()
    for row in range(height):
        words = row_words(row)
        if len(words) != width:
            raise ValueError(f"row {row}: expected {width} words, got {len(words)}")
        raw += b"\x00" + struct.pack(f">{width}H", *words)
    header = struct.pack(">IIBBBBB", width, height, 16, 0, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + png_chunk(b"IHDR", header)
        + png_chunk(b"IDAT", zlib.compress(bytes(raw), 9))
        + png_chunk(b"IEND", b"")
    )


def flat_rows(word: int, width: int):
    """@summary Row factory for a constant height field.

    @param word 16-bit height word.
    @param width Row width.
    @return Callable ``(row) -> list[int]``.
    """
    row = [word] * width
    return lambda _row: row


def dem_words(side: int = RASTER_CLASS) -> list[list[int]]:
    """@summary Deterministic analytic relief DEM (north-first rows, west-first columns).

    Two ridges and a basin: ``word = 5696 + 1400*exp(-((x-0.30)^2+(y-0.38)^2)/0.020)
    - 1100*exp(-((x-0.64)^2+(y-0.46)^2)/0.030) + 900*exp(-((x-0.55)^2+(y-0.78)^2)/0.018)``
    with ``x = col/(side-1)`` (west→east), ``y = row/(side-1)`` (north→south), clamped to
    ``0..=65534``. This is a generated DEM, NOT a real-world dataset: no real-world elevation
    dataset is shipped with this repository, and the earlier SuperFlat elevation export is a
    uniform flat field; pass ``--dem-u16le`` to rebuild the relief example from a real 1024²
    u16le DEM instead.

    @param side DEM side in pixels (1024).
    @return ``side`` rows of ``side`` words.
    """
    if side != RASTER_CLASS:
        raise ValueError("analytic DEM is authored at 1024x1024")
    rows: list[list[int]] = []
    for row in range(side):
        y = row / (side - 1)
        values: list[int] = []
        for col in range(side):
            x = col / (side - 1)
            value = (
                FLAT_WORD
                + 1400.0 * math.exp(-(((x - 0.30) ** 2 + (y - 0.38) ** 2) / 0.020))
                - 1100.0 * math.exp(-(((x - 0.64) ** 2 + (y - 0.46) ** 2) / 0.030))
                + 900.0 * math.exp(-(((x - 0.55) ** 2 + (y - 0.78) ** 2) / 0.018))
            )
            values.append(max(0, min(65534, int(round(value)))))
        rows.append(values)
    return rows


def nearest_4x(rows: list[list[int]]) -> list[list[int]]:
    """@summary 4x nearest-neighbour upsample of a 1024² field into the 4096² region field.

    @param rows 1024² source rows.
    @return 4096² rows.
    """
    out: list[list[int]] = []
    for row in rows:
        wide = [word for word in row for _ in range(4)]
        out.extend([wide] * 4)
    return out


def write_text(path: Path, text: str) -> None:
    """@summary Write UTF-8 text with LF line endings.

    @param path Destination path.
    @param text File text.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def mod_toml(regions: list[str]) -> str:
    """@summary Render ``mod.toml`` for a Schema 4 region mod.

    @param regions Declared region names in order.
    @return TOML text.
    """
    lines = ["schemaVersion = 4", 'contract = "simoder.region"', ""]
    for name in regions:
        lines += ["[[regions]]", f'name = "{name}"']
    return "\n".join(lines) + "\n"


def region_toml(name: str, width: int, height: int, map_entries: list[dict] | None = None) -> str:
    """@summary Render ``region.toml`` (including an optional ``[map]`` layout).

    @param name Region name.
    @param width Region width in meters.
    @param height Region height in meters.
    @param map_entries Optional ``[[map.cities]]`` entries: ``city``, ``x``, ``y`` and optional
        explicit box ``width``/``height`` meters (defaults: the city's extents).
    @return TOML text.
    """
    text = (
        f'name = "{name}"\n'
        f'levelNameKey = "region.{name}.name"\n'
        f'levelDescriptionKey = "region.{name}.description"\n'
        f"widthMeters = {width}\n"
        f"heightMeters = {height}\n"
    )
    if map_entries:
        text += "\n[map]\n"
        for entry in map_entries:
            text += "[[map.cities]]\n"
            text += f'city = "{entry["city"]}"\n'
            text += f'xMeters = {entry["x"]:.1f}\n'
            text += f'yMeters = {entry["y"]:.1f}\n'
            if "width" in entry:
                text += f'widthMeters = {entry["width"]:.1f}\n'
            if "height" in entry:
                text += f'heightMeters = {entry["height"]:.1f}\n'
    return text


def city_toml(
    region: str,
    city: str,
    width: int,
    height: int,
    raster: int,
    deposits: list[str],
) -> str:
    """@summary Render ``city.toml`` (square v1 rasters at ``raster`` class).

    @param region Owning region name.
    @param city City name.
    @param width City width in meters.
    @param height City height in meters.
    @param raster Authored raster class in pixels.
    @param deposits Declared deposit roles.
    @return TOML text.
    """
    lines = [
        f'name = "{city}"',
        f'nameKey = "city.{region}-{city}.name"',
        f'descriptionKey = "city.{region}-{city}.description"',
        f"widthMeters = {width}",
        f"heightMeters = {height}",
        f"rasterWidth = {raster}",
        f"rasterHeight = {raster}",
    ]
    if deposits:
        joined = ", ".join(f'"{role}"' for role in deposits)
        lines.append(f"deposits = [{joined}]")
    lines += ["", "[rasters]", f'"terrain.height" = {raster}']
    for role in deposits:
        if role in ("city.deposits.ore", "city.deposits.oil"):
            lines.append(f'"{role}" = {raster}')
    return "\n".join(lines) + "\n"


def locale_toml(regions: list[dict]) -> str:
    """@summary Render the merged ``locale/en.toml`` table.

    @param regions Region specs with ``name``, ``width``, ``height``, ``cities``.
    @return TOML text.
    """
    lines: list[str] = []
    for region in regions:
        name = region["name"]
        lines.append(f'"region.{name}.name" = "{region["title"]}"')
        lines.append(f'"region.{name}.description" = "{region["description"]}"')
        for city in region["cities"]:
            key = f"{name}-{city['name']}"
            lines.append(f'"city.{key}.name" = "{city["title"]}"')
            lines.append(f'"city.{key}.description" = "{city["description"]}"')
    return "\n".join(lines) + "\n"


def write_region_mod(out_dir: Path, mod: dict) -> None:
    """@summary Write one complete Schema 4 example tree.

    @param out_dir Example directory (``examples/<Name>``).
    @param mod Mod spec (``regions`` with city/terrain/deposit raster sources, ``dem`` optional).
    """
    if out_dir.exists():
        shutil.rmtree(out_dir)
    regions = mod["regions"]
    write_text(out_dir / "mod.toml", mod_toml([r["name"] for r in regions]))
    write_text(out_dir / "locale" / "en.toml", locale_toml(regions))
    dem = mod.get("dem")
    for region in regions:
        base = out_dir / "regions" / region["name"]
        write_text(
            base / "region.toml",
            region_toml(region["name"], region["width"], region["height"], region.get("map")),
        )
        # Region terrain field: fixed 4096² (flat 5696 or the DEM upsampled 4x).
        if region["terrain"] == "dem":
            rows = nearest_4x(dem)
            write_region_field(base / "terrain.png", rows)
        else:
            write_region_field(base / "terrain.png", None)
        for city in region["cities"]:
            city_dir = base / "cities" / city["name"]
            write_text(
                city_dir / "city.toml",
                city_toml(
                    region["name"],
                    city["name"],
                    city["width"],
                    city["height"],
                    RASTER_CLASS,
                    city.get("deposits", []),
                ),
            )
            height_rows = dem if city.get("dem") else None
            write_city_raster(city_dir / "height.png", height_rows)
            for role in city.get("deposits", []):
                kind = role.rsplit(".", 1)[-1]
                write_city_raster(city_dir / "masks" / f"{kind}.png", None, word=12000)


def write_region_field(path: Path, rows: list[list[int]] | None) -> None:
    """@summary Write the fixed 4096² region terrain raster (flat when ``rows`` is None).

    @param path Destination ``terrain.png`` path.
    @param rows Optional 4096² field rows.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    if rows is None:
        path.write_bytes(l16_png(REGION_FIELD_PX, REGION_FIELD_PX, flat_rows(FLAT_WORD, REGION_FIELD_PX)))
    else:
        path.write_bytes(l16_png(REGION_FIELD_PX, REGION_FIELD_PX, lambda row: rows[row]))


def write_city_raster(path: Path, rows: list[list[int]] | None, word: int = FLAT_WORD) -> None:
    """@summary Write a 1024² city raster (flat or DEM rows).

    @param path Destination raster path.
    @param rows Optional 1024² field rows.
    @param word Flat height word when ``rows`` is None.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    if rows is None:
        path.write_bytes(l16_png(RASTER_CLASS, RASTER_CLASS, flat_rows(word, RASTER_CLASS)))
    else:
        path.write_bytes(l16_png(RASTER_CLASS, RASTER_CLASS, lambda row: rows[row]))


def region(
    name: str,
    title: str,
    description: str,
    width: int,
    height: int,
    cities: list[dict],
    terrain: str = "flat",
    map_entries: list[dict] | None = None,
) -> dict:
    """@summary Region spec helper.

    @param name Region folder/name.
    @param title Locale display title.
    @param description Locale display description.
    @param width Region width in meters.
    @param height Region height in meters.
    @param cities City specs.
    @param terrain ``flat`` or ``dem``.
    @param map_entries Optional ``[map]`` layout (``city``, ``x``, ``y``; default box = the city's
        extents; an optional box ``width``/``height`` may only enlarge the real terrain footprint).
    @return Region spec dict.
    """
    return {
        "name": name,
        "title": title,
        "description": description,
        "width": width,
        "height": height,
        "cities": cities,
        "terrain": terrain,
        "map": map_entries or [],
    }


def city(
    name: str,
    title: str,
    description: str,
    width: int = 8192,
    height: int = 8192,
    deposits: list[str] | None = None,
    dem: bool = False,
) -> dict:
    """@summary City spec helper.

    @param name City folder/name.
    @param title Locale display title.
    @param description Locale display description.
    @param width City width in meters.
    @param height City height in meters.
    @param deposits Declared deposit roles.
    @param dem Use the DEM for ``height.png``.
    @return City spec dict.
    """
    return {
        "name": name,
        "title": title,
        "description": description,
        "width": width,
        "height": height,
        "deposits": deposits or [],
        "dem": dem,
    }


def specs(dem_rows: list[list[int]]) -> dict[str, dict]:
    """@summary Region examples emitted by the script generator.

    The migrated SuperFlat example is rebuilt with ``--legacy-mod``/``--convert``; the six
    synthetic region examples were removed from the published set, so the generator emits none.

    @param dem_rows Unused DEM rows kept for CLI compatibility.
    @return Empty mapping.
    """
    _ = dem_rows
    return {}

def provenance_relief() -> str:
    """@summary Provenance document for the generated-relief example.

    @return Markdown text (digests are filled by the caller).
    """
    return ""  # written by write_relief_provenance with digests


def write_relief_provenance(out_dir: Path) -> None:
    """@summary Write ``PROVENANCE.md`` for the generated-relief example with pinned digests.

    @param out_dir Example directory.
    """
    files = {
        "regions/relief/terrain.png": sha256((out_dir / "regions/relief/terrain.png").read_bytes()),
        "regions/relief/cities/relief-city/height.png": sha256(
            (out_dir / "regions/relief/cities/relief-city/height.png").read_bytes()
        ),
    }
    text = f"""# Provenance — RegionExampleGeneratedRelief

- **Authored by**: `scripts/generate_schema4_examples.py` (plain files only; no OpenSCP, no binary carrier).
- **Data**: deterministic analytic relief DEM from the generator — **not a real-world dataset**.
  No real-world elevation dataset is shipped with this repository; the earlier SuperFlat elevation
  export is a uniform flat field, so this example uses the analytic formula below. The generator
  accepts `--dem-u16le <1024x1024 little-endian u16>` to rebuild this example from a real DEM.
- **Formula** (`dem_words`, 1024², north-first rows, west-first columns):
  `word = 5696 + 1400*exp(-((x-0.30)^2+(y-0.38)^2)/0.020) - 1100*exp(-((x-0.64)^2+(y-0.46)^2)/0.030) + 900*exp(-((x-0.55)^2+(y-0.78)^2)/0.018)`
  with `x = col/1023`, `y = row/1023`, clamped to `0..=65534`, rounded to integer words.
- **Rasters**:
  - `regions/relief/cities/relief-city/height.png`: 1024² L16 PNG (8 km city class `1024`), DEM words.
  - `regions/relief/terrain.png`: 4096² L16 PNG (fixed region field), DEM upsampled 4× nearest-neighbour.
  - Both are lossless 16-bit greyscale PNGs (`pngBitDepth=16`, colour type 0, big-endian samples).
- **Pinned SHA-256**:
  - `regions/relief/terrain.png`: `{files['regions/relief/terrain.png']}`
  - `regions/relief/cities/relief-city/height.png`: `{files['regions/relief/cities/relief-city/height.png']}`
- **Regenerate**: `python scripts/generate_schema4_examples.py` (byte-identical on the pinned toolchain;
  `--check` verifies). **Validate**: `python scripts/validate_schema4_examples.py`.
"""
    write_text(out_dir / "PROVENANCE.md", text)


def run_migrate(legacy_mod: Path, out_dir: Path, convert: Path, report: Path | None) -> None:
    """@summary Run the DevTools migration CLI for the SuperFlat example.

    @param legacy_mod Legacy region-mod directory (``region.toon`` + ``assets/*.package``).
    @param out_dir Output Schema 4 tree (must be absent or empty; generator removes it first).
    @param convert Path to ``simoder-convert``.
    @param report Optional JSON report path.
    """
    if out_dir.exists():
        shutil.rmtree(out_dir)
    command = [str(convert), "migrate", "--mod", str(legacy_mod), "--out", str(out_dir)]
    if report is not None:
        report.parent.mkdir(parents=True, exist_ok=True)
        command += ["--json", str(report)]
    subprocess.run(command, check=True)


def generated_files(out_dir: Path) -> dict[str, str]:
    """@summary Map of generated relative file paths to SHA-256 for determinism checks.

    @param out_dir Output root.
    @return Relative path → digest.
    """
    return {
        path.relative_to(out_dir).as_posix(): sha256(path.read_bytes())
        for path in sorted(out_dir.rglob("*"))
        if path.is_file()
    }


def main(argv: list[str] | None = None) -> int:
    """@summary CLI entry point.

    @param argv Argument list (defaults to ``sys.argv[1:]``).
    @return Process exit code.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=EXAMPLES, help="examples root (default: repo examples/)")
    parser.add_argument("--legacy-mod", type=Path, help="legacy SuperFlat region-mod dir; runs simoder-convert migrate")
    parser.add_argument("--convert", type=Path, help="simoder-convert executable (with --legacy-mod)")
    parser.add_argument("--migrate-report", type=Path, help="optional migration JSON report path")
    parser.add_argument("--dem-u16le", type=Path, help="optional 1024x1024 little-endian u16 DEM source")
    parser.add_argument("--check", action="store_true", help="regenerate script examples to a temp dir and compare digests")
    args = parser.parse_args(argv)

    dem: list[list[int]] | None = None
    if args.dem_u16le:
        raw = args.dem_u16le.read_bytes()
        if len(raw) != RASTER_CLASS * RASTER_CLASS * 2:
            parser.error("--dem-u16le must be 1024x1024 little-endian u16 (2,097,152 bytes)")
        dem = [list(struct.unpack_from(f"<{RASTER_CLASS}H", raw, row * RASTER_CLASS * 2)) for row in range(RASTER_CLASS)]
    dem_rows = dem if dem is not None else dem_words()
    generated = specs(dem_rows)

    if args.check:
        with tempfile.TemporaryDirectory(prefix="simoder-schema4-examples-") as temporary:
            temp = Path(temporary)
            for name, mod in generated.items():
                write_region_mod(temp / name, mod)
                write_relief_provenance(temp / name) if name == "RegionExampleGeneratedRelief" else None
            committed_root = args.out
            mismatches = []
            for name in generated:
                expected = generated_files(committed_root / name) if (committed_root / name).exists() else {}
                actual = generated_files(temp / name)
                for path, digest in actual.items():
                    if expected.get(path) != digest:
                        mismatches.append(f"{name}/{path}")
                for path in expected:
                    if path not in actual and path != "PROVENANCE.md":
                        mismatches.append(f"{name}/{path} (extra committed file)")
            if mismatches:
                print("MISMATCH:", *mismatches, sep="\n  ")
                return 1
            print(f"check OK: {len(generated)} generated examples reproduce byte-identically")
            return 0

    out_root = args.out
    existing = {p.name for p in EXAMPLES.iterdir() if p.is_dir()} if EXAMPLES.exists() else set()
    for name, mod in generated.items():
        write_region_mod(out_root / name, mod)
        if name == "RegionExampleGeneratedRelief":
            write_relief_provenance(out_root / name)
        print(f"generated {name}")
    if args.legacy_mod:
        if not args.convert:
            parser.error("--legacy-mod requires --convert (path to simoder-convert)")
        run_migrate(args.legacy_mod, out_root / "RegionExampleSuperFlat", args.convert, args.migrate_report)
        print("migrated RegionExampleSuperFlat")
    else:
        print("skipped RegionExampleSuperFlat (pass --legacy-mod <dir> --convert <simoder-convert> to rebuild via migrate)")
    _ = existing
    return 0


if __name__ == "__main__":
    sys.exit(main())
