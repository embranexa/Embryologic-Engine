import psutil

PROCESS_ID_PATTERNS = {
    'Reaper': '/opt/REAPER/reaper',
    'MediaPipe': 'mediapipe',
    'TouchDesigner': 'TouchDesigner.exe',
    # 'TidalCycles': 'Embryologic_Engine/TidalCycles' # detects ghci server, not vscode; doesn't close
    # 'TidalCycles': '/usr/share/code/code\ /home/embryonia/Desktop/Embryologic_Engine/TidalCycles/'
    'TidalCycles': '"/usr/share/code/code /home/embryonia/Desktop/Embryologic_Engine/TidalCycles/"'
    # 'TidalCycles': '/usr/share/code/code'
}

def get_pids(pattern):
    '''Return a list of PIDs matching the process pattern.'''
    # pattern = PROCESS_ID_PATTERNS[process]
    pids = []
    for proc in psutil.process_iter(['pid', 'name', 'exe', 'cmdline']):
        try:
            # Check if pattern is in the process command line or executable path
            cmdline = ' '.join(proc.info['cmdline']) if proc.info['cmdline'] else ''
            exe = proc.info['exe'] or ''
            if pattern in cmdline or pattern in exe:
                pids.append(proc.info['pid'])
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return pids

def monitor(process):

    id_pattern = PROCESS_ID_PATTERNS[process]
    pids = get_pids(id_pattern)
    return len(pids) > 0

def monitor_all(target='online',log=True):
    all_on_target = True

    for process in PROCESS_ID_PATTERNS.keys():

        online = monitor(process)
        status_flag = 1 if online else 0

        if log:
            print(f'{process}|{status_flag}')
    
        if (online and target=='offline') or (not online and target=='online'):
            all_on_target = False

    return all_on_target


if __name__ == '__main__':
    monitor_all()