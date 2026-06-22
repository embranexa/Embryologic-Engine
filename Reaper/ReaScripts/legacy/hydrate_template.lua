-- == [ SESSION CONFIGURATION ] ==

-- local SONG = 'Scroll Me Away (Hypnotic Version)'
local f = io.open('/tmp/reaper_song.txt', 'r')
local SONG = f and f:read('*l') or ''
if f then f:close() end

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

local MEDIA_REPO = ROOT .. '/assets_cache/'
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
  -- reaper.InsertMedia(path, 0) -- 0 = obey prefs
  insert_media_safe(path)

  reaper.UpdateArrange()
end

insert_media(1,'stems/drums')
insert_media(2,'stems/no_drums')
insert_media(4,'leaves/bombo')
insert_media(5,'leaves/platillos')
insert_media(6,'leaves/redoblante')
insert_media(7,'leaves/toms')
insert_media(9,'leaves/bombo')
insert_media(10,'leaves/redoblante')

-- -- Item: Unselect all items
-- local CMD_UNSELECT_ALL_ITEMS = 40289
-- action_by_id(CMD_UNSELECT_ALL_ITEMS)

-- for i = 9, 10 do
--     local track = reaper.GetTrack(0, i)
--     local item = reaper.GetTrackMediaItem(track, 0)
--     reaper.SetMediaItemSelected(item, true)
-- end

-- local CMD_APPLY_FX_TAKE_MIDI_OUTPUT = 40436
-- -- Item: Apply track/take FX to items (MIDI output)
-- action_by_id(CMD_APPLY_FX_TAKE_MIDI_OUTPUT)

-- reset cursor position
reaper.SetEditCurPos(0, false, false)