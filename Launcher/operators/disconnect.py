import os, time, signal, subprocess

from operators.monitor_processes import *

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
            try:
                os.kill(pid, signal.SIGTERM)
            except Exception as e:
                print(f'E*Failed to disconnect {process} (PID {pid}): {e}')

    return True

def disconnect_processes():

    print('I*Disconnecting processes...')
    
    for process in PROCESS_ID_PATTERNS.keys():
        disconnect_process(process)

def main():
    if monitor_all(target='offline',log=False):
        print('W*All processes already disconnected. Aborting')
    else:
        disconnect_processes()

if __name__=='__main__':
    main()