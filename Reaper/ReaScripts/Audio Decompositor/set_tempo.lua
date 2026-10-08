
local ROOT = '/home/embryonia/Desktop/Embryologic_Engine/'

-- add script folder to Lua’s module search paths so require() can find files
local scriptPath = ROOT .. 'Reaper/ReaScripts/'
package.path = scriptPath .. '?.lua;' .. scriptPath .. '?/init.lua;' .. package.path

local utils = require('utils.reaper_utils')



local f = io.open(scriptPath .. 'assets/reaper_song.txt', 'r')
-- local SONG = f and f:read('*l') or ''
-- if f then f:close() end

local SONG = ''
local tempo = ''

if f then
    SONG = f:read('*l') or ''
    tempo = f:read('*l') or ''
    f:close()
end

set_tempo(tempo)
