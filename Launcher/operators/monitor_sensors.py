import subprocess

SENSOR_MONITOR_CMDS = {
    'Webcam': '[ -e /dev/video0 ] && [ -e /dev/video1 ]',
    'Serial': 'ls /dev/ttyUSB* 1>/dev/null 2>&1'
}

def monitor(monitor_cmd):
    result = subprocess.run(monitor_cmd, shell=True)
    online = result.returncode == 0
    return online

def monitor_all(log=True):
    all_online = True

    for process,monitor_cmd in SENSOR_MONITOR_CMDS.items():

        online = monitor(monitor_cmd)
        status_flag = 1 if online else 0

        if log:
            print(f'{process}|{status_flag}')
    
        if not online:
            all_online = False

    return all_online

if __name__ == '__main__':
    monitor_all()