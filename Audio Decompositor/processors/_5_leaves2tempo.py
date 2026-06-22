from utils.subprocess_utils import *
from utils.loggable import *
from utils.file_utils import *
from utils.decorators import *
from utils.common import Processor

# pip install youtube-video-search
class Leaves2Tempos(Processor):
    def __init__(self,assets_repo,surrogate):
        super().__init__(assets_repo,surrogate)
        
        self.source_repo = self.assets_repo / '4_stems'
        self.sink_repo = self.assets_repo / '6_tempos.json'

    def leaves2tempos_surrogate(self,bombo_leaves: list[str]):

        tempos_json = {}
        import random
        for f in bombo_leaves:
            song_name = f.parent.stem
            tempos_json[song_name] = {
                'tempo':random.randint(80,180),
                'beat_times':list(range(0,5)),
            }
        import json
        json.dump(tempos_json,open(self.sink_repo,'w'))

    def leaves2tempos(self,bombo_leaves: list[str]):
        cmd = [
            'operators/_5_leaves2tempos.py',
        ] + bombo_leaves

        run_cmd(cmd,
                env='tempo_extractor')

    @catch_errors
    @timer
    def process_batch(self):

        stem_containers = get_dirs(self.source_repo)
        bombo_leaves = [f / 'bombo.wav' for f in stem_containers]

        num_assets_processed = len(stem_containers)

        if not num_assets_processed:
            raise Exception('No stem containers found')

        self.log(f'Extracting Tempo Features from {num_assets_processed} Bombo Leave(s)',Msg.ACTING)

        if self.surrogate:
            self.leaves2tempos_surrogate(bombo_leaves)
        else:
            self.leaves2tempos(bombo_leaves)
            
        return num_assets_processed