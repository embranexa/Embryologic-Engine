-- == [ SESSION CONFIGURATION ] ==

local SONG = 'The Godfather'

local stems = {'drums','no_drums'}
local leaves = {'bombo','platillos','redoblante','toms'}
local leaves_to_transcribe = {'redoblante','toms'}

-- == [ SYSTEM CONFIGURATION ] ==

local ROOT = '/home/embryonia/Desktop/Embryologic_Engine/Audio Decompositor/'

-- add script folder to Lua’s module search paths so require() can find files
local scriptPath = ROOT .. 'ReaScript/'
package.path = scriptPath .. '?.lua;' .. scriptPath .. '?/init.lua;' .. package.path

-- import modules
local utils = require('utils.reaper_utils')

local MEDIA_REPO = ROOT .. '/assets/4_stems/'
local SONG_REPO = MEDIA_REPO .. SONG .. '/'

-- == [ UTILITIES ] ==

function get_media_path(s)
    return SONG_REPO .. s .. '.wav'
end

function import_media(s)
    insert_media_safe(get_media_path(s))
end

-- == [ EXECUTION ] ==

delete_all_tracks()

for _, stem in ipairs(stems) do
  import_media(stem)
end

for _, leaf in ipairs(leaves) do
  import_media(leaf)
end

for _, leaf in ipairs(leaves_to_transcribe) do
  import_media(leaf)
end

make_track('audio',0)
make_track('leaves',3)
make_track('midi',8)

set_folder_depth(0,1)
set_folder_depth(3,1)
set_folder_depth(7,-2)
set_folder_depth(8,1)

rename_track(9,'redoblante midi')
rename_track(10,'toms midi')

-- log_folder_depths()
function configure_drum_trigger(track_index)
    FX_NAME = 'JS: Audio To MIDI Drum Trigger'

    track = get_track(track_index)

    reaper.TrackFX_AddByName(track, FX_NAME, false, -1)

    -- retrigger threshold
    reaper.TrackFX_SetParam(track, 0, 2, 100)
end

configure_drum_trigger(9)
configure_drum_trigger(10)

-- MIDI note
reaper.TrackFX_SetParam(get_track(10), 0, 5, 70)

-- Item: Unselect all items
local CMD_UNSELECT_ALL_ITEMS = 40289
action_by_id(CMD_UNSELECT_ALL_ITEMS)

for i = 9, 10 do
    local track = reaper.GetTrack(0, i)
    local item = reaper.GetTrackMediaItem(track, 0)
    reaper.SetMediaItemSelected(item, true)
end

local CMD_APPLY_FX_TAKE_MIDI_OUTPUT = 40436
-- Item: Apply track/take FX to items (MIDI output)
action_by_id(CMD_APPLY_FX_TAKE_MIDI_OUTPUT)

-- mute track
reaper.SetMediaTrackInfo_Value(get_track(1), "B_MUTE", 1)

-- midi output
reaper.SetMediaTrackInfo_Value(get_track(8), "I_MIDIHWOUT", 1)



apply_FX(0,'VST: ReaDelay (Cockos)')

modulate_param(0,0,0,1) -- wet
modulate_param(0,0,1,0) -- dry
modulate_param(0,0,3,.2) -- length (time)
modulate_param(0,0,4,0) -- length (musical)

-- collapse folder
reaper.SetMediaTrackInfo_Value(get_track(0), "I_FOLDERCOMPACT", 1)