-- Track we want to monitor (0 = first track)
track_index = 14

reaper.ShowConsoleMsg('wtf\n')
local track = reaper.GetTrack(0,track_index)
if not track then
  reaper.ShowConsoleMsg("No track 1 found\n")
  return
end

-- FX index to watch (0 = first FX on track)
local fx = 0
local retval, fx_name = reaper.TrackFX_GetFXName(track, fx, "")
reaper.ShowConsoleMsg("Monitoring FX: " .. fx_name .. "\n")

-- Store last known values
local param_count = reaper.TrackFX_GetNumParams(track, fx)
local last_vals = {}
for i = 0, param_count - 1 do
  last_vals[i] = reaper.TrackFX_GetParam(track, fx, i)
end

-- This function runs repeatedly
function poll_params()
  for i = 0, param_count - 1 do
    local value = reaper.TrackFX_GetParam(track, fx, i)
    if value ~= last_vals[i] then
      local retval, param_name = reaper.TrackFX_GetParamName(track, fx, i, "")
      reaper.ShowConsoleMsg(
        string.format("Param %02d (%s) changed: %.3f -> %.3f\n",
                      i, param_name, last_vals[i], value)
      )
      last_vals[i] = value
    end
  end
  reaper.defer(poll_params) -- schedule again (non-blocking loop)
end

-- Clear console and start monitoring
reaper.ShowConsoleMsg("")
poll_params()
