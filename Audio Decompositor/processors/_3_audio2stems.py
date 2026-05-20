from utils.subprocess_utils import *
from utils.loggable import *
from utils.file_utils import *
from utils.decorators import *
from utils.common import Processor

# pip install demucs
class Audio2Stems(Processor):
    def __init__(self,assets_repo):
        super().__init__(assets_repo)
        
        self.source_repo = self.assets_repo / '3_audio'
        self.sink_repo = self.assets_repo / '4_stems'

    # split stems: demucs
    def audio2stems(self,audio_files: list[str]):

        # -j -> parallel jobs
        cmd = [
            'demucs', 
            '--out', self.sink_repo,
            '--two-stems','drums',  # Only extract drums
        ] + audio_files

        run_cmd_with_env(cmd,'stem-splitter')

    @catch_errors
    @timer
    def process_batch(self):
        
        audio_files = get_files(self.source_repo)

        if not len(audio_files):
            raise Exception('No audio files found')

        self.log(f'Splitting Stems for {len(audio_files)} audio files',Msg.ACTING)

        self.audio2stems(audio_files)

        # remove_dir(self.sink_repo / 'peaks')
        flatten_dir(self.sink_repo)
