# Region Environment Probe

A development example that proves the **automatic environment adoption** path: it registers a
dimension profile for the environment of a specific retail city, and reports which profile the
engine actually selected.

Nothing in this example activates the profile itself. Simoder reads the environment from the saved
state of the city the player enters and activates whatever profile a mod registered for it, so the
selected dimensions appear without a hotkey, an INI file or a manual call.

## What it registers

| Field | Value |
| --- | --- |
| environment | `2163055447` (`0x80ED9B57`) |
| side | `4096` m |
| eco side | `256` |
| f0 side | `512` |
| physics face | `512` |
| control render target | `2048` |

`0x80ED9B57` is the environment of the `Clearwater` city (region id `8`, city slot `1027`) on the
retail `10.3.6.0` installation used for development. A different installation or a different city
has a different environment, so replace the id with the one observed in your own save. The profile
must satisfy the engine's divisibility contract (`CityDimensionProfile::new` rejects side lengths
outside `2048..=32768` and non-power-of-two companions).

## What to look for

After installing the mod and entering the matching city, `simoder/logs/sc13modloader.log` shows:

```
[MOD] [simoder.region-env-probe] [INFO] REGION_PROBE: registered id=2163055447 side=4096 ...
[MOD] [simoder.region-env-probe] [INFO] REGION_PROBE: ready
[LOADER] [simoder.region] [INFO] Adopted environment 0x80ED9B57 from the saved city state of
         city 1027 of region 8: activated its registered 4096-m profile
[MOD] [simoder.region-env-probe] [INFO] REGION_PROBE: engine selection side=4096
```

The last line is the engine reporting the active selection through
`engine.getRegionEnvironment()`, so it shows what the native code path will read rather than what
this script believes it registered.

If no mod registers that environment, the same line reads
`...: no mod registered that environment, so vanilla dimensions apply` — the fail-closed path.

## Finding the environment for your own city

The environment is a big-endian `u32` in the decompressed city save
`<Documents>\SimCity\Games\<accountHash>\<regionId>\<cityUid>\state_file_<ticks>_<epochMs>.egb`,
at offset `16 + 8 * addonCount`. Simoder's own reader is
`simoder_formats::region_city_state::environment_from_city_state`.

## Notes

- Reports are also raised from `onTick`: `print` already lands in the loader log with the mod's own
  source, and the raised error adds one `onTick failed: ...` warning from that same source.
- This is a development probe. It belongs to the examples repository, not to the shipped runtime
  distribution, and it deliberately registers a 4 km profile that a real city has never been built
  for — use a throwaway sandbox city.
