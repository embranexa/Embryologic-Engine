import os
from pathlib import Path

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

if os.name == 'nt':
    AUDIO_DECOMPOSITOR_DIR = r'C:\Users\redford.hudson\Desktop\Projects\0. Embryologic Engine\Audio Decompositor'
else:
    # AUDIO_DECOMPOSITOR_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, '..', 'Audio Decompositor'))
    AUDIO_DECOMPOSITOR_DIR = '/home/embryonia/Desktop/Embryologic_Engine/Audio Decompositor'
    
AUDIO_DECOMPOSITOR_DIR = Path(AUDIO_DECOMPOSITOR_DIR)