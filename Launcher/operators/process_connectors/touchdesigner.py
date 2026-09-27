import subprocess
from pathlib import Path

def get_bottles_root():
    # Get the bottles path using flatpak
    bottles_cli = ['flatpak', 'run', '--command=bottles-cli', 'com.usebottles.bottles']
    result = subprocess.run(bottles_cli + ['info', 'bottles-path'], capture_output=True, text=True)
    bottles_root = result.stdout.strip()
    return bottles_cli, Path(bottles_root)

def connect_touchdesigner():

    BOTTLES_CLI, BOTTLES_ROOT = get_bottles_root()
    #PATCH_NAME = 'psytrance'
    # PATCH_NAME = 'drum decomposition'
    # PATCH_NAME = 'den'
    #PATCH_NAME = 'tidalcycles'
    #PATCH_NAME = 'ESNE'
    PATCH_NAME = 'performance_core'
    EXTENSION_TO_TOE = f'TouchDesigner/drive_c/users/steamuser/Desktop/Networks/{PATCH_NAME}.toe'
    
    # Build full path and quote
    full_path = BOTTLES_ROOT / EXTENSION_TO_TOE

    # Convert to Wine/Windows path
    win_path = full_path.as_posix().replace('/', '\\')
    win_path = f'Z:{win_path}'

    # Build the command as a list for subprocess
    cmd = BOTTLES_CLI + [
        'run',
        '-b',
        'TouchDesigner',
        '-p',
        'TouchDesigner',
        # f'"{win_path}"'
        win_path
    ]

    # print(cmd)

    # Launch detached (do not wait for process)
    subprocess.Popen(cmd)

    return True

if __name__=='__main__':
    connect_touchdesigner()
