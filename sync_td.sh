#!/bin/bash

windows_root="/home/embryonia/.var/app/com.usebottles.bottles/data/bottles/bottles/TouchDesigner/drive_c/users/steamuser/Desktop"
asset="Networks/performance_core.toe"

linux_root="$HOME/Desktop/Embryologic_Engine/TouchDesigner/Assets"

cp "$windows_root/$asset" "$linux_root/"