# Region Engine Probe

Demonstrates the `Simoder` region-engine contract from an authoring mod: register a custom city
dimension per `environment_id`, then select it on demand.

## What it does

- **On enable** it registers one `4096 m` environment (`eco 256`, `F0 512`, `physics 512`,
  `controlRt 2048`) with `api.engine.registerRegionEnvironment(...)` and logs the engine's own
  stored copy, so the round trip is visible even when nothing is selected.
- **`Ctrl+Alt+F9`** selects the environment with `api.engine.activateRegionEnvironment(...)`.
- **`Ctrl+Alt+F10`** drops the selection with `api.engine.clearRegionEnvironment()`.
- **Every tick** it copies the selection the engine reports and logs only transitions.

Registration alone never changes the live selection, and the engine refuses a selection while a
hot-reload draft is open.

## Selection is owner-scoped

A mod may select **only** the environments it registered itself, and may clear only a selection it
owns; `Simoder-Base` may select or clear anything. The probe therefore acts on its own environment
and fails with a clear log line if something else is selected.

## Read this before pressing the keys

The engine switches native seams (`PlayArea`/`eco` grid, Bullet `physicsFace`, `StampTheMaps`
width, `BuildMapBlockingGeometry` stride, `controlExtent`, shader slot `730`, camera constraint) to
the selected profile's values. A city whose terrain resources were authored for `2048 m` will
therefore look wrong while a larger environment is selected.

**Use it only on a disposable sandbox city, and clear the selection when you are done.** Disabling
the mod clears it automatically.

## Installation

1. Copy `RegionEngineProbe/` into `<SimCity install>\mods\`.
2. Launch SimCity, enable **Region Engine Probe** in the in-game **Mods** menu.
3. Load a throwaway sandbox city and read the `REGION_PROBE:` lines in the log (`simoder/logs`).

## Where the probe output goes

A sandboxed mod's `print` is forwarded to `simoder/logs/sc13modloader.log` as an attributed
`[MOD] [<mod id>] [INFO]` line, and the scheduler only ticks while a city is loaded. The probe
therefore also queues every line from `onEnable` and raises it **once** from `onTick` as an
isolated callback failure, which the scheduler records at `WARN` as `onTick failed: ...` and then
discards without unloading the mod. Expect each transition twice — the `INFO` line from `print`
and one `onTick failed: ...` warning — and nothing at all while you are still in the main menu.

## What this proves, and what it does not

| Proves | Does not prove |
| --- | --- |
| Registration, validation, ownership and selection round-trip through the public API | That a city authored for `4096 m` renders correctly |
| The native seams take the custom branch and return to the stock path | Parcel indexing, which stays in the retail `cZoningGrid` body |
| Fail-closed behaviour when a foreign environment is selected or a reload draft is open | Anything about a `32 km` map, which needs authored region resources |

Resources for larger cities are authored outside this repository (`Simoder-OpenSCP`); this probe
only supplies the runtime contract those resources will be paired with.
