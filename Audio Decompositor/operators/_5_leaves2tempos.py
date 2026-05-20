# Extract BPM and phase from an audio file using librosa
# import librosa

def extract_tempo_features_librosa(audio_file):


    # y, sr = librosa.load(audio_file)
    y, sr = librosa.load(audio_file,mono=True)

    # tempo, beat_frames = librosa.beat.beat_track(y=y, sr=sr)
    tempo, beat_frames = librosa.beat.beat_track(y=y, 
                                                 sr=int(sr/2),
                                                 hop_length=2**10)

    beat_times = librosa.frames_to_time(beat_frames, sr=sr)

    return {
        'tempo':float(tempo[0]),
        'beat_times':beat_times.tolist()
    }

from essentia.standard import *

def extract_tempo_features_essentia(audio_file):

    audio = MonoLoader(filename=audio_file)()

    rhythmExtractor = RhythmExtractor2013(
        method='multifeature'
    )

    bpm, beatTimes, confidence, _, _ = rhythmExtractor(audio)

    return {
        'tempo': float(bpm),
        'beat_times': beatTimes.tolist()
    }

from pathlib import Path

def main(bombo_leaves):
    songs2urls = {Path(path).parts[-2]:extract_tempo_features_essentia(path) for path in bombo_leaves}

    import json
    json.dump(songs2urls,open('assets/6_tempos.json','w'))

if __name__=='__main__':
    import sys
    bombo_leaves = sys.argv[1:]

    main(bombo_leaves)