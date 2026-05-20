from utils.subprocess_utils import *
from utils.loggable import *
from utils.file_utils import *
from utils.decorators import *
from utils.common import Processor

import json

# pip install yt-dlp
class URLs2Audio(Processor):
    def __init__(self,assets_repo):
        super().__init__(assets_repo)
        
        self.source_repo = self.assets_repo / '2_urls.json'
        self.sink_repo = self.assets_repo / '3_audio'

    # download: yt-dlp
    def urls2audios(self,urls: list[str]):
        cmd = [
            'yt-dlp',
            '-P', self.sink_repo,
            '-o', '%(title)s.%(ext)s', # naming convention
            '-x', # extract audio
            '--audio-format', 'wav',
        ] + urls

        run_cmd_with_env(cmd,'yt-dl')

    def postprocess_names(self):

        # remove '.' except for extension
        def keep_last_dot(s):
            last = s.rfind('.')
            if last == -1:
                return s  # no dots at all
            return s[:last].replace('.', '') + s[last:]
        
        for audio_file in get_files(self.sink_repo):
            new_name = self.sink_repo / keep_last_dot(audio_file.name)
            rename(audio_file,new_name)

    @catch_errors
    @timer
    def process_batch(self):

        songs2urls = json.load(open(self.source_repo))
        urls = list(songs2urls.values())

        if not len(urls):
            raise Exception('No URLs found')

        self.log(f'Downloading Audio for {len(urls)} URLs',Msg.ACTING)

        self.urls2audios(urls)

        self.postprocess_names()