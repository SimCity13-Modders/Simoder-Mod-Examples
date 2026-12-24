# Base API example

This legacy example targets the retired `base` global facade and the Alpha 0.4 SDK profile `api-luau-alpha-v1` (Simoder-SDK 0.4.0). Alpha 0.4 Base-hosted mods receive the host-built `api` table and no longer expose a `base` global, so an ordinary Alpha 0.4 runtime prints `BASE_API_EXAMPLE_UNAVAILABLE`; the unavailable path is preserved rather than inventing a replacement facade. See the canonical SDK `Luau/BASE_API.md` and `Luau/api.d.luau` for the current 0.4 declarations.

This read-only example subscribes after activation, verifies copied immutable
snapshots and reaches `BASE_API_EXAMPLE_COMPLETE` after deferred delivery.
It accepts an empty native descriptor catalog and requests no task or grant.
An ordinary unbound runtime prints `BASE_API_EXAMPLE_UNAVAILABLE` instead.
Denied/unavailable operations are reported without inventing permissions.
Native generation cleanup retires the subscription when the mod is stopped;
this example introduces no manual unsubscribe API.

This source is not proof that production installation/cutover is enabled.
No conformance target in the current repositories executes this script. No
compiler, SDK checkout or test harness is an end-user dependency. Legacy
examples remain unchanged. Preserve the repository's MIT notice when reusing
this authored source.
