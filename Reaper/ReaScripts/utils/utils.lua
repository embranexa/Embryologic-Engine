local utils = {}

function utils.log(s)
    reaper.ShowConsoleMsg(s)
end

function utils.file_exists(path)
  local f = io.open(path, "r")
  if f then
    f:close()
    return true
  end
  return false
end

function utils.insert_media_safe(path)

    -- reset cursor position
    reaper.SetEditCurPos(0, false, false)

    if file_exists(path) then
        -- reaper.InsertMedia(path, 1)
        reaper.InsertMedia(path, 0)
    else
        reaper.ShowConsoleMsg("Missing file: " .. path .. "\n")
    end
end


function utils.delete_all_tracks()
    local trackCount = reaper.CountTracks(0)

    for i = trackCount - 1, 0, -1 do
    local track = reaper.GetTrack(0, i)
    reaper.DeleteTrack(track)
    end
end

function utils.get_track(index)
    return reaper.GetTrack(0, index)
end

function utils.rename_track(index,name)
    track = get_track(index)
    reaper.GetSetMediaTrackInfo_String(track, "P_NAME", name, true)
end

function utils.make_track(name, index)

    local trackCount = reaper.CountTracks(0)

    index = index or trackCount

    reaper.InsertTrackAtIndex(index, true)
    local track get_track(index)

    if name then
        rename_track(index,name)
    end

    return track
end


function utils.set_folder_depth(index,depth)
    reaper.SetMediaTrackInfo_Value(get_track(index), "I_FOLDERDEPTH", depth)
end

function utils.log_folder_depths()
    local trackCount = reaper.CountTracks(0)

    for i = 0, trackCount - 1 do
    local track = reaper.GetTrack(0, i)
    local depth = reaper.GetMediaTrackInfo_Value(track, "I_FOLDERDEPTH")

    reaper.ShowConsoleMsg("Track " .. i .. " depth: " .. depth .. "\n")
    end
end



function utils.apply_FX(index,fx_name)
    track = get_track(index)
    reaper.TrackFX_AddByName(track, fx_name, false, -1)
end

function utils.modulate_param(track_index, fx_index, param_index, value)
    reaper.TrackFX_SetParam(get_track(track_index), fx_index, param_index, value)
end

function utils.log_FX_params(track_index,fx_index)
    local fx_index = fx_index or 0

    -- local track = reaper.GetTrack(0,track_index)
    local track = get_track(track_index)

    local paramCount = reaper.TrackFX_GetNumParams(track, fx_index)

    for i = 0, paramCount - 1 do
    local _, name = reaper.TrackFX_GetParamName(track, fx_index, i, "")
    reaper.ShowConsoleMsg(i .. ": " .. name .. "\n")
    end
end


function utils.action_by_id(cmd_id)
    reaper.Main_OnCommand(cmd_id, 0)
end

function utils.set_tempo(bpm)

    local timepos = 0.0      -- Position in seconds
    -- local bpm = 140.0        -- New tempo (BPM)
    local timesig_num = 4    -- Time signature numerator
    local timesig_denom = 4  -- Time signature denominator
    local lineartempo = false-- Abrupt tempo change

    -- 0 represents the current active project
    reaper.AddTempoTimeSigMarker(0, timepos, bpm, timesig_num, timesig_denom, lineartempo)

    -- Update the arrange view so the changes are visible immediately
    reaper.UpdateTimeline()

end

return utils