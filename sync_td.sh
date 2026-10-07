#!/bin/bash

windows_root="/home/embryonia/.var/app/com.usebottles.bottles/data/bottles/bottles/TouchDesigner/drive_c/users/steamuser/Desktop/Networks"

linux_root="$HOME/Desktop/Embryologic_Engine/TouchDesigner/Assets"

cp "$windows_root/performance_core.toe" "$linux_root/"
cp "$windows_root/mp_experiments.toe" "$linux_root/"
cp "$windows_root/tonnetz.toe" "$linux_root/"