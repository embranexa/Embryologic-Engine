from utils.subprocess_utils import *
from utils.loggable import *
from utils.file_utils import *
from utils.decorators import *
from utils.common import Processor

# pip install youtube-video-search
class Songs2URLs(Processor):
    def __init__(self,assets_repo,surrogate):
        super().__init__(assets_repo,surrogate)
        
        self.source_repo = self.assets_repo / '1_songs.txt'
        self.sink_repo = self.assets_repo / '2_urls.json'

    def songs2urls_surrogate(self,songs: list[str]):

        cmd = [
            'python', 'operators/_1_songs2urls.py',
            '--surrogate',
        ] + songs

        run_cmd(cmd)

    def songs2urls(self,songs: list[str]):

        cmd = [
            'python', 'operators/_1_songs2urls.py',
        ] + songs

        run_cmd_with_env(cmd,'yt-search')
        # run_cmd_with_env_and_logs(cmd,'yt-search')

    def get_cached_songs(self):

        from pathlib import Path
        import json
        
        def extract_name(cached_song_dir):
            metadata = json.load(open(cached_song_dir / 'metadata.json','r'))
            song_name = metadata['original_name']
            return song_name

        cached_songs = [extract_name(cached_song_dir) for cached_song_dir in get_dirs(Path('assets_cache'))]
        return cached_songs

    def get_songs(self,filter_cache=True):
        songs = [s.strip() for s in open(self.source_repo, 'r')]

        # subtract cache
        if filter_cache:
            cached_songs = self.get_cached_songs()
            songs = [s for s in songs if s not in cached_songs]

            self.log(f'{len(cached_songs)} Song(s) cached. Passing through {len(songs)} Song(s).',Msg.CACHE_ANALYTICS)

        return songs

    @catch_errors
    @timer
    def process_batch(self):

        # songs = self.get_songs(filter_cache=False)
        songs = self.get_songs()

        num_assets_processed = len(songs)

        if not num_assets_processed:
            raise Exception('No songs found')

        self.log(f'Harvesting URLs for {num_assets_processed} Song(s)',Msg.ACTING)

        if self.surrogate:
            self.songs2urls_surrogate(songs)
        else:
            self.songs2urls(songs)

        return num_assets_processed
        