local presets = {}

function presets.build_track_lookup()

    local track_lookup = {}

    for i = 0, reaper.CountTracks(0) - 1 do
        local track = reaper.GetTrack(0, i)
        local _, name = reaper.GetTrackName(track)

        track_lookup[name] = track
    end

    return track_lookup
end

local function get_fx_params(track, fx_index)
    fx_index = fx_index or 0

    local params = {}
    local param_count = reaper.TrackFX_GetNumParams(track, fx_index)

    for i = 0, param_count - 1 do
        local _, name = reaper.TrackFX_GetParamName(track, fx_index, i, '')
        local value = reaper.TrackFX_GetParam(track, fx_index, i)

        params[i] = {
            name = name,
            value = value
        }
    end

    return params
end

local function set_fx_params(track, params, fx_index)
    fx_index = fx_index or 0

    for index, param in pairs(params) do
        reaper.TrackFX_SetParam(
            track,
            fx_index,
            index,
            param.value
        )
    end
end

local function json_encode(value)
    local value_type = type(value)

    if value_type == "string" then
        return '"' .. value:gsub('\\', '\\\\')
            :gsub('"', '\\"')
            :gsub('\n', '\\n')
            :gsub('\r', '\\r')
            :gsub('\t', '\\t') .. '"'

    elseif value_type == "number" then
        return tostring(value)

    elseif value_type == "boolean" then
        return tostring(value)

    elseif value_type == "nil" then
        return "null"

    elseif value_type == "table" then
        local parts = {}
        local is_array = true
        local count = 0

        for k, _ in pairs(value) do
            count = count + 1
            if type(k) ~= "number" then
                is_array = false
                break
            end
        end

        if is_array then
            for i = 1, count do
                parts[#parts + 1] = json_encode(value[i])
            end
            return "[" .. table.concat(parts, ",") .. "]"
        else
            for k, v in pairs(value) do
                parts[#parts + 1] =
                    json_encode(tostring(k)) .. ":" .. json_encode(v)
            end
            return "{" .. table.concat(parts, ",") .. "}"
        end
    end

    error("Cannot encode type: " .. value_type)
end

local function states2json(out_path,states)
    local json_file = io.open(out_path, 'w')

    if not json_file then
        reaper.ShowMessageBox(
            'Could not create:\n' .. out_path,
            'Error',
            0
        )
        return
    end

    -- local json = [[
    -- {
    -- 'tracks': {}
    -- }
    -- ]]

    json_file:write(json_encode(states))
    json_file:close()

    reaper.ShowMessageBox(
        'Created:\n' .. out_path,
        'Sound Bank',
        0
    )
end

local function json_decode(str)
    local pos = 1

    local function skip_whitespace()
        while str:sub(pos, pos):match("%s") do
            pos = pos + 1
        end
    end

    local function parse_string()
        pos = pos + 1 -- opening quote
        local result = {}

        while pos <= #str do
            local c = str:sub(pos, pos)

            if c == '"' then
                pos = pos + 1
                return table.concat(result)
            elseif c == "\\" then
                pos = pos + 1
                local escaped = str:sub(pos, pos)

                local escapes = {
                    ['"'] = '"',
                    ['\\'] = '\\',
                    ['/'] = '/',
                    ['n'] = '\n',
                    ['r'] = '\r',
                    ['t'] = '\t'
                }

                result[#result + 1] = escapes[escaped] or escaped
            else
                result[#result + 1] = c
            end

            pos = pos + 1
        end

        error("Unterminated string")
    end

    local function parse_number()
        local start = pos

        while str:sub(pos, pos):match("[%d%+%-%e%E%.]") do
            pos = pos + 1
        end

        return tonumber(str:sub(start, pos - 1))
    end

    local parse_value

    local function parse_array()
        pos = pos + 1 -- [

        local result = {}

        skip_whitespace()

        if str:sub(pos, pos) == "]" then
            pos = pos + 1
            return result
        end

        while true do
            result[#result + 1] = parse_value()

            skip_whitespace()

            local c = str:sub(pos, pos)

            if c == "]" then
                pos = pos + 1
                return result
            elseif c ~= "," then
                error("Expected ',' or ']'")
            end

            pos = pos + 1
            skip_whitespace()
        end
    end

    local function parse_object()
        pos = pos + 1 -- {

        local result = {}

        skip_whitespace()

        if str:sub(pos, pos) == "}" then
            pos = pos + 1
            return result
        end

        while true do
            skip_whitespace()

            local key = parse_string()

            skip_whitespace()

            if str:sub(pos, pos) ~= ":" then
                error("Expected ':'")
            end

            pos = pos + 1
            skip_whitespace()

            result[key] = parse_value()

            skip_whitespace()

            local c = str:sub(pos, pos)

            if c == "}" then
                pos = pos + 1
                return result
            elseif c ~= "," then
                error("Expected ',' or '}'")
            end

            pos = pos + 1
        end
    end

    function parse_value()
        skip_whitespace()

        local c = str:sub(pos, pos)

        if c == '"' then
            return parse_string()
        elseif c == "{" then
            return parse_object()
        elseif c == "[" then
            return parse_array()
        elseif str:sub(pos, pos + 3) == "true" then
            pos = pos + 4
            return true
        elseif str:sub(pos, pos + 4) == "false" then
            pos = pos + 5
            return false
        elseif str:sub(pos, pos + 3) == "null" then
            pos = pos + 4
            return nil
        else
            return parse_number()
        end
    end

    local result = parse_value()

    skip_whitespace()

    return result
end

local function json2states(in_path)

    local file = io.open(in_path, "r")
    if not file then
        return nil
    end

    local content = file:read("*a")
    file:close()

    return json_decode(content)
end

local fx_tags = {
    "VST",
    "VST3",
    "CLAP",
    "AU",
    "JS",
    "DX",
    "DXI",
    "LV2",
}

local function is_fx_start(line)
    for _, tag in ipairs(fx_tags) do
        if line:match("^<" .. tag .. "[%s>]") then
            return true
        end
    end

    return false
end

local function get_fx_state(track, fx_index)
    fx_index = fx_index or 0

    local ok, chunk = reaper.GetTrackStateChunk(track, "", false)
    if not ok then
        return nil
    end

    local in_fxchain = false
    local current_fx = -1
    local state = {}

    for line in chunk:gmatch("[^\r\n]*\r?\n?") do
        if line:match("^<FXCHAIN") then
            in_fxchain = true

        elseif in_fxchain and is_fx_start(line) then
            current_fx = current_fx + 1
        end

        if in_fxchain and current_fx == fx_index then
            state[#state + 1] = line
        elseif in_fxchain and current_fx > fx_index then
            break
        end

        if in_fxchain and line:match("^>") then
            in_fxchain = false
        end
    end

    if #state == 0 then
        return nil
    end

    return table.concat(state)
end

local function set_fx_state(track, state, fx_index)
    fx_index = fx_index or 0

    local ok, chunk = reaper.GetTrackStateChunk(track, "", false)
    if not ok then
        return false
    end

    local lines = {}
    for line in chunk:gmatch("[^\r\n]*\r?\n?") do
        lines[#lines + 1] = line
    end

    local in_fxchain = false
    local current_fx = -1
    local start_line = nil
    local end_line = nil

    for i, line in ipairs(lines) do
        if line:match("^<FXCHAIN") then
            in_fxchain = true

        elseif in_fxchain and is_fx_start(line) then
            current_fx = current_fx + 1

            if current_fx == fx_index then
                start_line = i
            end

        elseif in_fxchain and current_fx == fx_index + 1 then
            end_line = i - 1
            break
        end

        if in_fxchain and line:match("^>") then
            if current_fx == fx_index then
                end_line = i
            end
            in_fxchain = false
        end
    end

    if not start_line then
        return false
    end

    end_line = end_line or #lines

    local new_lines = {}

    for i = 1, start_line - 1 do
        new_lines[#new_lines + 1] = lines[i]
    end

    new_lines[#new_lines + 1] = state

    for i = end_line + 1, #lines do
        new_lines[#new_lines + 1] = lines[i]
    end

    local new_chunk = table.concat(new_lines)

    return reaper.SetTrackStateChunk(track, new_chunk, false)
end

function presets.save_states(state,out_path)
    local states = {}

    for _, track_name in ipairs(state.TRACKS) do
        local track = state.track_lookup[track_name]
        -- params[track_name] = get_fx_params(track)
        states[track_name] = get_fx_state(track)
    end

    -- write states to out_path
    states2json(out_path,states)
end

function presets.load_states(state,in_path)

    local states = json2states(in_path)

    for track_name, fx_state in pairs(states) do
        -- set_fx_param(track_lookup[track_name], param)
        set_fx_state(state.track_lookup[track_name], fx_state)
    end
end

return presets