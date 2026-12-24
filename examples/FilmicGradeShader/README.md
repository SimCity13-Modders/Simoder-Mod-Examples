# Filmic Grade (Shader PoC)

A graphics-changing example mod for the **renderer bridge**: it ships one HLSL shader pack and
switches it on through Simoder-Base's `api.renderer` facade on the Alpha 0.4 host. The pack replaces
the retail HDR-to-LDR tonemap output with a warm "golden hour" grade (warm tint, higher saturation,
slightly more contrast) for the standard in-city view and for the DoF/TAA city view.

> **Status on the Alpha 0.4 host: offline-validated by repository tests; live verification recorded on
> the Alpha 0.4 renderer-bridge lineage.**
>
> - **Supported host/runtime:** the Alpha 0.4 Simoder `d3d9.dll`, where the renderer bridge is compiled
>   into every production build with no feature flag, together with a Simoder-Base build that exposes
>   the `api.renderer` facade, on the pinned retail 10.3.6.0 build. A host without `api.renderer` logs
>   `FILMIC_GRADE: unavailable: ...` and changes nothing.
> - **Offline validation:** `tests/test_examples.py` checks the strict pack manifest, file tree,
>   target/payload SHA-256 values, id consistency and the `renderer.shader` capability. The repository
>   tests do not launch the game or compile HLSL.
> - **Live verification (recorded 17-18.12.2026, retail 10.3.6.0, region 52 / city 96, preset high):**
>   on the Alpha 0.4 renderer-bridge lineage, `api.renderer.select("filmic-grade")` activated the pack
>   after the engine's startup D3D9 Reset; bridge status reported `bootstrapped=true`,
>   `activePack=filmic-grade`, `overridesCompiled=2` and `programs.activeOverrides=2`; both targets
>   (`ps3:547fe687…:1480` = `filmicMapPS`, `ps3:be89135…:952` = `hejlToneMapPS`) reported
>   `override.status=active`; clear/reselect and reload/refresh worked; and enabling/disabling while a
>   city was loaded showed the warm grade and returned to retail on clear. That run used an Alpha 0.4
>   development host build with the automation feature enabled; the final Alpha 0.4 release candidate
>   has not been independently re-verified for this example here.
> - `select` is asynchronous (it stages a pending generation applied at the next `Present`); the
>   immediate `onEnable` status can still report `activePack=nil`, so the mod logs an expected warning.
>   The generation becomes active within a frame and is visible via MCP `simoder.renderer.status`.
> - If a target hash mismatches, the bridge fails closed to retail and logs
>   `BRIDGE target-miss ... observed=<id>`. Live capture evidence is kept as ignored working data
>   outside the tracked repository.

## What the mod does

- **On enable**, `scripts/init.luau` checks the `api.renderer` facade, calls
  `api.renderer.select("filmic-grade")`, and logs the bridge status (`activePack`, `generation`,
  `overridesCompiled`, `lastError`). If the immediate select fails (for example a concurrent
  refresh is still committing), it logs `select failed; refreshing and retrying`, calls
  `renderer.refresh()` when available and retries the select once. If `api.renderer` is missing
  or selection is still denied, it logs the reason and stays loaded without raising.
- **On disable**, it calls `api.renderer.select(nil)` (only if it owns a selection) and logs the
  resulting status, so disabling the mod returns the renderer to retail (or the previously active pack).
- **The pack** overrides two full-screen tonemap pixel shaders: `filmicMapPS` (primary, standard
  in-city view) and `hejlToneMapPS` (secondary, DoF/TAA city view). Both apply the same grade.
- **No D3D9 hook, game-memory write, game-data edit, or private bridge access** is used: only the public
  shader-pack manifest contract plus Base `api.renderer`. The host compiles and applies the HLSL; any
  manifest, compile, or creation failure falls back to the built-in baseline/retail.

## Requirements

- The **Simoder Alpha 0.4** host: the renderer bridge is compiled into the shipped `d3d9.dll` with no
  feature flag and provides creation-time override, live handle swap at the `Present` boundary,
  D3D9 Reset retention and automatic active-pack hot reload.
- A **Simoder-Base** build exposing the `api.renderer` facade: `status()`, `packs()`,
  `programs(filter)`, `inspect(id)`, `errors()`, `select(packId|null)`, `reload()`, `refresh()`.
  Without it the mod loads, logs `unavailable`, and leaves the game at retail.
- The verified retail build pinned by the pack: game build `10.3.6.0`, `SimCity.exe` SHA-256
  `4e5f136a7bf58a52c4b97ed9c9a615a118d4a696e13aa8caa6a0a51fd4516d35`, `.text` SHA-256
  `d187c19201972abebcaa2fa5d8e38263d7a0b0fc3b6803d646636afb14c49d39` (from Simoder `config.rs`). An
  unverified or disabled runtime does not bootstrap packs.
- **Optional:** an MCP client with the host renderer tools (`simoder.renderer.status`, `packs`,
  `programs`, `errors`, `validate`, `select`, `reload`, `refresh`) for inspection, A/B and frame capture.
  The mod itself does not require MCP.
- No compiler or SDK is needed to install this example: the pack ships HLSL source only, compiled by
  the game's `d3dx9_43.dll` through the bridge.

## Files

```text
FilmicGradeShader/
  mod.toml                          Schema 2 authoring mod; requiredCapabilities = ["renderer.shader"]
  scripts/init.luau                 lifecycle: select on enable, clear on disable, log status
  shader-packs/filmic-grade/
    pack.toml                       strict pack manifest v1 (schema = 1)
    shaders/filmic_grade.hlsl       primary payload (retail Hejl tonemap + grade)
    shaders/hejl_grade.hlsl         secondary payload (retail gamma-only tonemap + grade)
    shaders/filmic_tint.hlsl        minimal A/B payload (retail tonemap + warm tint, unused by default)
  README.md
```

The pack directory contains only `pack.toml` and `shaders/**`; the pack loader rejects any other file.
Do not copy analysis, evidence or documentation files into the pack directory. The directory name must
equal `pack.id` (`filmic-grade`).

## Pack targets and pins

| Override | Role | Target baseline | Baseline SHA-256 | Payload | Payload SHA-256 |
| --- | --- | --- | --- | --- | --- |
| Primary (enabled) | `filmicMapPS` tonemap+gamma (standard in-city view) | `ps3:547fe6871bf61ade:1480`, 1480 B, `ps`/`baseline` | `716b0f06a2fc6eb1b7cccfc44a2d0fd0962a7ff557ad61216bf7068dd98cabdc` | `shaders/filmic_grade.hlsl` | `7c8ae613bbb97eba11444027d00a99969580311a994970513b90ce718007e6f3` |
| Secondary (enabled) | `hejlToneMapPS` gamma-only tonemap (DoF/TAA city view) | `ps3:be89135ce95444aa:952`, 952 B, `ps`/`baseline` | `c71fda8f366e639692a2fd0d919c8dc5afc7b4c1e4e75e290b7fffcaee345ece` | `shaders/hejl_grade.hlsl` | `56b360c3dae82b373dbd34abf1f2c6dcad15943ee9ce876f8e02c188bc8afa5a` |
| A/B option (commented out) | `filmicMapPS` tonemap+gamma | same as primary | same as primary | `shaders/filmic_tint.hlsl` | `e2f261c184e60535e0f31479486a073abd1c288803747845fbdadf6b8be72a5d` |

Both baseline targets were byte-identical across the four retail `0x40212004` shader caches (`q0..q3`)
and the upstream-expected `q0` cache; the live draw capture prefix FNV and byte lengths match
(`0a142cd7ce0d43cc`/1480 and `fb346b63151455a3`/952). `role = "sky"` is advisory only; matching is by
`stage` + `match` + `sha256` + `bytes` (plus the optional `id` consistency check). The primary target is
`filmicMapPS` (`q0 0x00614DA2`, `q1 0x0062D315`, `q2 0x00652071`, `q3 0x00654037`); the secondary is
`hejlToneMapPS` (`q0 0x006153D8`, `q1 0x0062D94B`, `q2 0x006526A7`, `q3 0x0065466D`).

## Installation and enable

1. Copy this directory into your SimCity mods root, for example:

   ```text
   <SimCity Install>/mods/FilmicGradeShader/
     mod.toml
     scripts/init.luau
     shader-packs/filmic-grade/pack.toml
     shader-packs/filmic-grade/shaders/*.hlsl
   ```

   The folder name is not the mod id; the host reads `metadata.id = "simoder.filmic-grade"` from
   `mod.toml`. The pack is discovered at `<enabled mod directory>/shader-packs/filmic-grade/`.
2. Launch SimCity and enable **Filmic Grade (Shader PoC)** in the in-game **Mods** menu. Enabling a mod
   that declares `renderer.shader` is the consent decision; packs from disabled mods are never discovered.
   **Discovery timing:** the Alpha 0.4 host reconciles live pack authorization before the mod's
   `onEnable` runs, so enabling a mod with a valid pack normally discovers and selects it in the same
   pass. If pack discovery has not reached the renderer yet (for example a concurrent refresh is still
   committing), the script calls `renderer.refresh()` when available and retries `select` once. You can
   also run `simoder.renderer.refresh` and re-enable or reselect the mod. A mod enabled at startup with
   a valid pack selects immediately.
3. Enable the mod (before or while a city is loaded). Selection is staged immediately and applied at
   the next `Present`; look for the `FILMIC_GRADE:` lines in the mod log and the `BRIDGE` lines from
   source `simoder.renderer` (`simoder/logs/sc13modloader.log`).
4. Optional pre-selection check with MCP: `simoder.renderer.packs` should list `filmic-grade` as
   `loaded` with owner `simoder.filmic-grade`, and `simoder.renderer.validate {packId:"filmic-grade"}`
   should return the two compiled target summaries. `simoder.renderer.status` should then show
   `activePack = "filmic-grade"`, `overridesCompiled = 2`, `generation >= 1`.

**Standalone alternative:** the host also discovers host-owned packs at
`<game root>/simoder/shader-packs/filmic-grade/` (copy only `pack.toml` + `shaders/`). That route does
not use this mod or the `renderer.shader` capability; select it with the host tool
`simoder.renderer.select {packId:"filmic-grade"}`. This mod's script selects its own mod-owned pack and
may be refused for a pack it does not own.

## Expected visual change

A global warm golden-hour shift across the 3D scene rendered through the tonemap pass: sky warmer,
grass more yellow-green, buildings/roads slightly warmer; higher saturation (1.30) and contrast (1.10)
with a small lift (0.015) and warm tint `(1.10, 1.02, 0.86)`; Rec.709 luma is used for saturation. The
grade is applied **after** the retail tonemap + game gamma and clamped with `saturate`, so alpha stays
`1.0`. HUD/2D overlays drawn after the tonemap on the same LDR target are expected to stay ungraded.
No geometry, sampler, render-target format, water, or physics behavior changes.

Design constants in `shaders/filmic_grade.hlsl` and `shaders/hejl_grade.hlsl`: `kSaturation = 1.30`,
`kContrast = 1.10`, `kLift = 0.015`, `kTint = (1.10, 1.02, 0.86)`, `kLuma = (0.2126, 0.7152, 0.0722)`.
`shaders/filmic_tint.hlsl` keeps retail tonemap+gamma and multiplies by `kTint = (1.12, 1.02, 0.84)`
(one extra instruction: 21 vs 20 slots). Offline compile evidence from the PoC: `filmic_grade.hlsl`
908 B / 25 executable instructions; `filmic_tint.hlsl` 812 B / 21; `hejl_grade.hlsl` 524 B / 16
(benign warning X3571 for `pow` on possibly negative input, same construct as the retail formula).

## A/B: `filmic_tint.hlsl` vs `filmic_grade.hlsl`

The shipped default applies the full grade to both views (`filmic_grade.hlsl` + `hejl_grade.hlsl`).
For the smallest, most attributable first A/B, use the retail tonemap plus one warm tint multiply:

1. Edit `shader-packs/filmic-grade/pack.toml`: comment out **both** active `[[overrides]]` blocks and
   uncomment the `filmic_tint.hlsl` block at the bottom. Its target and payload SHA-256 values are
   already correct. (For a single-pass grade test instead, just comment out the second `hejl_grade`
   block.)
2. Apply the edit with `simoder.renderer.reload` (re-reads the active pack from disk) or
   `simoder.renderer.refresh` (rediscovers packs and recompiles); with Base available,
   `api.renderer.reload()` / `api.renderer.refresh()` do the same. Selection is in-memory only.
3. Capture before/after frames at the same city, pose, time of day and weather. The tint-only pack
   should show a clearly visible warm cast with no tonemap-shape change; the full grade should be
   visibly more saturated/contrasty. Expect `BRIDGE reload pack=filmic-grade ... generation=<n+1>
   overrides=1` (or `2`) and no `target-miss`/`create-fallback`.
4. To go back, restore `pack.toml` and `reload`/`refresh` again (or select `null` for retail).

After editing any `.hlsl` file, **update the matching `payload.sha256` in `pack.toml`** or the reload is
rejected and the previous generation stays active. Compute it with:

```powershell
(Get-FileHash -Algorithm SHA256 .\shader-packs\filmic-grade\shaders\filmic_grade.hlsl).Hash.ToLower()
```

## Hot-reload, Reload and Refresh workflow

The Alpha 0.4 bridge supports explicit `reload`/`refresh`/`select` calls and also watches the active
pack root: after two consecutive stable content scans (750 ms poll interval) it recompiles the active
pack, stages a new generation at the next `Present`, and records `hot-reload-rejected` while keeping
the previous generation active if the edit is invalid. Manual `reload`/`refresh`/`select` take
precedence over the watcher. The table below describes the explicit actions:

| Action | What it does | When to use |
| --- | --- | --- |
| `reload` | Re-reads the **active** pack root from disk (manifest + payload); validates digests, recompiles from source (cache keyed by payload SHA-256), and stages a new generation for the next `Present`. An invalid edit leaves the previous generation active and records `reload-rejected: ...`. | You edited HLSL or `pack.toml` and updated hashes, with the pack already selected. |
| `refresh` | Rediscovers packs from live authorized roots, invalidates the active pack's compile cache, and recompiles/stages the active pack. If the active pack disappeared, stages a Clear to retail. | Pack was rejected at startup, files/directories changed, or you want a clean cache invalidation. |
| `select(packId)` | Compiles the already-loaded pack (or clears with `null`) and stages a new generation for the next `Present`. Does **not** re-read files from disk. | Enabling the mod, or switching selection back to the pack. After editing files, use `reload`/`refresh` first. |

With MCP, invoke `simoder.renderer.reload` / `simoder.renderer.refresh` / `simoder.renderer.select`.
With Base `api.renderer`, use `reload()` / `refresh()` / `select(...)`. Without either, disable and
re-enable the mod to re-select (this uses the already-loaded payload; restart the game to rediscover and
reload files).

**Live hot-swap:** on the Alpha 0.4 host, selecting `filmic-grade` aliases the already-created
`filmicMapPS`/`hejlToneMapPS` handles to bridge-owned override handles at the next `Present`;
clear/reselect and reload/refresh apply to existing and newly created programs. The bridge keeps its
alias table and active generation across a D3D9 device Reset and starts a new device with a clean
ledger. `refresh` does not remount mount-lane resources; these two tonemap programs are not mount-lane
targets, so no remount is needed.

## Troubleshooting

- **`FILMIC_GRADE: unavailable: api.renderer is not exposed...`** — this build does not expose
  the renderer facade. Update Base to a build with `api.renderer`, or select the pack manually
  with MCP `simoder.renderer.select {packId:"filmic-grade"}`. The mod does not crash.
- **`select rejected: ...` / status shows wrong `activePack`** — check `simoder.renderer.packs` (is
  `filmic-grade` `loaded` or `rejected` with a reason?) and `simoder.renderer.errors` / `lastError`.
  Common causes: mod disabled (packs from disabled mods are never discovered), missing
  `requiredCapabilities = ["renderer.shader"]` (packs ignored with a `BRIDGE error` diagnostic), an
  extra file in the pack directory (`BRIDGE pack-rejected ... only pack.toml and shaders/** are
  allowed`), a payload digest mismatch after editing, or an unknown manifest field.
- **`select rejected: error: ...` / `unknown shader pack 'filmic-grade'`** — the pack was not discovered
  in this session, or the active pack belongs to another mod. The host reconciles pack authorization
  before the mod's `onEnable` runs, so enabling the mod in a running game normally discovers the pack on
  the same pass. If another pack is active and a concurrent watcher refresh defers discovery, the
  script's refresh-and-retry fallback recovers when no other owner holds the active selection; a
  misplaced/renamed pack directory still fails. Play the mod again or restart, or run
  `simoder.renderer.refresh` and then re-enable/select; confirm the pack in `simoder.renderer.packs`.
- **`BRIDGE target-miss pack=filmic-grade observed=ps3:... input=... stage=ps bytes=...`** — the live
  baseline program does not match the pinned target; the bridge fails closed to retail. `observed` is
  the display id (`ps3:<fnv1a64>:<bytes>`); read the matching full `sha256` from
  `simoder.renderer.programs` (or a `BRIDGE program ... sha256=...` line if the 64-line cap is not
  reached), then update the override's `target.sha256`, `target.id` and `target.bytes` in `pack.toml`
  (and `role` if appropriate), then `refresh` and `select`. Both target hashes were confirmed against
  the live 10.3.6.0 stream on 17.12.2026; if a future retail cache differs, this is the correction path.
- **`BRIDGE create-fallback program=... stage=ps origin=... hr=0x...`** — the compiled override was
  rejected by the real `CreatePixelShader`; the proxy falls back to the built-in baseline/retail, marks
  the target failed until `reload`/`refresh`, and increments `createFallbacks`. Fix or simplify the
  HLSL (or remove the override) and reload; the game stays on retail in the meantime.
- **`BRIDGE error reload-rejected: ...` / `select-rejected: ...` / `refresh-rejected: ...` /
  `BRIDGE pack-rejected ...`** — validation, digest, compile, or SM3 legality failure; the previous
  generation (or retail) stays active. Fix the reported cause (manifest field, payload hash, HLSL
  error), then `refresh` (and `select` if the pack was never loaded).
- **Override active but image looks unchanged** — check `simoder.renderer.status`: `activePack`,
  `programs.activeOverrides`, and `handleDetails` should show two `bridgeOwned` override handles after
  the swap (`BRIDGE swap action=select ... handles=2 aliases=...`). Also verify `targetMisses = 0` and
  `createFallbacks = 0`; if the shader was created before the bridge tracked it, restart or reload the
  city after selecting.
- **No effect in the DoF/TAA view** — the second target covers `hejlToneMapPS`; confirm the secondary
  override is still present in `pack.toml` and that the `ps3:be89135ce95444aa:952` override line or
  program entry appears.
- **`hejl_grade.hlsl` compiler warning X3571** — `pow` on a possibly negative value; warning only, the
  retail `hejlToneMapPS` formula has the same construct. If a future compiler policy treats warnings as
  errors, remove the secondary override or clamp the input.
- **Windows build must match the game:** an unverified executable/runtime disables the bridge
  (`BRIDGE disabled reason=unverified-build-or-runtime-disabled`) and packs are not bootstrapped.

## Unpin, disable and uninstall

- **Disable the mod** in the Mods menu: `onDisable` calls `api.renderer.select(nil)` and logs the status,
  returning to retail. If the script/Base was unavailable or a selection remains, clear it explicitly
  with `simoder.renderer.select {packId: null}` (MCP) or `api.renderer.select(nil)` from a script.
- Selection is **in-memory only** — no configuration key or persisted active-pack file exists. A game
  restart always returns to retail.
- **Remove the pack:** delete `shader-packs/filmic-grade/` from the mod directory (the pack disappears
  on the next `refresh`/restart), or remove the mod directory entirely; a standalone pack must be
  removed from `<game root>/simoder/shader-packs/` separately. There is no allowlist entry to delete.
- **Uninstall the mod:** disable it, then delete `mods/FilmicGradeShader/`. Disabling is the consent
  revocation for its `renderer.shader` packs.

## Evidence and verification status

- The three HLSL payloads originate from the renderer-bridge PoC artifacts; their shipped SHA-256 digests
  are `filmic_grade.hlsl` = `7c8ae613…`, `filmic_tint.hlsl` = `e2f261c1…`, `hejl_grade.hlsl` =
  `56b360c3…` (source comments were cleaned up without changing the HLSL). The PoC parity/compile
  evidence is intentionally not shipped in this repository or inside the pack directory.
- `pack.toml` follows the strict v1 schema (`schema = 1`, `deny_unknown_fields`, lowercase 64-hex digests,
  4-byte-aligned target byte counts, safe `shaders/*.hlsl` paths). Offline PoC validation of the same
  manifest/targets/payloads passed; `tests/test_examples.py` re-checks the pack tree, schema shapes,
  id/directory equality, target formats and payload digests in CI.
- Baseline target hashes (evidence-derived from the retail caches):
  - `filmicMapPS` (`ps_3_0`, 1480 B, `ps3:547fe6871bf61ade:1480`):
    `716b0f06a2fc6eb1b7cccfc44a2d0fd0962a7ff557ad61216bf7068dd98cabdc`
  - `hejlToneMapPS` (`ps_3_0`, 952 B, `ps3:be89135ce95444aa:952`):
    `c71fda8f366e639692a2fd0d919c8dc5afc7b4c1e4e75e290b7fffcaee345ece`
- **Live verification (recorded 17-18.12.2026):** on the retail 10.3.6.0 build (region 52 / city 96,
  preset high, Alpha 0.4 renderer-bridge lineage), the real `d3dx9_43!D3DXCompileShader` compile
  succeeded, both target hashes matched, Base `api.renderer.select` activated the pack
  (`activeOverrides=2`), clear/reselect plus reload/refresh worked, and A/B captures showed the warm
  grade; enabling/disabling while a city was loaded also showed the warm grade and returned to retail
  on clear. This repository's tests validate only authoring sources and pack integrity; they do not
  launch the game or compile HLSL. The final Alpha 0.4 release candidate has not been independently
  re-verified for this example here.
