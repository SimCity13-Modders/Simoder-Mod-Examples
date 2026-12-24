# Provenance — RegionExampleSuperFlat

This example is the **shipped 8 km SuperFlat region** migrated from the installed **legacy** region
mod into the editable Schema 4 source tree by the DevTools migration CLI. No OpenSCP authoring and no
binary carrier are involved.

## Source (pinned)

- Installed legacy mod: `<SimCity Install>\mods\simoder.superflat-region` (`region.toon` +
  `assets/superflat.package`).
- Source package: `assets/superflat.package`, **73,822,756 bytes**, **713 DBPF entries**,
  SHA-256 `79ccf121675630f063e4f005d667011df7c657eb7b3c22c9e0e50a3a4236a095`.
- Note: an **earlier** package revision (`fbd6be45…`, 73,814,875 bytes) was superseded; provenance
  here pins the package the committed tree was actually migrated from (`79ccf121…`).
- Migration tool: `Simoder-DevTools` `simoder-convert migrate` (`simoder-convert` 0.2.0,
  Simoder-DevTools `8498a35`, Simoder `e1abbe8`), report schema
  `simoder.convert.schema4-migrate.v1`.

## Command (rebuild)

```powershell
# from Simoder-Mod-Examples, with simoder-convert built in Simoder-DevTools:
cargo build --manifest-path ../Simoder-DevTools/Cargo.toml -p simoder-convert --offline
python scripts/generate_schema4_examples.py `
  --legacy-mod "<SimCity Install>\mods\simoder.superflat-region" `
  --convert ..\Simoder-DevTools\target\debug\simoder-convert.exe
# or directly:
..\Simoder-DevTools\target\debug\simoder-convert.exe migrate `
  --mod "<SimCity Install>\mods\simoder.superflat-region" `
  --out examples\RegionExampleSuperFlat --json migrate-report.json
```

The migrate command exits 0, verifies every extraction round-trip, validates the emitted tree with
the single validator (`simoder-mods::schema4::load_region_mod`) before writing, and emits only
plain source files: TOMLs, L16 PNG rasters and locale TOML. `city.egb` is intentionally omitted —
the 8 km city state is re-synthesized at mount.

## Pinned anchors (from the migration report)

- Template `OpenSCPHalfCoast`; metadata `0A98EAF0:77FA899E:4529F96F`; region environment
  `0x6BEC5DFF`; city environment `0xE11F2425`; city uid `1026`; region extents `8192 m`;
  authored raster class `1024 px`.
- Deposits: `city.deposits.coal`, `city.deposits.ore`, `city.deposits.oil`,
  `city.deposits.water`; masks `coal`/`ore`/`oil`/`water` resampled from the non-zero
  shipped state maps by the inverse `2×` nearest replication (runtime downsamples `2×2 sum/4`).
- Locale (4 pinned values, emitted to `locale/en.toml`):
  - `region.superflat.name` = "Half Coast"
  - `region.superflat.description` = "An eight-kilometre coast with one city."
  - `city.superflat-city.name` = "East Shore"
  - `city.superflat-city.description` = "A highway crosses the eastern half."
- Digests reported by migration: height words `477c1ef7…`; terrain field `0b3cf04e…`; F0
  instance set `94168aff…`; city F0 payload `a54ce76a…`; manifest `d91bc74c…`.
- EcoData (ED) terrain material: legacy region ED tiles `03E421ED:6BEC5DFF:<inst>` ×341 are the
  donor flat A8R8G8B8 `0x00FF00FF` (R=soil 255, G=forest 0, B=groundwater 255). `simoder-convert
  migrate` extracts the ED mip0 tiles into the fixed `2048²` field and emits
  `regions/superflat/eco.png` RGB8 (`R=soil, G=forest, B=groundwater`), verifying the full
  341-tile pyramid round-trip; the migrated legacy value is donor flat soil `(255, 0, 255)` (byte-exact
  round-trip). **This example keeps the donor flat-soil `eco.png`: R=soil 255, G=forest/tree
  density 0, B=groundwater 255 → ED words `0x00FF00FF`.** The engine derives grass from soil and
  groundwater (`grassAmount = sqrt(soil * groundwater)`), so this renders smooth green grass/cut-fill
  with no trees. It does **not** use `(0, 255, 0)` as a "grass" fill: that encodes forest/tree
  density 255 (`0x0000FF00`), which made un-stamped/outer 2048 m terrain pages bake dense canopy
  patches on East Shore. The 6 synthetic examples omit `eco.png` → the
  same donor soil default (no change).
- UI artwork (four shipped `2F7D0004:0:<fnv1_lower(template_rule)>` PNG entries; FNV-1 over the
  lowercased rule name, `simoder_core::fnv1_name_hash`): `ui.isometricMap` = `OpenSCPHalfCoast_IsometricMap`
  → `473C0D98` (28,708 B, 1280×720) → `images/map.png`; `ui.loadingBackdrop` =
  `OpenSCPHalfCoast_LoadingBackDrop` → `F7011803` (92,655 B, 512×512) → `images/loading-backdrop.png`;
  `ui.browseSellSheet` = `BrowseSellSheet_OpenSCPHalfCoast` → `5803C18E` (92,655 B, 512×512) →
  `images/browse-sell-sheet.png`; `ui.thumb` = `thumb-OpenSCPHalfCoast` → `21F2F3A5` (92,655 B,
  512×512) → `images/thumb.png`. The migrator emits them as PNG pass-through plus `[imageSlots]` in
  `region.toml`; synthesis re-emits them as `UiImage` entries at `2F7D0004:0:<fnv1_lower(rule)>`
  for the declared template (`for_region("superflat")` → `thumb-superflat` etc.).
  (Earlier migrations skipped these images because the extractor used the FNV-1a variant; fixed to
  the legacy FNV-1 lowercased rule and the tree re-migrated from the pinned package.)
- Unmapped legacy entries (ED tiles, donor region props, routes, UI registries) are reported by the
  migration; the Schema 4 runtime re-synthesizes what it owns. No `.package` is retained.

## Committed files (SHA-256)

| file | bytes | SHA-256 |
| --- | ---: | --- |
| `mod.toml` | 78 | `d91bc74c9b228ba4efdc10ca10978f1e038d03201eb1c67c14beea191caea6a6` |
| `locale/en.toml` | 230 | `204905c9db109148eed2e4c2803f6347490138b608144306dc746720e8dd4e32` |
| `regions/superflat/region.toml` | 340 | `a455fd4e9d300d3089ef4272bb5d585f2fcebeb214d600c73656eb615ba501c7` |
| `images/map.png` | 28708 | `77160bf5fabf403bb4b0cef968634c21254e40ad285400f3bc8ab793031df3d7` |
| `images/thumb.png` | 92655 | `1febcba408afc29f571a545626429a85abbcf3d3fbf23da18e4c4c36e023400f` |
| `images/loading-backdrop.png` | 92655 | `1febcba408afc29f571a545626429a85abbcf3d3fbf23da18e4c4c36e023400f` |
| `images/browse-sell-sheet.png` | 92655 | `1febcba408afc29f571a545626429a85abbcf3d3fbf23da18e4c4c36e023400f` |
| `regions/superflat/eco.png` | 16754 | `e81f6558a3118622134473f2bf49bec97b63f708fe8081fa7df33bc160a567c2` |
| `regions/superflat/terrain.png` | 42,173 | `a62de16f6d26343a85d2c7d7c1c2d6fcd42e00b17ff70e51f369026415e72686` |
| `regions/superflat/cities/superflat-city/city.toml` | 368 | `326eed1dfe55e0681fa95b4defb47d1176c55f94fa09c787523850820ff5e1c0` |
| `regions/superflat/cities/superflat-city/height.png` | 4,181 | `c6a1414f8973044d3cdc3c622cb586ae303b9b2d1a6559efe2c297263d7a29e4` |
| `regions/superflat/cities/superflat-city/masks/coal.png` | 4,178 | `147eba7ab0627d817278686af69621bf8bd77b0461270a8f90a46ad87b3c8cae` |
| `regions/superflat/cities/superflat-city/masks/ore.png` | 4,178 | `147eba7ab0627d817278686af69621bf8bd77b0461270a8f90a46ad87b3c8cae` |
| `regions/superflat/cities/superflat-city/masks/oil.png` | 4,178 | `147eba7ab0627d817278686af69621bf8bd77b0461270a8f90a46ad87b3c8cae` |
| `regions/superflat/cities/superflat-city/masks/water.png` | 4,178 | `147eba7ab0627d817278686af69621bf8bd77b0461270a8f90a46ad87b3c8cae` |

(All four masks digest identically because the shipped state masks are identical — verified
by the migration report.)

## Validation

```powershell
..\Simoder-DevTools\target\debug\simoder-convert.exe inspect --mods examples\RegionExampleSuperFlat
# -> "mod examples\RegionExampleSuperFlat: valid", exit 0
python scripts/validate_schema4_examples.py
```

Status: **validator 0**; 8 km single-city mount is the supported Schema 4 synthesis shape (live
in-game verification of this migrated tree was not recorded in this repository).
