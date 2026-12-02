== [ setup ] ==

1. Activate ESP-IDF:
. ~/esp/esp-idf/export.sh
2. Locate Port Target: 
lsusb | grep "Silicon Labs"
sudo dmesg | grep ttyUSB
ls /dev/ttyUSB*
3. add permissions to use port
sudo usermod -a -G dialout $USER
newgrp dialout
 - ERROR: "Error: Invalid value for '-p' / '--port': Path '/dev/ttyUSB0' is not readable."

== [ esp32c3 ] ==

[install]
cd ~/esp/esp-idf
./install.sh esp32c3
[verify]
which riscv32-esp-elf-gcc
[set-target]
idf.py set-target esp32c3
[port]
- ttyACM > ttyUSB

== [ flash ] ==
1. build
idf.py build
2. flash
idf.py -p /dev/ttyUSB0 flash
3. monitor
idf.py monitor
4. exit monitor shell
ctrl + ]

-- log USB activity
sudo dmesg -w

==

full:

. ~/esp/esp-idf/export.sh
sudo usermod -a -G dialout $USER
newgrp dialout