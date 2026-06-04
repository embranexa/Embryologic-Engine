SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
AUDIO_DECOMPOSITOR_DIR="$SCRIPT_DIR/../Audio Decompositor"


load_tempo_to_TD() {
    local song_name="$1"

    export BOTTLES_CLI="flatpak run --command=bottles-cli com.usebottles.bottles"

    BOTTLE_PATH="$($BOTTLES_CLI info bottles-path)"

    TEMPO_CONTAINER_PATH="$BOTTLE_PATH/TouchDesigner/drive_c/users/steamuser/Desktop/Embra_Nexa/tempo.txt"

    # local json_path="'\"$song_name\".tempo'"
# 
    # local tempo=$(jq $json_path "$AUDIO_DECOMPOSITOR_DIR/assets/6_tempos.json")
    # local tempo=$(jq '."Scroll Me Away (Hypnotic Version)".tempo' "$AUDIO_DECOMPOSITOR_DIR/assets/6_tempos.json")
    # echo "[$song_name]"
    # local tempo=$(jq --arg song "$song_name" '.[$song].tempo' "$AUDIO_DECOMPOSITOR_DIR/assets_cache/$song_name/metadata.json")
    local tempo=$(jq '.tempo' "$AUDIO_DECOMPOSITOR_DIR/assets_cache/$song_name/metadata.json")
    
    # echo -e "$tempo"
    echo $tempo > $TEMPO_CONTAINER_PATH
}

load_audio_to_reaper() {
    echo "$song_name" > /tmp/reaper_song.txt

    local reaper_script="$AUDIO_DECOMPOSITOR_DIR/ReaScript/hydrate_template.lua"
    /opt/REAPER/reaper -nonewinst "$reaper_script"
}

load_audio_exec() {
    local song_name="$1"
    echo -e "loading $song_name"
    load_tempo_to_TD "$song_name"
    load_audio_to_reaper "$song_name" >/dev/null 2>&1 &
}

load_audio() {
    local AUDIO_REPO="$AUDIO_DECOMPOSITOR_DIR/assets_cache"

    log info "Load Song" "Embra Nexa"
    echo "-------------------"
    echo "Choose a repository:"

    # Build list of folders
    local repos=()
    local i=0

    for dir in "$AUDIO_REPO"/*/; do
        repos[i]=$(basename "$dir")
        echo "$i) ${repos[i]}"
        ((i++))
    done

    echo "q) Back"

    read -p "Enter choice: " choice

    case "$choice" in
        q) return ;;
        *)
            # validate numeric input
            if [[ "$choice" =~ ^[0-9]+$ ]] && (( choice >= 0 && choice < ${#repos[@]} )); then
                load_audio_exec "${repos[$choice]}"
            else
                echo "Invalid choice"
            fi
            ;;
    esac
}