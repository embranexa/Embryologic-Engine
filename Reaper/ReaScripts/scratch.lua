-- Sound Bank
-- ReaImGui boilerplate

local ctx = reaper.ImGui_CreateContext("Sound Bank")

-- Optional: load a nicer font
local font = reaper.ImGui_CreateFont("sans-serif", 16)
reaper.ImGui_Attach(ctx, font)

local function loop()
    reaper.ImGui_SetNextWindowSize(ctx, 800, 500, reaper.ImGui_Cond_FirstUseEver())

    local visible, open = reaper.ImGui_Begin(
        ctx,
        "Sound Bank",
        true
    )

    if visible then

        --------------------------------------------------
        -- LEFT PANEL
        --------------------------------------------------

        reaper.ImGui_BeginChild(
            ctx,
            "tracks",
            200,
            0,
            reaper.ImGui_ChildFlags_Border()
        )

        reaper.ImGui_Text(ctx, "TRACKS")
        reaper.ImGui_Separator(ctx)

        reaper.ImGui_Selectable(ctx, "Kick")
        reaper.ImGui_Selectable(ctx, "Snare")
        reaper.ImGui_Selectable(ctx, "Bass", true)
        reaper.ImGui_Selectable(ctx, "Lead")
        reaper.ImGui_Selectable(ctx, "Pad")

        reaper.ImGui_EndChild(ctx)

        reaper.ImGui_SameLine(ctx)

        --------------------------------------------------
        -- RIGHT PANEL
        --------------------------------------------------

        reaper.ImGui_BeginChild(
            ctx,
            "presets",
            0,
            0,
            reaper.ImGui_ChildFlags_Border()
        )

        reaper.ImGui_Text(ctx, "BASS")
        reaper.ImGui_Separator(ctx)

        reaper.ImGui_Selectable(ctx, "clean")
        reaper.ImGui_Selectable(ctx, "warm", true)
        reaper.ImGui_Selectable(ctx, "sub")
        reaper.ImGui_Selectable(ctx, "distorted")

        reaper.ImGui_EndChild(ctx)

        reaper.ImGui_End(ctx)
    end

    if open then
        reaper.defer(loop)
    else
        reaper.ImGui_DestroyContext(ctx)
    end
end

reaper.defer(loop)
