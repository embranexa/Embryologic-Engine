-- ReaImGui File Browser
-- Starts in the preset repository.

local ctx = reaper.ImGui_CreateContext('Preset Browser')

local ROOT = '/home/embryonia/Desktop/Embryologic_Engine/'

local PRESET_PATH = ROOT .. '/Reaper/SoundBanks'

local current_path = PRESET_PATH

local function basename(path)
    return path:match('([^/\\]+)[/\\]*$') or path
end

local function join_path(a, b)
    return a:gsub('[/\\]+$', '') .. '/' .. b
end

local function list_json_files(path)
    local entries = {}

    local i = 0
    while true do
        local name = reaper.EnumerateFiles(path, i)
        if not name then break end

        if name:lower():match('%.json$') then
            entries[#entries + 1] = name
        end

        i = i + 1
    end

    table.sort(entries, function(a, b)
        return a:lower() < b:lower()
    end)

    return entries
end


local function loop()
    local visible, open = reaper.ImGui_Begin(
        ctx,
        'Preset Browser',
        true
    )

    if visible then
        -- Current directory
        reaper.ImGui_Text(ctx, current_path)

        reaper.ImGui_Separator(ctx)

        -- Up one directory
        if current_path ~= PRESET_PATH then
            if reaper.ImGui_Button(ctx, '..') then
                local parent = current_path:match('^(.*)[/\\][^/\\]+$')

                if parent and parent ~= '' then
                    current_path = parent
                end
            end

            reaper.ImGui_Separator(ctx)
        end

        -- Directory contents
        for _, name in ipairs(list_json_files(PRESET_PATH)) do
            if reaper.ImGui_Selectable(ctx, name) then
                local filepath = PRESET_PATH .. '/' .. name

                reaper.ShowConsoleMsg(
                    'Selected: ' .. filepath .. '\n'
                )
            end
        end

        reaper.ImGui_End(ctx)
    end

    if open then
        reaper.defer(loop)
    end
end

reaper.defer(loop)
