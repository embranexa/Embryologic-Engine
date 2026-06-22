HARDWARE = {
    'CPU': {
        'usage': "top -bn1 | grep 'Cpu(s)' | awk '{print $2 + $4}'",
        'temperature': "sensors | awk '/Tctl:/ {gsub(/\\+/,\"\",$2); gsub(/°C/,\"\",$2); print $2; exit}'",
        'frequency': "awk '/cpu MHz/ {print $4; exit}' /proc/cpuinfo",
        'throttling': 'sudo dmesg | grep -ic throttl',
        'fan speed': None,
    },
    'GPU': {
        'usage': "nvidia-smi --query-gpu=utilization.gpu --format=csv,noheader,nounits",  # NVIDIA only
        'temperature': "nvidia-smi --query-gpu=temperature.gpu --format=csv,noheader,nounits",
        'power draw': "nvidia-smi --query-gpu=power.draw --format=csv,noheader,nounits",
        'voltage': "sensors | awk '/vddgfx:/ {gsub(/\\+/,\"\",$2); print $2; exit}'",
        'memory': "nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits",
        'fan speed': "nvidia-smi --query-gpu=fan.speed --format=csv,noheader,nounits",
    },
    'PSU': {
        'power draw': "sensors | grep -i 'power' | awk '{print $2}' | head -1",  # if available
        'voltage': "sensors | grep -i 'in0:' | awk '{print $2}' | head -1",  # main voltage rail
    },
    "MOBO": {
        "chipset temp": "sensors | grep -i 'chipset' | awk '{print $2}' | tr -d '+' | head -1",
        "VRM temp": "sensors | grep -i 'vrm' | awk '{print $2}' | tr -d '+' | head -1",
        "battery voltage (CMOS)": "sensors | grep -i 'battery' | awk '{print $2}' | head -1"
    },
    "SYS": {
        'fan speed': "sensors | grep -m 1 'fan' | awk '{print $2}'",  # first fan speed
        "uptime": "awk '{print $1/3600}' /proc/uptime",
        "load average": "awk '{print $1}' /proc/loadavg",
        "number of processes": "ps -e --no-headers | wc -l"
    },
    'RAM': {
        'usage': "free | grep Mem | awk '{print $3/$2 * 100.0}'",  # percent used
    },
}

import subprocess

def read_value(monitor_cmd):
    result = subprocess.run(monitor_cmd, shell=True, capture_output=True, text=True)
    value = result.stdout.strip()
    return value

import random

def main():

    for component,metrics in HARDWARE.items():
        for metric,monitor_cmd in metrics.items():

            # value = random.randint(1,100)
            # monitor_cmd = f'echo {value}'
            
            try:
                value = read_value(monitor_cmd)
            except Exception as e:
                print(f'ERROR: {e}')
                value = -1

            line = f'{component}|{metric}|{value}'
            print(line)

if __name__ == '__main__':
    main()