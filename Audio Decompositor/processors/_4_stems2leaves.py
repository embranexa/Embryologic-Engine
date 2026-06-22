from utils.subprocess_utils import *
from utils.loggable import *
from utils.file_utils import *
from utils.decorators import *
from utils.common import Processor

# MODEL_DIR='checkpoints/e-gmd_checkpoint'
DRUMSEP_CHECKPOINT = '49469ca8'

class Stems2Leaves(Processor):
    def __init__(self,assets_repo,surrogate):
        super().__init__(assets_repo,surrogate)
        
        self.source_repo = self.assets_repo / '4_stems'
        self.sink_repo = self.assets_repo / '5_leaves'

    def stems2leaves_surrogate(self,stem_files: list[str]):

        
        from pathlib import Path

        for f in stem_files:
            song_name = Path(f).stem
            dir_name = self.source_repo / song_name

            for stem in ['platillo','redoblante','toms','bombo']:
                file_name = dir_name / f'{stem}.wav'
                open(file_name,'w')

    # https://github.com/inagoy/drumsep
    def stems2leaves(self,stem_files: list[str]):

        cmd = [
            'operators/_3_demucs.py',
            '--repo', 'checkpoints',
            '-n', DRUMSEP_CHECKPOINT,
            '-o', self.sink_repo,
            # '--two-stems','drums',  # Only extract drums
        ] + stem_files

        run_cmd(cmd,
                env='stem-splitter')

    def surrogate(self,stem_files: list[str]):
        out_dir = self.sink_repo / DRUMSEP_CHECKPOINT
        create_dir(out_dir)

        for s in stem_files:
            s_out_dir = out_dir / s.stem
            create_dir(s_out_dir)
            for leaf in ['snare','kick','tom','bongo']:
                path = (s_out_dir / leaf).with_suffix('.wav')
                with open(path, 'w') as file:
                    file.write(leaf)

    def rename_stems(self, stem_containers, reverse=False):
        for stem_container in stem_containers:
            drum_stem = stem_container / 'drums.wav'
            renamed = drum_stem.with_stem(stem_container.name)

            if reverse:
                # print(f'{renamed} -> {drum_stem}')
                rename(renamed,drum_stem)
            else:
                # print(f'{drum_stem} -> {renamed}')
                rename(drum_stem,renamed)


    def move_leaves(self, stem_containers):

        for stem_container in stem_containers:
            
            # destination = stem_container
            leaf_container = self.sink_repo / DRUMSEP_CHECKPOINT / stem_container.name

            for leaf in get_files(leaf_container):

                leaf = leaf.name
                destination = stem_container / leaf
                source = leaf_container / leaf
                shutil.move(source, destination)


    @catch_errors
    @timer
    def process_batch(self):
        
        stem_containers = get_dirs(self.source_repo)
        stem_files = [(f / f.name).with_suffix('.wav') for f in stem_containers]

        num_assets_processed = len(stem_files)

        if not num_assets_processed:
            raise Exception('No stem files found')

        self.log(f'Splitting Leaves for {num_assets_processed} Drum Stem File(s)',Msg.ACTING)

        if self.surrogate:
            self.stems2leaves_surrogate(stem_files)
        else:

            self.rename_stems(stem_containers)

            try:
                self.stems2leaves(stem_files)
                # self.surrogate(stem_files)

            except Exception as e:
                raise Exception(e)
            finally:
                self.rename_stems(stem_containers,reverse=True)
                self.move_leaves(stem_containers)
        remove_dir(self.sink_repo)

        return num_assets_processed