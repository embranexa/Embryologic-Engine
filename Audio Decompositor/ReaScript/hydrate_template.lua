-- == [ SESSION CONFIGURATION ] ==

local SONG = 'The Godfather'
-- local SONG = '2Pac - Hail Mary'
-- SONG = 'Arkana - Ein Sof'
-- SONG = 'unshade & keedya - Oracle'
-- SONG = 'Liquid Stranger & Space Jesus - Dragonhawks'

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

function insert_media(track_index, s)
  local track = reaper.GetTrack(0, track_index)

  -- 1. delete all items on track
  local itemCount = reaper.CountTrackMediaItems(track)
  for i = itemCount - 1, 0, -1 do
      local item = reaper.GetTrackMediaItem(track, i)
      reaper.DeleteTrackMediaItem(track, item)
  end

  -- 2. select track (required for insert)
  reaper.SetOnlyTrackSelected(track)

  -- reset cursor position
  reaper.SetEditCurPos(0, false, false)

  -- 3. insert media onto that track
  path = get_media_path(s)
  reaper.InsertMedia(path, 0) -- 0 = obey prefs

  reaper.UpdateArrange()
end

insert_media(1,'drums')
insert_media(2,'no_drums')
insert_media(4,'bombo')
insert_media(5,'platillos')
insert_media(6,'redoblante')
insert_media(7,'toms')
insert_media(9,'bombo')
insert_media(10,'redoblante')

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