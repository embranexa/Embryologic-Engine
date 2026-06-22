from utils.subprocess_utils import *
from utils.loggable import *
from utils.file_utils import *
from utils.decorators import *
from utils.common import Processor

# pip install demucs
class Audio2Stems(Processor):
    def __init__(self,assets_repo,surrogate):
        super().__init__(assets_repo,surrogate)
        
        self.source_repo = self.assets_repo / '3_audio'
        self.sink_repo = self.assets_repo / '4_stems'

    def audio2stems_surrogate(self,audio_files: list[str]):

        from pathlib import Path

        for f in audio_files:
            f = Path(f)
            song_name = Path(f).stem
            dir_name = self.sink_repo / song_name
            create_dir(dir_name)

            for stem in ['drums','no_drums']:
                file_name = dir_name / f'{stem}.wav'
                open(file_name,'w')

    # split stems: demucs
    def audio2stems(self,audio_files: list[str]):

        # -j -> parallel jobs
        cmd = [
            '--out', self.sink_repo,
            # '--two-stems','drums',  # Only extract drums
        ] + audio_files

        run_cmd(cmd,
                env='stem-splitter',
                bin='demucs')

    @catch_errors
    @timer
    def process_batch(self):
        
        audio_files = get_files(self.source_repo)

        num_assets_processed = len(audio_files)

        if not num_assets_processed:
            raise Exception('No audio files found')

        self.log(f'Splitting Stems for {num_assets_processed} Audio File(s)',Msg.ACTING)

        if self.surrogate:
            self.audio2stems_surrogate(audio_files)
        else:
            self.audio2stems(audio_files)

            # remove_dir(self.sink_repo / 'peaks')
            flatten_dir(self.sink_repo)

        return num_assets_processed
