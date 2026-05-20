from utils.loggable import *
from utils.decorators import *
from utils.file_utils import *

from processors._0_playlist2songs import Playlist2Songs
from processors._1_songs2urls import Songs2URLs
from processors._2_urls2audio import URLs2Audio
from processors._3_audio2stems import Audio2Stems
from processors._4_stems2leaves import Stems2Leaves
from processors._5_leaves2midi import Leaves2MIDI
# from processors._6_midi2reaper import MIDI2Reaper

BASE_ASSET_CHAIN = [
    ('playlist','txt'),
    ('song','txt'),
    ('url','json'),
    ('audio','dir'),
    ('stems','dir'),
    ('leaves','dir'),
    ('midi','dir'),
    # ('reaper','dir')
]

BASE_PROCESSOR_CHAIN = [
    Playlist2Songs,
    Songs2URLs,
    URLs2Audio,
    Audio2Stems,
    Stems2Leaves,
    Leaves2MIDI,
    # MIDI2Reaper
]

from pathlib import Path
class Audio_Decompositor(Loggable):
    def __init__(self,args):
        super().__init__()

        self.assets_repo = Path('assets')

        self.source_index,self.sink_index,args = self.handle_args(args)
        
        self.processor_chain = BASE_PROCESSOR_CHAIN[self.source_index:self.sink_index]

    def handle_args(self,args):
        # self.log(args)
        if len(args) < 3:
            self.log('Specify source/sink indices',Msg.ERROR)
            source_index,sink_index = 0,0
        else:
            source_index,sink_index = [int(i) for i in args[1:3]]

        source_asset = BASE_ASSET_CHAIN[source_index]
        sink_asset = BASE_ASSET_CHAIN[sink_index]
        self.log(f'Configuring Chain: {source_asset[0]} ({source_index}) -> {sink_asset[0]} ({sink_index}) ')

        return source_index,sink_index,args[2:]
    
    def flush_assets_repo(self):
        # remove_dir(self.assets_repo)
        if not self.assets_repo.exists():
            create_dir(self.assets_repo)

        asset_containers = get_files(self.assets_repo)
        for i in range(self.source_index,self.sink_index):
            for container in asset_containers:
                if str(i+1) in container.name:
                    if container.is_dir():
                        remove_dir(container)
                    else:
                        remove_file(container)

    def create_asset_container(self,i):
        asset_index = i+1+self.source_index
        asset_label,repo_type = BASE_ASSET_CHAIN[asset_index]
        if repo_type == 'dir':
            dir_path = self.assets_repo / f'{asset_index}_{asset_label}'
            create_dir(dir_path)

    @timer
    def execute_chain(self):

        self.flush_assets_repo()

        self.log('Executing Chain')

        for i,processor_class in enumerate(self.processor_chain):

            # line break
            print()

            # create asset folder/container
            self.create_asset_container(i)

            processor = processor_class(self.assets_repo)

            result = processor.process_batch()
            if not result.ok:
                self.log('Disrupting Chain',Msg.ERROR)
                break
        
        print()

if __name__=='__main__':
    import os
    os.system('clear')

    import sys
    args = sys.argv
    sd = Audio_Decompositor(args)
    sd.execute_chain()