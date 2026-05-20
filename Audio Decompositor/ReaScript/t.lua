local ROOT = '/home/embryonia/Desktop/Embryologic Engine/Audio Decompositor/'

-- add script folder to Lua’s module search paths so require() can find files
local scriptPath = ROOT .. 'ReaScript/'
package.path = scriptPath .. '?.lua;' .. scriptPath .. '?/init.lua;' .. package.path

-- import modules
local utils = require('utils.reaper_utils')

log_folder_depths()


-- set_folder_depth(7,-2)