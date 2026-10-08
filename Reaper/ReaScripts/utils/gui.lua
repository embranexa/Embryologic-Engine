local gui = {}

-- Main Loop
function gui.Loop(state,LoadGUI)

    ctx = state.ctx
    
    -- Push Font
    -- reaper.ImGui_PushFont(ctx, sans_serif)
    
    -- Set window constraints
    reaper.ImGui_SetNextWindowSize(ctx, 450, 150, reaper.ImGui_Cond_FirstUseEver())
    
    -- Begin Window
    local visible, open = reaper.ImGui_Begin(ctx, 'Preset Manager Settings', true)
    
    if visible then

        LoadGUI(ctx) -- Call the passed-in render function
        
        reaper.ImGui_End(ctx)
    end
    
    -- Pop Font
    -- reaper.ImGui_PopFont(ctx)

    -- Continue the GUI loop if the window wasn't closed
    if open then
        -- reaper.defer(Loop)
        -- anonymous function
        reaper.defer(function() gui.Loop(state,LoadGUI) end)
    end
end

local function GenerateAesthetics(state)
  ctx = state.ctx

  reaper.ImGui_Text(ctx, "Preset Storage Actions:")
  reaper.ImGui_Spacing(ctx)

  reaper.ImGui_TextDisabled(ctx, "Current Path:")
  reaper.ImGui_PushStyleColor(
    ctx,
    reaper.ImGui_Col_Text(),
    0x33FF33FF
  )
  reaper.ImGui_TextWrapped(ctx, state.selected_path)
  reaper.ImGui_PopStyleColor(ctx)

  reaper.ImGui_Spacing(ctx)
  reaper.ImGui_Separator(ctx)
  reaper.ImGui_Spacing(ctx)
end

local function LoadFileDialog(state,callback_load)
  local retval, file = reaper.JS_Dialog_BrowseForOpenFiles(
    "Load Vst Preset",
    state.REPO_PATH,
    "",
    "",
    false
  )

  if retval and file and file ~= "" then

      local first_file = file:match("([^\r\n]+)") or file

    -- Only accept JSON files
    if first_file:lower():match("%.json$") then

      state.selected_path =
        first_file:match("(.*[/\\])") or state.REPO_PATH

      reaper.SetExtState(
        "MyPresetManager",
        "preset_path",
        state.selected_path,
        true
      )

      if callback_load then
        callback_load(first_file)
      end

    else

      reaper.ShowMessageBox(
        "Please select a .json preset file.",
        "Invalid Preset File",
        0
      )

    end
  end
end

local function SaveFileDialog(state,callback_save)
  -- Always open from REPO_PATH
  local start_dir = state.REPO_PATH

  local retval, file = reaper.JS_Dialog_BrowseForSaveFile(
    "Save Preset As",
    start_dir,
    "new_preset.json",
    ""
  )

  if retval and file and file ~= "" then

    -- Add .json if user didn't type it
    if not file:lower():match("%.json$") then
      file = file .. ".json"
    end

    -- Update current directory to where file was saved
    state.selected_path =
      file:match("(.*[/\\])") or state.REPO_PATH

    reaper.SetExtState(
      "MyPresetManager",
      "preset_path",
      state.selected_path,
      true
    )

    if callback_save then
      callback_save(file)
    end
  end
end

function gui.PresetBrowser(state, callback_load, callback_save)
  local ctx = state.ctx

  GenerateAesthetics(state)  

  if reaper.ImGui_Button(ctx, "📂 Load Preset...") then
    LoadFileDialog(state,callback_load)
  end

  reaper.ImGui_SameLine(ctx)

  if reaper.ImGui_Button(ctx, "💾 Save Preset As...") then
    SaveFileDialog(state,callback_save)
  end
end

return gui