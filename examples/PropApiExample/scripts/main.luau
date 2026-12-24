--[[ @summary Demonstrate a named owner-scoped PROP override through the Simoder-Base `api.props`
     facade, using canonical symbol dictionary names.

     `mod.toml` declares `requiredCapabilities = ["props.read", "props.write"]`. The target
     `building.sanitizer` and property `prop.upkeep_cost` resolve through the canonical dictionary
     (`simoder_formats::symbol_dictionary`), so no local `[symbols.*]` aliases or raw hex IDs are
     needed. The loader restores other owners or vanilla values when this mod is disabled. ]]
return {
    --[[ @summary Read the current upkeep cost and publish one owned override.
         @param api Frozen per-mod capability table supplied by Simoder-Base. ]]
    onEnable = function(api)
        if type(api) ~= "table" or type(api.props) ~= "table" then
            print("PROP_API: unavailable: Simoder-Base api.props facade is not exposed")
            return
        end
        local capabilities = api.props.capabilities()
        if not capabilities.read or not capabilities.write then
            print("PROP_API: unavailable: mod.toml must declare props.read and props.write")
            return
        end
        local observed, readReason = api.props.getFloat("building.sanitizer", "prop.upkeep_cost")
        if observed then
            print("PROP_API: last observed upkeep cost: " .. tostring(observed.value))
        else
            print("PROP_API: upkeep cost read unavailable: " .. tostring(readReason))
        end
        local written, writeReason = api.props.setFloat("building.sanitizer", "prop.upkeep_cost", 345)
        if written then
            print("PROP_API: queued upkeep cost override 345")
        else
            print("PROP_API: upkeep cost override rejected: " .. tostring(writeReason))
        end
    end,
    --[[ @summary Report that the loader owns cleanup of this mod's override on disable. ]]
    onDisable = function()
        print("PROP_API: stopped; loader removes this mod's owned override")
    end,
}
