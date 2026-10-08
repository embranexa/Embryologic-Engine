-- == [ SYSTEM CONFIGURATION ] ==

local ROOT = '/home/embryonia/Desktop/Embryologic_Engine/'

-- add script folder to Lua’s module search paths so require() can find files
local scriptPath = ROOT .. 'Reaper/ReaScripts/'
package.path = scriptPath .. '?.lua;' .. scriptPath .. '?/init.lua;' .. package.path

local utils = require('utils.reaper_utils')
local utils = require('utils.soundbank_utils')

-- == [ JSON ] ==

local repo = ROOT .. '/Reaper/SoundBanks/'

-- Create directory if it doesn't exist
-- reaper.RecursiveCreateDirectory(repo, 0)

local track_lookup = build_track_lookup()

local TRACKS = {'kick','snare','hh','bass_0','bass_1','rhythm_0','rhythm_1','voice','guitar','riser'}

function save_states(preset_name)
    local states = {}

    for _, track_name in ipairs(TRACKS) do
        local track = track_lookup[track_name]
        -- params[track_name] = get_fx_params(track)
        states[track_name] = get_fx_state(track)
    end

    local out_path = repo .. preset_name .. '.json'

    -- write states to out_path
    states2json(out_path,states)
end

function load_states(preset_name)

    local in_path = repo .. preset_name .. '.json'
    local states = json2states(in_path)

    for track_name, fx_state in pairs(states) do
        -- set_fx_param(track_lookup[track_name], param)
        set_fx_state(track_lookup[track_name], fx_state)
    end
end

-- save_states('mazde - help me lose my mind')

-- load_states('riddim')
load_states('mazde - help me lose my mind')