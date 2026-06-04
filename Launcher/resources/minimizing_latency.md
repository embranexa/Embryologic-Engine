BUFFER SIZE

jack (PW) inherits buffer size from system;
 -> can't change in REAPER
 
- list apps
pw-top

- list
pw-metadata -n settings

- change buffer size
pw-metadata -n settings 0 clock.force-quantum 128

* resets on boot

======== [ CPU GOVERNOR ] ======

- check mode:
cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor

- change mode:
system76-power profile performance

- GUI:
sudo apt install cpupower-gui
<launch> cpupower-gui

* resets on boot
-> enable/disable via EmbraNexa

======= [ REQUEST

- check:
ulimit -r
95 -> user has priority
0 -> user does NOT have priority

- config:
sudo nano /etc/security/limits.d/audio.conf

- add user:
sudo usermod -aG audio $USER
