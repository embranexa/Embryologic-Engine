from utils.subprocess_utils import *
from utils.loggable import *
from utils.file_utils import *
from utils.decorators import *
from utils.common import Processor

class MIDI2Reaper(Processor):
    def __init__(self, source_repo):
        super().__init__(source_repo)
        
        # self.source_repo = self.assets_repo / '1_songs.txt'
        
        self.source_repo = self.assets_repo / '4_stems'
        self.sink_repo = self.assets_repo / '6_reaper'

    def midi2reaper(self,songs: list[str]):
        cmd = [
            'python', 'operators/_5_midi2rpp.py',
        ] + songs

        run_cmd_with_env(cmd,'reathon')

    @catch_errors
    @timer
    def process_batch(self):

        # songs = list(open(self.source_repo, 'r'))

        # if not len(songs):
        #     raise Exception('No songs found')
        
        song_folders = get_dirs(self.source_repo)
        songs = [f.name for f in song_folders]

        if not len(songs):
            raise Exception('No stem files found')

        self.log(f'Generating Reaper Patch for {len(songs)} songs')

        self.midi2reaper(songs)