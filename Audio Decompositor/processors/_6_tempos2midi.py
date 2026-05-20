from utils.subprocess_utils import *
from utils.loggable import *
from utils.file_utils import *
from utils.decorators import *
from utils.common import Processor

import json

# pip install yt-dlp
class Tempos2MIDI(Processor):
    def __init__(self,assets_repo):
        super().__init__(assets_repo)
        
        self.source_repo = self.assets_repo / '6_tempos.json'
        self.sink_repo = self.assets_repo / '7_midi'

    # download: yt-dlp
    def tempos2midi(self):
        cmd = [
            'python', 'operators/_6_tempos2midi.py',
        ]

        run_cmd_with_env_and_logs(cmd,'tempo_extractor')

    @catch_errors
    @timer
    def process_batch(self):

        tempos_json = json.load(open(self.source_repo))
        songs = tempos_json.keys()

        if not len(songs):
            raise Exception('No Tempo Feature Sets found')

        self.log(f'Generating Tempo MIDI for {len(songs)} Songs',Msg.ACTING)

        self.tempos2midi()

        remove_dir(self.sink_repo)