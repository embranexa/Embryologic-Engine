from utils.subprocess_utils import *
from utils.loggable import *
from utils.file_utils import *
from utils.decorators import *
from utils.common import Processor

# MODEL_DIR='checkpoints/e-gmd_checkpoint'
DRUMSEP_CHECKPOINT = '49469ca8'

class Leaves2MIDI(Processor):
    def __init__(self,assets_repo):
        super().__init__(assets_repo)
        
        self.source_repo = self.assets_repo / '4_stems'
        self.sink_repo = self.assets_repo / '6_midi'

    def leaves2midi(self,stem_containers: list[str]):

        cmd = [
            'python', 'operators/_5_leaves2midi.py',
        ] + stem_containers[:1]

        run_cmd_with_env_and_logs(cmd,'nexa')

    @catch_errors
    @timer
    def process_batch(self):
        
        stem_containers = get_dirs(self.source_repo)
        # stem_files = [(f / f.name).with_suffix('.wav') for f in stem_containers]

        if not len(stem_containers):
            raise Exception('No stem containers found')

        self.log(f'Detecting Transient Peaks for {len(stem_containers)} drum leaf sets',Msg.ACTING)

        self.leaves2midi(stem_containers)

        remove_dir(self.assets_repo / '6_midi')
