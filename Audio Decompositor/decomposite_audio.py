from utils.loggable import *
from utils.decorators import *
from utils.file_utils import *

from processors._0_playlist2songs import Playlist2Songs
from processors._1_songs2urls import Songs2URLs
from processors._2_urls2audio import URLs2Audio
from processors._3_audio2stems import Audio2Stems
from processors._4_stems2leaves import Stems2Leaves
from processors._5_leaves2tempo import Leaves2Tempos
from processors._6_tempos2midi import Tempos2MIDI
from processors._7_all2cache import All2Cache

BASE_ASSET_CHAIN = [
    ('playlist','txt'),
    ('song','txt'),
    ('url','json'),
    ('audio','dir'),
    ('stems','dir'),
    ('leaves','dir'),
    ('tempos','json'),
    ('midi','dir'),
    ('cache',None),
]

BASE_PROCESSOR_CHAIN = [
    Playlist2Songs,
    Songs2URLs,
    URLs2Audio,
    Audio2Stems,
    Stems2Leaves,
    Leaves2Tempos,
    Tempos2MIDI,
    All2Cache,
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
        self.log(f'Configuring Chain: {source_asset[0].title()} ({source_index}) -> {sink_asset[0].title()} ({sink_index})',Msg.ACTING)

        return source_index,sink_index,args[2:]
    
    def flush_assets_repo(self):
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
    def execute_chain(self,surrogate=False):

        self.flush_assets_repo()

        self.log(f'Executing Chain. Surrogate Mode = {surrogate}',Msg.ACTING)

        for i,processor_class in enumerate(self.processor_chain):

            # line break
            print()

            # create asset folder/container
            self.create_asset_container(i)

            processor = processor_class(self.assets_repo,surrogate)

            result,num_assets_processed = processor.process_batch()
            if not result.ok:
                self.log('Disrupting Chain',Msg.ERROR)
                break
        
        print()

        return num_assets_processed

if __name__=='__main__':
    import os

    if os.name == 'nt':
        os.system('cls')
        # print('Running on Windows')
        surrogate = True
    else:
        if not is_run_plugin():
            os.system('clear')
        # print('Running on Linux')
        surrogate = False

    import sys
    args = sys.argv
    sd = Audio_Decompositor(args)
    sd.execute_chain(surrogate)