from utils.subprocess_utils import *
from utils.loggable import *
from utils.file_utils import *
from utils.decorators import *
from utils.common import Processor

import json

# pip install yt-dlp
class URLs2Audio(Processor):
    def __init__(self,assets_repo,surrogate):
        super().__init__(assets_repo,surrogate)
        
        self.source_repo = self.assets_repo / '2_urls.json'
        self.sink_repo = self.assets_repo / '3_audio'

    def urls2audios_surrogate(self,search_results: list[str]):
        titles = [sr['title'] for sr in search_results]
        for title in titles:
            open(self.sink_repo / f'{title}.wav','w')

    # download: yt-dlp
    def urls2audios(self,search_results: list[str]):

        urls = [sr['url'] for sr in search_results]

        cmd = [
            'yt-dlp',
            '-P', self.sink_repo,
            '-o', '%(title)s.%(ext)s', # naming convention
            '-x', # extract audio
            '--audio-format', 'wav',
        ] + urls

        run_cmd(cmd,
                bin='yt-dlp',
                env='yt-dl')

    def postprocess_names(self):

        # remove '.' except for extension
        def keep_last_dot(s):
            last = s.rfind('.')
            if last == -1:
                return s  # no dots at all
            return s[:last].replace('.', '') + s[last:]
        
        def weird_shit(s):
            return s.replace('｜','|').replace('＂',"\"")
        
        def postprocess_chain(s):
            s = keep_last_dot(s)
            s = weird_shit(s)
            return s
        
        for audio_file in get_files(self.sink_repo):
            new_name = self.sink_repo / postprocess_chain(audio_file.name)
            rename(audio_file,new_name)

    def get_search_results(self):
        
        songs2urls = json.load(open(self.source_repo))

        bad_results = [k for k,v in songs2urls.items() if v['url'] == 'DNE']
        for song in bad_results:
            self.log(f'URL not found for song: "{song}"',Msg.WARNING)

        search_results = [search_result for search_result in songs2urls.values() if search_result['url'] != 'DNE']
        return search_results

    @catch_errors
    @timer
    def process_batch(self):

        search_results = self.get_search_results()

        num_assets_processed = len(search_results)

        if not num_assets_processed:
            raise Exception('No URLs found')

        self.log(f'Downloading Audio for {num_assets_processed} URL(s)',Msg.ACTING)

        if self.surrogate:
            self.urls2audios_surrogate(search_results)
        else:
            self.urls2audios(search_results)

            self.postprocess_names()

        return num_assets_processed