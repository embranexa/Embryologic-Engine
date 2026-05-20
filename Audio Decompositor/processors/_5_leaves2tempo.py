from utils.subprocess_utils import *
from utils.loggable import *
from utils.file_utils import *
from utils.decorators import *
from utils.common import Processor

# pip install youtube-video-search
class Leaves2Tempos(Processor):
    def __init__(self,assets_repo):
        super().__init__(assets_repo)
        
        self.source_repo = self.assets_repo / '4_stems'
        self.sink_repo = self.assets_repo / '6_tempos.json'

    def leaves2tempos(self,bombo_leaves: list[str]):
        # self.log(bombo_leaves)
        # return
        cmd = [
            'python', 'operators/_5_leaves2tempos.py',
        ] + bombo_leaves

        run_cmd_with_env_and_logs(cmd,'tempo_extractor')

    @catch_errors
    @timer
    def process_batch(self):

        stem_containers = get_dirs(self.source_repo)
        bombo_leaves = [f / 'bombo.wav' for f in stem_containers]

        if not len(stem_containers):
            raise Exception('No stem containers found')

        self.log(f'Extracting Tempo Features from {len(stem_containers)} Bombo Leaves',Msg.ACTING)

        self.leaves2tempos(bombo_leaves)