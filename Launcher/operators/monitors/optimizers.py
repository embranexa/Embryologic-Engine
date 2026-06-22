OPTIMIZER_MONITOR_CMDS = {
    # Returns 0 if all CPU governors are 'performance', else 1
    # 'CPU Governor': 'grep -qv performance /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor && exit 1 || exit 0',

    # Returns 0 if system76-power profile is set to 'performance', else 1
    'CPU Governor': 'system76-power profile | grep -q Performance && exit 0 || exit 1',

    # Returns 0 if PipeWire quantum is 128, else 1
    'Audio Buffer Size': 'pw-metadata -n settings 0 clock.force-quantum | grep -q "\'128\'" && exit 0 || exit 1',

    # Returns 0 if real-time priority limit is >= 95, else 1
    'Resource Allocation Limit': '[ $(ulimit -r) -ge 95 ] && exit 0 || exit 1'
}

from operators.monitors.base import monitor_all

def monitor_all_optimizers(log=True):
    return monitor_all(OPTIMIZER_MONITOR_CMDS,log)

if __name__ == '__main__':
    monitor_all_optimizers()