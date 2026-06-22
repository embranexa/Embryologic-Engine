import os, sys, json, subprocess

from utils.paths import ROOT_DIR
from operators.process_connectors.touchdesigner import get_bottles_root

def get_tempo(song):
    
    # 1. source -> tempo
    source_path = ROOT_DIR / f'Audio Decompositor/assets_cache/{song}/metadata.json'
    with open(source_path, 'r') as f:
        metadata = json.load(f)
    tempo = metadata['tempo']
    return tempo

def load_tempo_to_TD(tempo):

    # 2. tempo -> sink
    BOTTLES_CLI, BOTTLES_ROOT = get_bottles_root()
    EXTENSION_TO_TEMPO_CONTAINER = 'TouchDesigner/drive_c/users/steamuser/Desktop/Embra_Nexa/tempo.txt'
    # sink_path = os.path.join(
    #     BOTTLES_ROOT,
    #     EXTENSION_TO_TEMPO_CONTAINER
    # )
    sink_path = BOTTLES_ROOT / EXTENSION_TO_TEMPO_CONTAINER
    with open(sink_path, 'w') as f:
        f.write(str(tempo))

    print(f'M*Tempo: {tempo}')

REAPER_DIR = ROOT_DIR / 'Reaper/ReaScripts'

def load_audio_to_reaper(song,tempo):

    contents = f'{song}\n{tempo}'
    with open(REAPER_DIR / 'assets/reaper_song.txt', 'w') as f:
        f.write(contents)

    subprocess.run(
        ['/opt/REAPER/reaper', '-nonewinst', REAPER_DIR / 'load_jam.lua'],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL
    )

def load_song(song):
    print(f'A*Loading Song: "{song}"')
    tempo = get_tempo(song)
    load_tempo_to_TD(tempo)
    load_audio_to_reaper(song,tempo)
    # subprocess.Popen(lambda: load_audio_to_reaper(song), shell=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

if __name__ == '__main__':

    args = sys.argv

    song = args[1]
    load_song(song)