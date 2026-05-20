from utils.subprocess_utils import *
from utils.loggable import *
from utils.file_utils import *
from utils.decorators import *
from utils.common import Processor

MODEL_DIR='checkpoints/e-gmd_checkpoint'

class Stems2MIDI(Processor):
    def __init__(self,assets_repo):
        super().__init__(assets_repo)
        
        self.source_repo = self.assets_repo / '4_stems'
        self.sink_repo = self.assets_repo / '5_midi'

    # transcribe drums: magenta onset&frames (OaF) drums
    def stems2midi(self,stem_files: list[str]):

        cmd = [
            'onsets_frames_transcription_transcribe',
            '--model_dir', MODEL_DIR,
            '--config','drums',
            # '--output_dir', self.sink_repo,
        ] + stem_files

        run_cmd_with_env(cmd,'magenta')

    @catch_errors
    @timer
    def process_batch(self):
        
        song_folders = get_dirs(self.source_repo)
        stem_files = [f / 'drums.wav' for f in song_folders]

        if not len(stem_files):
            raise Exception('No stem files found')

        self.log(f'Transcribing MIDI for {len(stem_files)} stem files',Msg.ACTING)

        self.stems2midi(stem_files)

        for song_folder in song_folders:

            song_name = song_folder.name

            source_path = self.source_repo/song_name/'drums.wav.midi'
            sink_path = self.sink_repo/f'{song_name}.midi'
            move_file(source_path,sink_path)

