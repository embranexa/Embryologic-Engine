-- install js_ReaScriptAPI extension
-- shortcut: Ctrl + Shift + Alt + P

-- == [ SYSTEM CONFIGURATION ] ==

local ROOT = '/home/embryonia/Desktop/Embryologic_Engine/'

-- add script folder to Lua’s module search paths so require() can find files
local scriptPath = ROOT .. 'Reaper/ReaScripts/'
package.path = scriptPath .. '?.lua;' .. scriptPath .. '?/init.lua;' .. package.path

local utils = require('utils.utils')
local presets = require('utils.presets')
local gui = require('utils.gui')

-- == [ LOCAL CONFIGURATION ] ==

local app_state = {
    ctx = reaper.ImGui_CreateContext('Preset Manager'),
    REPO_PATH = ROOT .. '/Reaper/Presets/',
    selected_path = "No folder selected"
}

local patch_state = {
    track_lookup = presets.build_track_lookup(),
    TRACKS = {'kick','snare','hh','bass_0','bass_1','rhythm_0','rhythm_1','voice','guitar','riser'}   
}

local function callback_load(path)
    presets.load_states(patch_state,path)
    utils.log('loaded preset from' .. path)
end

local function callback_save(path)
    presets.save_states(patch_state,path)
    utils.log('saved preset to' .. path)
end

-- == [ MAIN ] ==

local function main()
    -- Retrieve last saved path on startup
    -- if reaper.HasExtState("MyPresetManager", "preset_path") then
    --     selected_path = reaper.GetExtState("MyPresetManager", "preset_path")
    -- end

    local LoadGUI = function() 
        gui.PresetBrowser(
            app_state,
            function(path) presets.load_states(patch_state,path) end,
            function(path) presets.save_states(patch_state,path) end
        )
    end

    gui.Loop(app_state,LoadGUI)
end

main()