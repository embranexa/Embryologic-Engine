from utils.subprocess_utils import *
from utils.loggable import *
from utils.file_utils import *
from utils.decorators import *
from utils.common import Processor

class Playlist2Songs(Processor):
    def __init__(self,assets_repo):
        super().__init__(assets_repo)
        
        # self.source_repo = self.assets_repo / '1_songs.txt'
        self.sink_repo = self.assets_repo / '1_songs.txt'

    def playlist2songs(self,playlist_name: str):

        # tracks = ['test']
        # with open(self.sink_repo, 'w') as f:
        #     f.write('\n'.join(tracks))

        # return
        cmd = [
            'python', 'operators/_0_playlist2songs.py',
            playlist_name
        ]

        run_cmd_with_env(cmd,'requests')

    @catch_errors
    @timer
    def process_batch(self):

        playlist_name = 'heavy_dnb'

        self.log(f'Harvesting Songs from playlist "{playlist_name}"',Msg.ACTING)

        self.playlist2songs(playlist_name)