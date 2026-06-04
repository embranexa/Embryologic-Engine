#!/usr/bin/env bash

# TOE_PATH_ACTUAL="\"Z:\\home\\embryonia\\.var\\app\\com.usebottles.bottles\\data\\bottles\\bottles\\TouchDesigner\\drive_c\\users\\steamuser\\Desktop\\drum decomposition.toe\""

launch_detached() {
    setsid "$@" > /dev/null 2>&1 < /dev/null &
    disown
}

launch_touchdesigner() {
    export BOTTLES_CLI="flatpak run --command=bottles-cli com.usebottles.bottles"

    BOTTLE_PATH="$($BOTTLES_CLI info bottles-path)"
    TOE_PATH="TouchDesigner/drive_c/users/steamuser/Desktop/drum decomposition.toe"

    full_path="\"$BOTTLE_PATH/$TOE_PATH\""

    # convert to Wine path
    win_path="Z:${full_path//\//\\}"
    
    launch_detached $BOTTLES_CLI run -b TouchDesigner -p TouchDesigner "$win_path"
    # launch_decoupled_process $BOTTLES_CLI run -b TouchDesigner -p TouchDesigner "$win_path" # doesn't work
}

stop_touchdesigner() {

    # log info "Process Manager" "Stopping TouchDesigner..."

    pkill -fi "TouchDesigner.exe"
    pkill -fi "start.exe"

    # sleep 2

    # # force cleanup if anything remainsstop_touchdesigner
    # pkill -9 -fi "TouchDesigner.exe" 2>/dev/null
    # pkill -9 -fi "start.exe" 2>/dev/null

    # log success "Process Manager" "TouchDesigner stopped"
}

# launch_touchdesigner
# stop_touchdesigner