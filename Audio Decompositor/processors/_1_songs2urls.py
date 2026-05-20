from utils.subprocess_utils import *
from utils.loggable import *
from utils.file_utils import *
from utils.decorators import *
from utils.common import Processor

# pip install youtube-video-search
class Songs2URLs(Processor):
    def __init__(self,assets_repo):
        super().__init__(assets_repo)
        
        self.source_repo = self.assets_repo / '1_songs.txt'
        self.sink_repo = self.assets_repo / '2_urls.json'

    def songs2urls(self,songs: list[str]):
        cmd = [
            'python', 'operators/_1_songs2urls.py',
        ] + songs

        run_cmd_with_env(cmd,'yt-search')

    @catch_errors
    @timer
    def process_batch(self):

        songs = [s.strip() for s in open(self.source_repo, 'r')]

        if not len(songs):
            raise Exception('No songs found')

        self.log(f'Harvesting URLs for {len(songs)} songs',Msg.ACTING)

        self.songs2urls(songs)