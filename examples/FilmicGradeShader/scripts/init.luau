--[[ @summary Apply the Filmic Grade shader pack through Simoder-Base's Alpha 0.4 `api.renderer`
     facade and clear the selection again when the mod is disabled.

     The mod ships its pack at `shader-packs/filmic-grade/`; the host discovers that directory only
     while this mod is enabled and its manifest declares the `renderer.shader` capability. No D3D9
     hook, game-memory write or game-data edit is used: selection is an owner-scoped Base API call.
     If `api.renderer` is absent (a legacy host or a Base build that predates the renderer facade),
     the mod logs why and stays loaded without changing the game.

     Alpha 0.4 Base contract:
       api.renderer.status()            bridge status (activePack, generation, lastError, ...)
       api.renderer.packs()             discovered packs
       api.renderer.programs(filter)    bounded program catalogue
       api.renderer.inspect(id)         one pack/program inspection
       api.renderer.errors()            recent bridge error ring
       api.renderer.select(packId|nil)  activate this mod's pack, or clear to retail
       api.renderer.reload()            re-read and recompile the active pack
       api.renderer.refresh()           rediscover packs and recompile
     Calls use dot syntax; failures follow the Base convention `nil, reason` (or a thrown error),
     which this script catches and logs. Live hot-swap maps existing handles to the new generation at
     the Present boundary; selection and reload/refresh also apply to shaders created after the
     operation. A newly enabled mod retries once after `refresh()` if pack discovery has not reached
     the renderer yet (for example a delayed authorization refresh). ]]

--[[ @summary Pack id declared in shader-packs/filmic-grade/pack.toml; the directory name must match. ]]
local PACK_ID = "filmic-grade"
--[[ @summary Prefix of every line this mod writes to the attributed mod log. ]]
local LOG_PREFIX = "FILMIC_GRADE: "

local apiRef = nil
local selectionOwned = false

--[[ @summary Write one line through the sandboxed `print`, which the host forwards to the
     attributed mod log. Never throws into the lifecycle.
     @param message Text without the prefix. ]]
local function report(message)
    print(LOG_PREFIX .. message)
end

--[[ @summary Render a failed Base result as one line.
     @param value First return value or caught error.
     @param reason Optional denial reason returned as the second value.
     @return Human-readable text. ]]
local function failureText(value, reason)
    if reason ~= nil then
        return tostring(reason)
    end
    return tostring(value)
end

--[[ @summary Read the bridge status defensively and log its key fields. A missing status never
     fails the lifecycle; selection and cleanup stay valid even if the status shape changes.
     @param renderer `api.renderer` table.
     @return The status table when one was returned, otherwise nil. ]]
local function reportStatus(renderer)
    if type(renderer.status) ~= "function" then
        report("status unavailable: api.renderer.status is not exposed")
        return nil
    end
    local ok, status, reason = pcall(renderer.status)
    if not ok then
        report("status failed: " .. tostring(status))
        return nil
    end
    if type(status) ~= "table" then
        report("status unavailable: " .. failureText(status, reason))
        return nil
    end
    report(string.format(
        "status bootstrapped=%s activePack=%s generation=%s overridesCompiled=%s lastError=%s",
        tostring(status.bootstrapped),
        tostring(status.activePack),
        tostring(status.generation),
        tostring(status.overridesCompiled),
        tostring(status.lastError)
    ))
    return status
end

--[[ @summary Call `api.renderer.select(packId)` and classify the Base result.
     @param renderer `api.renderer` table.
     @param packId Pack id to activate, or nil to clear to retail.
     @return true on success, or false plus a reason on a caught error or explicit denial. ]]
local function selectPack(renderer, packId)
    local ok, result, reason = pcall(renderer.select, packId)
    if not ok then
        return false, "error: " .. tostring(result)
    end
    if result == false or (result == nil and reason ~= nil) then
        return false, failureText(result, reason)
    end
    return true, nil
end

return {
    --[[ @summary Validate the renderer facade, select this mod's pack and log the bridge
         status. A missing facade or rejected selection is reported, never raised.
         @param api Frozen per-mod capability table supplied by Simoder-Base. ]]
    onEnable = function(api)
        if type(api) ~= "table" then
            report("unavailable: onEnable received no api table (Simoder-Base host required)")
            return
        end
        apiRef = api
        local renderer = api.renderer
        if type(renderer) ~= "table" or type(renderer.select) ~= "function" then
            report("unavailable: api.renderer is not exposed by this Base build; pack not selected")
            return
        end
        report("selecting pack '" .. PACK_ID .. "'")
        local ok, reason = selectPack(renderer, PACK_ID)
        if not ok and type(renderer.refresh) == "function" then
            report("select failed: " .. tostring(reason) .. "; refreshing packs and retrying")
            local refreshed, refreshReason = pcall(renderer.refresh)
            if refreshed then
                ok, reason = selectPack(renderer, PACK_ID)
            else
                report("refresh failed: " .. tostring(refreshReason))
            end
        end
        if not ok then
            report("select rejected: " .. tostring(reason))
            reportStatus(renderer)
            return
        end
        selectionOwned = true
        local status = reportStatus(renderer)
        if status ~= nil and status.activePack ~= PACK_ID then
            report("warning: select returned success but status reports activePack="
                .. tostring(status.activePack) .. " (check simoder.renderer logs/errors)")
        end
    end,

    --[[ @summary Clear the selection this mod made so disabling the mod returns the renderer to
         retail (or the previously active pack). Logs the result; never raises. ]]
    onDisable = function()
        if not selectionOwned then
            return
        end
        selectionOwned = false
        local api = apiRef
        local renderer = nil
        if type(api) == "table" then
            renderer = api.renderer
        end
        if type(renderer) ~= "table" or type(renderer.select) ~= "function" then
            report("disable: api.renderer unavailable; selection not cleared")
            return
        end
        report("clearing selection")
        local ok, reason = selectPack(renderer, nil)
        if not ok then
            report("clear rejected: " .. tostring(reason))
            reportStatus(renderer)
            return
        end
        local status = reportStatus(renderer)
        if status ~= nil and status.activePack ~= nil then
            report("warning: status still reports activePack=" .. tostring(status.activePack))
        end
    end,
}
