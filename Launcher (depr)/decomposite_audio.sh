SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
AUDIO_DECOMPOSITOR_DIR="$SCRIPT_DIR/../Audio Decompositor"

run_in_terminal() {
    local name="$1"
    local cmd="$2"

    gnome-terminal -- bash -lc "
        echo '=== $name ==='
        source ~/miniconda3/etc/profile.d/conda.sh
        $cmd
        exec bash
    "
}

decomposite_audio_exec() {
    run_in_terminal "audio_decompositor" "
        cd \"$AUDIO_DECOMPOSITOR_DIR\"

        python3 decomposite_audio.py 1 8
    "
}

decomposite_audio() {
    open "$AUDIO_DECOMPOSITOR_DIR/assets/1_songs.txt"

    log info "Audio Decompositor" "Embra Nexa"
    echo -e "-------------------"
    echo -e "Choose an action:"
    echo -e "0) Decomposite Audio"
    echo -e "q) Back"

    read -p "Enter choice: " choice

    case "$choice" in
        0) decomposite_audio_exec ;;
        q) : ;;
    esac

    wmctrl -c "1_songs.txt"
}