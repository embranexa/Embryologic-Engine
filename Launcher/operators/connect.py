import sys, subprocess

from operators.monitor_processes import *
from operators.process_connectors import *

def clean_serial():
    # cmd = ['conda', 'run', '-n', 'sensor', 'python', 'operators/clean_serial.py']
    ENV_PATH = '/home/embryonia/miniconda3/envs/sensor/bin/python'

    cmd = [
       ENV_PATH,
       'operators/clean_serial.py'
    ]   
    subprocess.run(cmd)

def connect_processes(ignore_sensors):

    if not ignore_sensors:
        clean_serial()

    connected_all = True

    print('I*Connecting processes...')
    
    for process in PROCESS_ID_PATTERNS.keys():

        if process == 'MediaPipe' and ignore_sensors:
            continue

        connect_func = eval(f'connect_{process.lower()}')

        try:
            status = connect_func()

            if status:
                print(f'S*Connected {process}')
            else:
                connected_all = False
                print(f'W*Connecting {process} returned bad flag')
        except Exception as e:
            print(f'E*Failed to connect {process}: {e}')
            
    if connected_all:
        print(f'S*Connected Embra Nexa')
    else:
        print(f'E*Failed to connect all processes')

def main():
    if not monitor_all(target='offline',log=False):
        print('W*Not all processes disconnected. Disconnect them first. Aborting')
        return
        
    args = sys.argv[1:]
    ignore_sensors = len(args) and '--ignore-devices' in args

    if not ignore_sensors:
        from operators.monitor_sensors import monitor_all as monitor_all_sensors
        if not monitor_all_sensors(log=False):
            print('W*Not all sensors connected. Connect them first. Aborting')
            return
        else:
            print('A*Sensors connected. Proceeding')

    connect_processes(ignore_sensors)

if __name__=='__main__':
    main()