
import subprocess

def monitor(monitor_cmd):
    result = subprocess.run(
        monitor_cmd,
        shell=True,
        executable='/bin/bash'
    )
    return result.returncode == 0

def monitor_all(cmd_mapper,log=True):
    all_online = True

    for process,monitor_cmd in cmd_mapper.items():

        online = monitor(monitor_cmd)
        status_flag = 1 if online else 0

        if log:
            print(f'{process}|{status_flag}')
    
        if not online:
            all_online = False

    return all_online