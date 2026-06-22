SENSOR_MONITOR_CMDS = {
    'Webcam': '[ -e /dev/video0 ] && [ -e /dev/video1 ]',
    'Serial': 'ls /dev/ttyUSB* 1>/dev/null 2>&1'
}
from operators.monitors.base import monitor_all

def monitor_all_sensors(log=True):
    return monitor_all(SENSOR_MONITOR_CMDS,log)

if __name__ == '__main__':
    monitor_all_sensors()