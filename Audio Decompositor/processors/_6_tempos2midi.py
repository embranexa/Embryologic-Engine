from utils.subprocess_utils import *
from utils.loggable import *
from utils.file_utils import *
from utils.decorators import *
from utils.common import Processor

import json

# pip install yt-dlp
class Tempos2MIDI(Processor):
    def __init__(self,assets_repo,surrogate):
        super().__init__(assets_repo,surrogate)
        
        self.source_repo = self.assets_repo / '6_tempos.json'
        self.sink_repo = self.assets_repo / '7_midi'

    def tempos2midi_surrogate(self):
        for f in get_files(self.assets_repo / '4_stems'):
            open(f / 'tempo.midi', 'w')

    def tempos2midi(self):
        cmd = [
            'operators/_6_tempos2midi.py',
        ]

        run_cmd(cmd,
                env='tempo_extractor')

    @catch_errors
    @timer
    def process_batch(self):

        tempos_json = json.load(open(self.source_repo))
        songs = tempos_json.keys()

        num_assets_processed = len(songs)

        if not num_assets_processed:
            raise Exception('No Tempo Feature Sets found')

        self.log(f'Generating Tempo MIDI for {num_assets_processed} Song(s)',Msg.ACTING)


        if self.surrogate:
            self.tempos2midi_surrogate()
        else:
            self.tempos2midi()

        remove_dir(self.sink_repo)

        return num_assets_processed