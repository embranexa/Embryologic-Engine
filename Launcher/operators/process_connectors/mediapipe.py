import os, subprocess, time
from pathlib import Path

def wait_for_mediapipe():
    print('I*Waiting for MediaPipe...')

    tmp_ready = '/tmp/mediapipe_ready'
    while not os.path.exists(tmp_ready):
        time.sleep(0.2)

    print('I*MediaPipe ready')

def connect_mediapipe():

    script_dir = Path(__file__).parent.resolve()
    script_path = script_dir / 'mediapipe.sh'

    # print(f'A*Executing {script_path}')

    subprocess.Popen([script_path])
    
    return True
    # wait_for_mediapipe()