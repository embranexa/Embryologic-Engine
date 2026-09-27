import os, time, signal, subprocess

from operators.monitors.processes import *
from operators.activate_optimizers import de_activate_optimizers

def disconnect_process(process):

    id_pattern = PROCESS_ID_PATTERNS[process]
    pids = get_pids(id_pattern)

    if not pids:
        print(f'W*{process} already disconnected')
        return False

    if process == 'TouchDesigner':
        print(f'A*Disconnecting TouchDesigner (tree kill)')
        
        # Try to kill by name (like pkill -fi)
        subprocess.run(['pkill', '-fi', 'TouchDesigner.exe'])
        subprocess.run(['pkill', '-fi', 'start.exe'])
        time.sleep(2)
        # Force kill if needed
        subprocess.run(['pkill', '-9', '-fi', 'TouchDesigner.exe'], stderr=subprocess.DEVNULL)
        subprocess.run(['pkill', '-9', '-fi', 'start.exe'], stderr=subprocess.DEVNULL)
    else:
        # Normal processes
        print(f'A*Disconnecting {process}')
        for pid in pids:
            # print(pid)
            try:
                os.kill(pid, signal.SIGTERM)
            except Exception as e:
                print(f'E*Failed to disconnect {process} (PID {pid}): {e}')

    return True

def disconnect_virtual_cam():
    cmd = 'sudo modprobe -r v4l2loopback'
    cmd = cmd.split(' ')
    subprocess.run(cmd)
    print("A*Disconnected Virtual Cam")

def disconnect_processes():

    # print('I*Disconnecting processes...')
    
    for process in PROCESS_ID_PATTERNS.keys():

        # if process != 'MediaPipe':
        #     continue
        
        disconnect_process(process)

    de_activate_optimizers()

def main():
    disconnect_virtual_cam()
    if monitor_all(target='offline',log=False):
        print('W*All processes already disconnected. Aborting')
    else:
        disconnect_processes()

if __name__=='__main__':
    main()