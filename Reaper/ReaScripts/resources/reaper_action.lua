-- USER CONFIGURATION

SONG = 'name'

ASSETS_REPO = 'C:\\Users\\redford.hudson\\Desktop\\Projects\\0. Embryologic Engine gen2\\Audio Decompositor\\assets\\4_stems\\'

-- Folder structure: {folder_name = {type=..., children={...}}}
TRACK_HIERARCHY_GENETICS = {
  audio = {
    type = 'container',
    children = {
      no_drums = {type = 'audio'},
      drums = {type = 'audio'},
      drum_leaves = {
        type = 'container',
        children = {
          kick = {type = 'audio'},
          snare = {type = 'audio'},
          other_drums = {type = 'audio'},
        }
      }
    }
  },
  MIDI = {
    type = 'container',
    children = {
      kick = {type = 'midi'},
      snare = {type = 'midi'},
    }
  }
}

-- SCRIPT START

num_tracks = 0
track_indices = {}

function insert_track(name, is_folder, parent_folder_depth)

    -- create track
    reaper.InsertTrackAtIndex(num_tracks, true)
    local track = reaper.GetTrack(0, num_tracks)

    -- ?
    reaper.GetSetMediaTrackInfo_String(track, 'P_NAME', name, true)
    if is_folder then
        reaper.SetMediaTrackInfo_Value(track, 'I_FOLDERDEPTH', 1)
    elseif parent_folder_depth then
        reaper.SetMediaTrackInfo_Value(track, 'I_FOLDERDEPTH', 0)
    end

    -- set track name
    track_indices[name] = num_tracks

    -- increment track index
    num_tracks = num_tracks + 1
    return track
end

function import_media_to_track(track, path)

    -- Select only this track
    reaper.SetOnlyTrackSelected(track)

    -- Move edit cursor to start
    reaper.SetEditCurPos(0, false, false)

    -- Remove all items from track
    reaper.Main_OnCommand(40058, 0)

    -- Insert media at cursor
    reaper.InsertMedia(path, 0)
end

function decode_track_hierarchy(tbl, parent_folder_depth)
    local keys = {}
    for k in pairs(tbl) do table.insert(keys, k) end
    table.sort(keys) -- optional, for consistent order
  
    for i, track_name in ipairs(keys) do
        local contents = tbl[track_name]
        local is_folder = contents.type == 'container'
        local is_last = (i == #keys)
        reaper.InsertTrackAtIndex(num_tracks, true)
        local track = reaper.GetTrack(0, num_tracks)
        reaper.GetSetMediaTrackInfo_String(track, 'P_NAME', track_name, true)
        if is_folder then
            reaper.SetMediaTrackInfo_Value(track, 'I_FOLDERDEPTH', 1)
            num_tracks = num_tracks + 1
            decode_track_hierarchy(contents.children, true)
            if is_last then
            -- Last child of parent folder, close parent
            reaper.SetMediaTrackInfo_Value(track, 'I_FOLDERDEPTH', -1)
            end
        else
            if is_last then
            reaper.SetMediaTrackInfo_Value(track, 'I_FOLDERDEPTH', -1)
            else
            reaper.SetMediaTrackInfo_Value(track, 'I_FOLDERDEPTH', 0)
            end
            num_tracks = num_tracks + 1
            -- Insert media here if needed
        end
    end
end

function add_delay_to_audio_track()

    -- Find 'audio' track
    local idx = track_indices['audio']

    if idx then

        local track = reaper.GetTrack(0, idx)
        -- Add delay FX (use built-in ReaDelay)
        local fx_index = reaper.TrackFX_AddByName(track, 'ReaDelay (Cockos)', false, 1)
        -- Set delay time (first parameter, in ms)
        reaper.TrackFX_SetParam(track, fx_index, 0, 2.0) -- 2 seconds = 2000 ms (ReaDelay default is seconds)
    end
end

function main()
    -- 1. ?
    reaper.Undo_BeginBlock()

    -- 2. generate track layout
    decode_track_hierarchy(TRACK_HIERARCHY_GENETICS, false)

    -- 3. add delay
    add_delay_to_audio_track()

    -- 4. ?
    reaper.Undo_EndBlock('Import and organize media with delay', -1)
end

main()