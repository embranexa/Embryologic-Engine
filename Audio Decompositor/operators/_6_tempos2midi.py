# Generate a MIDI file with note pulses at each beat frame extracted from an audio file

import mido

MIDI_BPM = 120

def secondsToTicks(seconds, ticksPerBeat, tempo):
    return int(
        mido.second2tick(
            seconds,
            ticks_per_beat=ticksPerBeat,
            tempo=tempo
        )
    )

def tempo2midi(tempoFeatures):

    beatTimes = tempoFeatures['beat_times']

    midiFile = mido.MidiFile()
    track = mido.MidiTrack()
    midiFile.tracks.append(track)

    ticksPerBeat = midiFile.ticks_per_beat

    tempo = mido.bpm2tempo(MIDI_BPM)

    track.append(
        mido.MetaMessage(
            'set_tempo',
            tempo=tempo,
            time=0
        )
    )

    note = 60
    velocity = 100
    channel = 0

    noteLengthSeconds = 0.03

    previousTick = 0

    for beatTime in beatTimes:

        absoluteTick = secondsToTicks(
            beatTime,
            ticksPerBeat,
            tempo
        )

        deltaTick = absoluteTick - previousTick

        noteOn = mido.Message(
            'note_on',
            note=note,
            velocity=velocity,
            time=deltaTick,
            channel=channel
        )

        track.append(noteOn)

        noteOffTick = secondsToTicks(
            noteLengthSeconds,
            ticksPerBeat,
            tempo
        )

        noteOff = mido.Message(
            'note_off',
            note=note,
            velocity=0,
            time=noteOffTick,
            channel=channel
        )

        track.append(noteOff)

        previousTick = absoluteTick + noteOffTick

    return midiFile

from pathlib import Path
ASSETS_REPO = Path('assets')
SOURCE_REPO = ASSETS_REPO / '6_tempos.json'
SINK_REPO = ASSETS_REPO / '4_stems'

import json
def main():
    tempos_data = json.load(open(SOURCE_REPO))
    for song_name,tempo_features in tempos_data.items():
        tempo_midi = tempo2midi(tempo_features)
        out_path = SINK_REPO / song_name / 'tempo.midi'
        tempo_midi.save(out_path)

if __name__=='__main__':
    # import sys
    # leaf_containers = sys.argv[1:]

    main()