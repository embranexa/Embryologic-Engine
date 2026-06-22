import os, subprocess, time
from pathlib import Path

def wait_for_mediapipe():
    print('I*Waiting for MediaPipe...')

    tmp_ready = '/tmp/mediapipe_ready'
    while not os.path.exists(tmp_ready):
        time.sleep(0.2)

    print('I*MediaPipe ready')
    
MEDIAPIPE_CMD = (
    'cd ~/Desktop/Embryologic_Engine/MediaPipe\n'
    'source ~/miniconda3/etc/profile.d/conda.sh\n'
    'conda activate mediapipe\n'
    'sudo modprobe v4l2loopback\n'
    # 'touch /tmp/mediapipe_ready\n'
    'python analyze_hands.py --mode td\n'
)

def connect_mediapipe(headless=True):

    if headless:
        # Headless: run in background, log output
        full_cmd = f'nohup bash -lc "{MEDIAPIPE_CMD}" > /tmp/mediapipe.log 2>&1 &'
    else:
        # Headed: open GNOME terminal, keep open after script
        mediapipe_cmd_with_exec = MEDIAPIPE_CMD + 'exec bash\n'
        full_cmd = f'gnome-terminal -- bash -lc "{mediapipe_cmd_with_exec}"'
        
    mode = 'headless' if headless else 'headed'
    print(f'A*Starting MediaPipe in {mode} mode')
    subprocess.Popen(full_cmd, shell=True)
    
    # wait_for_mediapipe()

    return True