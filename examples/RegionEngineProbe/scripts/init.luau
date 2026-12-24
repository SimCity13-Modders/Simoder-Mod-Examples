--[[ @summary Exercise the region engine contract: register one 4 km environment and toggle the
     selection with explicit keys, so the custom native code path can be observed on a disposable
     sandbox city. Registration is passive; only the key handlers change engine state. ]]

--[[ @summary Stable environment id owned by this mod; the engine scopes selection to its owner. ]]
local ENVIRONMENT_ID = 7104

--[[ @summary Square, power-of-two profile that satisfies the engine's divisibility contract. ]]
local PROFILE = {
    sideMeters = 4096,
    ecoSide = 256,
    f0Side = 512,
    physicsFace = 512,
    controlRtSide = 2048,
}

local apiRef = nil
local registered = false
local activated = false
local observedSide = nil

--[[ @summary Lines waiting to be surfaced through the log channel. Mods cannot write
     `simoder/logs` directly: `print` reaches the Developer Console only, while an isolated
     callback failure is recorded. The probe therefore raises each report once from `onTick`,
     where the scheduler isolates the failure and keeps the mod loaded. ]]
local pendingReports = {}

--[[ @summary Queue one probe line for the console and for `simoder/logs`.
     @param message Text without the probe prefix. ]]
local function report(message)
    print("REGION_PROBE: " .. message)
    table.insert(pendingReports, "REGION_PROBE: " .. message)
end

--[[ @summary Register the probe environment once and report the engine's own stored copy.
     Registration never changes the live selection, so it is safe on an ordinary city. ]]
local function ensureRegistered()
    if registered or apiRef == nil then
        return
    end
    local ok, result = pcall(function()
        return apiRef.engine.registerRegionEnvironment(
            ENVIRONMENT_ID,
            PROFILE.sideMeters,
            PROFILE.ecoSide,
            PROFILE.f0Side,
            PROFILE.physicsFace,
            PROFILE.controlRtSide
        )
    end)
    if not ok then
        report("register failed: " .. tostring(result))
        return
    end
    registered = true
    local stored = apiRef.engine.getRegionEnvironment(ENVIRONMENT_ID)
    if stored == nil then
        report(string.format("registered id=%d but unreadable", ENVIRONMENT_ID))
        return
    end
    report(string.format(
        "registered id=%d side=%d eco=%d f0=%d physics=%d controlRt=%d",
        ENVIRONMENT_ID,
        stored.sideMeters,
        stored.ecoSide,
        stored.f0Side,
        stored.physicsFace,
        stored.controlRtSide
    ))
end

--[[ @summary Select this mod's environment, which switches native seams to the custom values.
     Only the owning mod or Simoder-Base may select it, and never during a reload draft. ]]
local function activate()
    if not registered then
        report("activate skipped: not registered")
        return
    end
    local ok, result = pcall(function()
        return apiRef.engine.activateRegionEnvironment(ENVIRONMENT_ID)
    end)
    if not ok then
        report("activate failed: " .. tostring(result))
        return
    end
    activated = true
    report(string.format("activated id=%d side=%d", ENVIRONMENT_ID, result.sideMeters))
end

--[[ @summary Drop the selection and restore the stock 2048 m fast path. ]]
local function deactivate()
    local ok, result = pcall(function()
        return apiRef.engine.clearRegionEnvironment()
    end)
    if not ok then
        report("clear failed: " .. tostring(result))
        return
    end
    activated = false
    report("cleared selection")
end

--[[ @summary Copy the engine's reported selection and report every transition, so the probe
     output shows what the native fast path will read rather than what this script believes. ]]
local function observe()
    if apiRef == nil then
        return
    end
    local ok, active = pcall(function()
        return apiRef.engine.getRegionEnvironment()
    end)
    if not ok then
        return
    end
    local side = nil
    if active ~= nil then
        side = active.sideMeters
    end
    if side ~= observedSide then
        observedSide = side
        report("engine selection side=" .. tostring(side))
    end
end

return {
    --[[ @summary Register the environment and bind the toggle keys after admission.
         @param api Frozen mod capability table supplied by Simoder-Base. ]]
    onEnable = function(api)
        apiRef = api
        ensureRegistered()
        api.keybinds.register({
            id = "region-probe-activate",
            title = "Region Probe: activate 4 km",
            description = "Selects the probe environment; only use it on a throwaway sandbox city",
            context = "global",
            defaultKey = "F9",
        }, activate)
        api.keybinds.register({
            id = "region-probe-activate-alt",
            title = "Region Probe: activate 4 km (alternative chord)",
            description = "Same as the F9 binding, for hosts where modifier chords are intercepted",
            context = "global",
            defaultKey = "Ctrl+Alt+F9",
        }, activate)
        api.keybinds.register({
            id = "region-probe-clear",
            title = "Region Probe: clear selection",
            description = "Restores the stock 2048 m environment",
            context = "global",
            defaultKey = "F10",
        }, deactivate)
        api.keybinds.register({
            id = "region-probe-clear-alt",
            title = "Region Probe: clear selection (alternative chord)",
            description = "Same as the F10 binding",
            context = "global",
            defaultKey = "Ctrl+Alt+F10",
        }, deactivate)
        report("ready")
    end,

    --[[ @summary Surface one queued report through the captured log channel, then observe the
         engine selection without touching it.
         @param deltaSeconds Scheduler tick interval, unused. ]]
    onTick = function(_deltaSeconds)
        observe()
        local message = table.remove(pendingReports, 1)
        if message ~= nil then
            error(message)
        end
    end,

    --[[ @summary Never leave the engine on a custom environment after the mod is disabled. ]]
    onDisable = function()
        if activated then
            deactivate()
        end
    end,
}
