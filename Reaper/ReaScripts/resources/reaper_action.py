# Import and organize media in REAPER using reapy
import reapy
from reapy import RPR

# --- USER CONFIGURATION ---

SONG = 'name'

# --- SCRIPT CONFIG ---

from pathlib import Path
ASSETS_REPO = r'C:\Users\redford.hudson\Desktop\Projects\0. Embryologic Engine gen2\Audio Decompositor\assets\4_stems'
ASSETS_REPO = Path(ASSETS_REPO)

# Folder structure: {folder_name: [list of track names]}
TRACK_HIERARCHY_GENETICS = {
    'audio': {
        'type':'container',
        'children':{
            'no_drums':{'type':'audio'},
            'drums':{'type':'audio'},
            'drum_leaves':{
                'type':'container',
                'children':{
                    'kick':{'type':'audio'},
                    'snare':{'type':'audio'},
                    'other_drums':{'type':'audio'},
                }
            }
        }
    },
    'MIDI': {
        'type':'container',
        'children':{
            'kick':{'type':'midi'},
            'snare':{'type':'midi'},
        }
    }
}

# --- SCRIPT START ---

class Reaper_Project:
    def __init__(self) -> None:
        
        with reapy.inside_reaper():
            self.project = reapy.Project()

        self.num_tracks = 0

    def decode_track_hierarchy(self,track_hierarchy,parent=None):

        for track_name,contents in track_hierarchy.items():

            self.track_idx = self.num_tracks
            track = self.tracks[self.track_idx]
            track.name = track_name

            self.num_tracks += 1

            track.parent = parent

            track_type = contents['type']
            track.is_folder = track_type == 'container'

            if track_type == 'container':
                self.decode_track_hierarchy(contents['children'],
                                            parent=self.track_idx)
            else:
                path = (ASSETS_REPO / track_name).with_suffix(track_type)
                RPR.RPR_InsertMedia(path, 0) 

    def configure(self):
        with reapy.inside_reaper():
            self.decode_track_hierarchy(TRACK_HIERARCHY_GENETICS)

        self.add_delay()

    def add_delay(self):
        FX_DELAY = 'delay'
        fx = self.tracks['audio'].add_fx(FX_DELAY)
        fx.params['delay_ms'] = 2000

if __name__ == '__main__':
    Reaper_Project().configure()