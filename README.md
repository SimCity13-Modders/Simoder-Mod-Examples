# Simoder-Mod-Examples

[![Download Latest (Nightly)](https://img.shields.io/github/last-commit/SimCity13-Modders/Simoder-Mod-Examples/main?label=Download%20latest%20(nightly)&logo=github)](https://github.com/SimCity13-Modders/Simoder-Mod-Examples/archive/refs/heads/main.zip)
[![Download Latest Release](https://img.shields.io/github/v/release/SimCity13-Modders/Simoder-Mod-Examples?label=Download%20latest%20release&logo=github)](https://github.com/SimCity13-Modders/Simoder-Mod-Examples/releases/latest)
[![Star](https://img.shields.io/github/stars/SimCity13-Modders/Simoder-Mod-Examples?style=social)](https://github.com/SimCity13-Modders/Simoder-Mod-Examples/stargazers)

**Simoder-Mod-Examples** is a curated collection of self-contained example mods for **Simoder**, demonstrating `simoder.authoring` (Schema 2) manifests across Luau scripts, `Simoder-Base` APIs, `PROP` overrides, TOML declarations, TypeScript authoring, and renderer shader packs, plus **Schema 4** (`simoder.region`) region mods authored from plain files. No game assets or runtime binaries are included.

## Dependencies & Requirements

- **Runtime**: [Simoder](https://github.com/SimCity13-Modders/Simoder) (`d3d9.dll`) + [Simoder-Base](https://github.com/SimCity13-Modders/Simoder-Base) (`mods/simoder.base`)
- **Offline verification (optional)**: Python 3.11+ and CMake 3.20+

## Installation

1. Install [Simoder](https://github.com/SimCity13-Modders/Simoder) and [Simoder-Base](https://github.com/SimCity13-Modders/Simoder-Base).
2. Download the examples from the **Release** or **Nightly** badge above (or clone this repository).
3. Copy any example folder from `examples/<Project>/` into `<SimCity Install>\mods\<Project>\`:

```text
<SimCity Install>/
  mods/
    BaseApiExample/
      mod.toml
      scripts/...
```

4. Launch SimCity and enable the example mod from the in-game **Mods** menu.

---

## Included Examples

| Example | Demonstrated Features |
| --- | --- |
| `BaseApiExample` | `Simoder-Base` (`api-luau-alpha-v1`) read-only snapshots and lifecycle subscription |
| `RegionEngineProbe` | region-engine contract: register a `4096 m` environment, owner-scoped selection, revert to the stock `2048 m` path |
| `RegionEnvironmentProbe` | automatic environment adoption: register the profile of a city's own environment and report the selection the engine made when that city is entered |
| `LuauExample` | Luau lifecycle callbacks, local `require` module loading, and periodic logging |
| `PropApiExample` | Owner-scoped scalar `PROP` override through Simoder-Base `api.props` using canonical symbols (`building.sanitizer`, `prop.upkeep_cost`) |
| `TOMLExample` | Declarative `[[patches]]` scalar `PROP` override using canonical symbols (`building.sanitizer`, `prop.upkeep_cost`) |
| `TypeScriptExample` | TypeScript-authored lifecycle example with pinned SDK declarations |
| `RegionExampleSuperFlat` | Schema 4: the shipped 8 km SuperFlat region migrated from the legacy package (4 UI images + `[imageSlots]`; donor flat-soil `eco.png` = smooth grass with zero tree density, provenance in its `PROVENANCE.md`) |
| `FilmicGradeShader` | Renderer bridge shader pack (`requiredCapabilities = ["renderer.shader"]`): warm HDR-to-LDR filmic grade for the two retail tonemap passes, selected through the Alpha 0.4 Base `api.renderer` lifecycle (offline-validated; see its README for recorded live status) |

## PROP override examples

`PropApiExample` and `TOMLExample` both target the verified Sanitizer building definition
(`building.sanitizer`) and its verified maintenance/operating-cost property (`prop.upkeep_cost`,
`float`). Both names resolve through Simoder's canonical symbol dictionary
(`simoder_formats::symbol_dictionary`), so neither example declares `[symbols.resources]`/
`[symbols.properties]` aliases or raw hex IDs:

- `PropApiExample` is a Luau script mod: `mod.toml` declares
  `requiredCapabilities = ["props.read", "props.write"]`, and `scripts/main.luau` reads and writes
  `api.props.getFloat("building.sanitizer", "prop.upkeep_cost")` /
  `api.props.setFloat("building.sanitizer", "prop.upkeep_cost", 345)`. The override is owner-scoped
  and ephemeral: disabling the mod restores other owners or vanilla values.
- `TOMLExample` is declarative: `mod.toml` declares `[[patches]]` with
  `target = "building.sanitizer"` and `[[patches.properties]]` with `name = "prop.upkeep_cost"`,
  `type = "float"`, `operation = "set"`, `value = 345.0`.

Canonical names need no catalog declaration; an unknown name fails closed naming
`SYMBOL_DICTIONARY_VERSION`. The canonical dictionary owns the native identities and types, so the
examples do not repeat them.

## Filmic Grade shader PoC (`FilmicGradeShader`)

A graphics-changing example for the renderer bridge: a normal Schema 2 mod that ships one strict
HLSL shader pack under `shader-packs/filmic-grade/` and selects it on enable (clearing it on disable)
through Simoder-Base's `api.renderer` facade. The pack replaces the retail HDR-to-LDR tonemap output
with a warm golden-hour grade in both the standard in-city view (`filmicMapPS`) and the DoF/TAA view
(`hejlToneMapPS`); a minimal tint-only payload is included for A/B. The pack targets the verified
10.3.6.0 retail build and fails closed to retail on any validation, compile, or creation failure.

**Status (Alpha 0.4 host):** the example targets the Alpha 0.4 Simoder host, where the renderer bridge
is compiled into the shipped `d3d9.dll` (no feature flag) and Simoder-Base exposes `api.renderer`; the
early `onEnable` warning is expected because `select` is asynchronous and applies at the next `Present`.
Repository tests validate the pack manifest, tree and digests offline (they do not run the game or
compile HLSL). Live verification was recorded on the Alpha 0.4 renderer-bridge lineage for the pinned
retail 10.3.6.0 build: both tonemap targets compiled and became active, and enabling/disabling while a
city was loaded showed the warm grade and returned to retail on clear. The final Alpha 0.4 release
candidate has not been independently re-verified for this example here. On a host without `api.renderer`
the mod logs `unavailable` and changes nothing. See
[`examples/FilmicGradeShader/README.md`](examples/FilmicGradeShader/README.md) for requirements,
install/enable steps, expected visuals, A/B tuning, reload/refresh workflow, troubleshooting, and the
pinned baseline SHA-256 values.


## Schema 4 region example

The published Schema 4 region example is `RegionExampleSuperFlat` (`schemaVersion = 4`,
`contract = "simoder.region"`): TOML declarations, lossless 16-bit greyscale PNG `.png` fields,
locale TOML and provenance Markdown. It is the shipped 8 km SuperFlat region migrated from the
legacy package by the DevTools migration CLI (`simoder-convert migrate`); no `.package` carrier or
opaque blob is shipped. `RegionEngineProbe` and `RegionEnvironmentProbe` are contract probes and
remain alongside it; the other synthetic region examples are not part of the published set.

| Example | Region / cities | Geometry | Validator | Synthesis / mount today |
| --- | --- | --- | --- | --- |
| `RegionExampleSuperFlat` | `superflat` 8 km; 1 city 8 km; 4 deposit masks | square; class 1024; fixed 4096² terrain | exit 0 | **8 km single-city: mountable** (migrated shipped region; live not verified) |

- **A city's map box is its real terrain extent:** the default box is the city's
  `widthMeters`/`heightMeters`, and an authored `widthMeters`/`heightMeters` may only enlarge
  the footprint — a smaller box is rejected with `invalid-map-box`, because otherwise a fake small
  box would hide overlapping or out-of-bounds cities. Bounds and pairwise overlap checks use the real
  (effective) footprint; touching edges are allowed. Absent `[map]` keeps the legacy zero-position
  behaviour.
- `RegionExampleSuperFlat` (migrated by `simoder-convert migrate`) **omits `[map]`**: the legacy
  metadata has no map layout; absent `[map]` keeps the canonical zero position (`mapGeometry`
  absent, city-list position zero).
- The layout is validated by the same `invalid-map-position` / `invalid-map-box` /
  `map-position-out-of-bounds` / `overlapping-map-boxes` rules as any Schema 4 mod; icon footprint
  fractions come from the city/region extents (ADR-0004), not from the boxes.

**Raster sizes:** the authored raster class is `1024 px` for 2/4/8 km cities (the smallest class at or
above the policy-derived side); the policy-derived data sides scale with the extent —
`derive_secondary_sides` gives F0 height `256²/512²/1024²` and control `1024/2048/4096` px for
2/4/8 km (2 m/px control, 8 m/px height). City `height.png` files are the authored `1024²` class.

**Install (Schema 4 region examples):** copy one example directory into
`<SimCity Install>/mods/<ExampleName>/` (the directory name is the mod id), then start the game. The
startup loader validates, allocates and synthesizes the region; the derived package is cached under
`mods/cache/regions/<mod-id>/<source-digest>/` (delete the cache freely — the source tree is the only
truth). Schema 4 mounts at **startup only**; editing a tree requires a restart (no hot reload yet).
The synthetic examples omit `regions/<region>/eco.png` → the donor flat soil ED default;
`RegionExampleSuperFlat` carries the same donor flat-soil `eco.png` (R=soil 255, G=forest/tree
density 0, B=groundwater 255 → smooth grass with no trees). Do not use `(0,255,0)` as a grass
fill: its green channel is forest/tree density 255 and produces canopy patches on un-stamped pages.
Do not install the same example twice or copy `.package` files into a Schema 4 tree — any
`.package`/`.scmod`/DBPF container in a mod is rejected (`disallowed-container`).

**Rebuild & validate:**

```powershell
# rebuild the six script-generated examples deterministically (byte-identical on the pinned toolchain)
python scripts/generate_schema4_examples.py
python scripts/generate_schema4_examples.py --check

# rebuild RegionExampleSuperFlat from the installed legacy mod with the DevTools CLI
cargo build --manifest-path ../Simoder-DevTools/Cargo.toml -p simoder-convert --offline
python scripts/generate_schema4_examples.py `
  --legacy-mod "<SimCity Install>\mods\simoder.superflat-region" `
  --convert ..\Simoder-DevTools\target\debug\simoder-convert.exe

# validate every example with the single Schema 4 validator (simoder-convert inspect -> load_region_mod)
# (resolves --convert, %SIMODER_CONVERT%, ../Simoder-DevTools/target/{debug,release}, or PATH)
python scripts/validate_schema4_examples.py --check-generate
```

`simoder-convert inspect --mods examples/<ExampleName>` exits `0` for every example; the validation
script also checks that no `.package`/`.scmod`/DBPF container exists anywhere under `examples/`, and
that the validator rejects a non-square extent (`invalid-extent`) and a stray `.package`
(`disallowed-container`).

Provenance and pinned SHA-256 digests: [`examples/RegionExampleSuperFlat/PROVENANCE.md`](examples/RegionExampleSuperFlat/PROVENANCE.md).
Source-mod provenance for the SuperFlat migration is the installed legacy mod's
`assets/superflat.package` (73,822,756 B, SHA-256 `79ccf121…`).

## Offline Verification & Packaging

```powershell
cmake -S . -B build -DBUILD_TESTING=ON
ctest --test-dir build -C Debug --output-on-failure
cmake --install build --prefix build/stage
```

`-C Debug` is required with a multi-config generator (the default Visual Studio generator); without it CTest reports every test as `Not Run`.

To additionally run SDK provenance checks against a local [Simoder-SDK](https://github.com/SimCity13-Modders/Simoder-SDK) checkout at the exact clean revision pinned in `sdk.lock.json`, pass `-DSIMODER_SDK_SOURCE_DIR=<path-to-Simoder-SDK>`.

Host/Base conformance fixtures are owned by the Simoder and Simoder-Base test suites; this repository
contains authored examples and their source/package validation only.
