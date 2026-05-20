# https://github.com/jamesb93/reathon

from reathon.nodes import Track, Item, Source, Project

def generate_track_with_source(path):
    src = Source(file=path.resolve())
    item = Item(src,
                    position=0,
                    length=500) # ARBITRARY
    track = Track(item)
    return track

from pathlib import Path

ASSET_DIR = Path('assets')

STEM_DIR = ASSET_DIR / '4_stems'
MIDI_DIR = ASSET_DIR / '5_midi'
REAPER_DIR = ASSET_DIR / '6_rpp'

def generate_reaper_project(song_name):

    paths = [
        STEM_DIR / song_name / 'drums.wav',
        STEM_DIR / song_name / 'no_drums.wav',
        MIDI_DIR / f'{song_name}.midi' # DOESN'T WORK
    ]
    
    tracks = [generate_track_with_source(path) for path in paths]
    
    project = Project(*tracks)

    out_path = REAPER_DIR / f'{song_name}.rpp'
    project.write(out_path)

if __name__=='__main__':
    import sys
    songs = sys.argv[1:]

    for song in songs:
        generate_reaper_project(song)