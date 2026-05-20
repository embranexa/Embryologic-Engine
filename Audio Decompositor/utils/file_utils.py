import os, json
import shutil
from pathlib import Path

def create_dir(path):
    path.mkdir(exist_ok=True)

def get_files(repo):
    # return [Path(f) for f in os.listdir(repo)]
    return [repo / f for f in os.listdir(str(repo))]

def get_dirs(repo):
    # files = [(Path(repo) / f) for f in os.listdir(repo)]
    files = get_files(repo)
    # return [f for f in files if (repo / f).is_dir()]
    return [f for f in files if f.is_dir()]

def loadJSON(path):
    return json.load(open(path,'r',encoding='utf-8'))

def saveJSON(data,path):
    json.dump(data, open(path, 'w'), indent=4)

def rename(old_name,new_name):
    os.rename(old_name,new_name)

def remove_file(path):
    os.remove(path)

def move_file(source, destination):
    shutil.move(source, destination)

def remove_dir(dir):
    shutil.rmtree(dir)

# remove redundant /htdemucs intermediary directory
def flatten_dir(dir):

    out_dir = Path(dir)

    for model_dir in out_dir.iterdir():
        if not model_dir.is_dir():
            continue

        for track_dir in model_dir.iterdir():
            if not track_dir.is_dir():
                continue

            final_dir = out_dir / track_dir.name
            final_dir.mkdir(parents=True, exist_ok=True)

            for wav in track_dir.glob('*.wav'):
                shutil.move(str(wav), str(final_dir / wav.name))

            # remove empty folders
            track_dir.rmdir()
        model_dir.rmdir()