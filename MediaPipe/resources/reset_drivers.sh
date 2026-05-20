# https://askubuntu.com/a/1519542

#!/bin/bash

# Change to superuser
sudo su

# Get the list of USB devices managed by xhci_hcd
devices=$(ls -1 /sys/bus/pci/drivers/xhci_hcd | grep '0000:')

# Unbind each device
for device in $devices; do
    echo -n "$device" | tee /sys/bus/pci/drivers/xhci_hcd/unbind
done

# Bind each device
for device in $devices; do
    echo -n "$device" | tee /sys/bus/pci/drivers/xhci_hcd/bind
done

echo "Unbinding and binding of USB devices completed."
