import sys

from operators.monitors.processes import *
from operators.process_connectors import *
from operators.activate_optimizers import activate_optimizers

def connect_processes(no_webcam=False):

    connected_all = True

    # print('I*Connecting processes...')
    
    for process in PROCESS_ID_PATTERNS.keys():
        connect_func = eval(f'connect_{process.lower()}')

        if no_webcam and process == 'MediaPipe':
           continue
           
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
        # print(f'S*Connected Embra Nexa')
        pass
    else:
        print(f'E*Failed to connect all processes')

def main():
    if not monitor_all(target='offline',log=False):
        print('W*Not all processes disconnected. Disconnect them first. Aborting')
        return
        
    args = sys.argv[1:]
    # ignore_sensors = len(args) and '--ignore-devices' in args
    ignore_sensors = True

    if not ignore_sensors:
        from operators.monitors.sensors import monitor_all_sensors
        if not monitor_all_sensors(log=False):
            print('W*Not all sensors connected. Connect them first. Aborting')
            return
        else:
            print('A*Sensors connected. Proceeding')

    activate_optimizers()
    
    no_webcam = len(args) and '--no-webcam' in args

    connect_processes(no_webcam)

if __name__=='__main__':
    main()
