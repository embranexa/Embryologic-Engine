from utils.subprocess_utils import *
from utils.loggable import *
from utils.file_utils import *
from utils.decorators import *
from utils.common import Processor

import json

# pip install yt-dlp
class All2Cache(Processor):
    def __init__(self,assets_repo,surrogate):
        super().__init__(assets_repo,surrogate)
        
        self.source_repo = self.assets_repo / '3_audio'

    def cache_song(self,song):

        # 1. make dir
        sink_dir = Path('assets_cache') / song
        create_dir(sink_dir)

        # 2. transfer audio file
        source = self.assets_repo / '3_audio' / f'{song}.wav'
        sink = sink_dir / 'bake.wav'
        move_file(source,sink)

        # 3. transfer stems
        stem_dir = sink_dir / 'stems'
        create_dir(stem_dir)
        # for stem in ['drums','no_drums']:
        for stem in ['drums','vocals','bass','other']:
            source = self.assets_repo / '4_stems' / song / f'{stem}.wav'
            sink = stem_dir / f'{stem}.wav'
            move_file(source,sink)

        # 4. transfer leaves
        leaf_dir = sink_dir / 'leaves'
        create_dir(leaf_dir)
        for leaf in ['platillos','redoblante','toms','bombo']:
            source = self.assets_repo / '4_stems' / song / f'{leaf}.wav'
            sink = leaf_dir / f'{leaf}.wav'
            move_file(source,sink)

        # 5. transfer midi
        midi_dir = sink_dir / 'midi'
        create_dir(midi_dir)
        source = self.assets_repo / '4_stems' / song / 'tempo.midi'
        sink = midi_dir / 'tempo.midi'
        move_file(source,sink)

        # 6. transfer metadata
        original_name,(url,title) = [(k,v.values()) for k,v in self.urls_json.items() if v['title'] == song][0]
        metadata = {
            'original_name':original_name,
            'url':url,
        }
        metadata |= self.tempos_json[song]
        sink = sink_dir / 'metadata.json'
        json.dump(metadata,open(sink,'w'))

    def all2cache(self,audio_files: list[str]):
        for f in audio_files:
            song_name = f.stem
            self.cache_song(song_name)

        # 7. clean assets repo
        remove_dir(self.assets_repo / '3_audio')
        remove_dir(self.assets_repo / '4_stems')
        os.remove(self.assets_repo / '2_urls.json')
        os.remove(self.assets_repo / '6_tempos.json')

    @catch_errors
    @timer
    def process_batch(self):
        audio_files = get_files(self.source_repo)

        num_assets_processed = len(audio_files)

        if not num_assets_processed:
            raise Exception('No audio files found')

        self.log(f'Caching {num_assets_processed} Song(s)',Msg.ACTING)

        self.urls_json = json.load(open(self.assets_repo / '2_urls.json','r'))
        self.tempos_json = json.load(open(self.assets_repo / '6_tempos.json','r'))

        self.all2cache(audio_files)

        return num_assets_processed