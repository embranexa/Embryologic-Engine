import os, sys, json, subprocess

from utils.paths import AUDIO_DECOMPOSITOR_DIR
from operators.process_connectors.touchdesigner import get_bottles_root

def load_tempo_to_TD(song_name):
    
    # 1. source -> tempo
    source_path = AUDIO_DECOMPOSITOR_DIR / 'assets_cache' / song_name / 'metadata.json'
    with open(source_path, 'r') as f:
        metadata = json.load(f)
    tempo = metadata['tempo']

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

def load_audio_to_reaper(song_name):
    with open('/tmp/reaper_song.txt', 'w') as f:
        f.write(song_name)
    reaper_script = AUDIO_DECOMPOSITOR_DIR / 'ReaScript' / 'hydrate_template.lua'
    subprocess.run(
        ['/opt/REAPER/reaper', '-nonewinst', reaper_script],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL
    )

def load_song(song_name):
    print(f'A*Loading Song: "{song_name}"')
    load_tempo_to_TD(song_name)
    load_audio_to_reaper(song_name)
    # subprocess.Popen(lambda: load_audio_to_reaper(song_name), shell=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

if __name__ == '__main__':

    args = sys.argv

    song = args[1]
    load_song(song)