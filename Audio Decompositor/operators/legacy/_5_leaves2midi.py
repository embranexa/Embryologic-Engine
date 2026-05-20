# emulating Reaper's native JSFX Audio MIDI Drum Trigger plugin

import numpy as np

class DrumTrigger:
    def __init__(
        self,
        sampleRate,
        openThresholdDb=-17,
        closeThresholdDb=-18,
        retriggerMs=30,
        velocityWindowMs=1,
        triggerAlignMs=1,
        midiChannel=10,
        midiNote=69
    ):
        self.sr = sampleRate

        # Convert thresholds (JSFX uses 2^(dB/6))
        self.othresh = 2 ** (openThresholdDb / 6)
        self.cthresh = 2 ** (closeThresholdDb / 6)

        self.retriggerSamples = int((retriggerMs / 1000) * sampleRate)
        self.velWindowSamples = int((velocityWindowMs / 1000) * sampleRate)
        self.alignSamples = int((triggerAlignMs / 1000) * sampleRate)

        self.chan = midiChannel - 1
        self.note = midiNote

        # State
        self.pos = 0
        self.trigwait = self.retriggerSamples
        self.measuring = False
        self.meascnt = 0
        self.maxvel = 0.0
        self.sending = False
        self.sent = False
        self.triggerpos = 0

    def process(self, left, right):
        """
        left, right: numpy arrays (same length)
        returns: list of MIDI events [(sampleOffset, status, data1, data2)]
        """
        events = []

        for i in range(len(left)):
            self.pos += 1
            self.trigwait += 1

            # peak detection (same as JSFX)
            linvel = max(abs(left[i]), abs(right[i]))

            velocity = int(np.clip(self.maxvel * 127, 0, 127))

            # --- Trigger start ---
            if (
                linvel >= self.othresh and
                not self.sent and
                not self.sending and
                not self.measuring and
                self.trigwait >= self.retriggerSamples
            ):
                self.measuring = True
                self.maxvel = linvel
                self.meascnt = 0
                self.triggerpos = self.pos

            # --- Measure peak window ---
            if self.measuring:
                self.meascnt += 1

                if self.meascnt >= self.velWindowSamples:
                    self.measuring = False
                    self.sending = True
                    self.meascnt = 0
                else:
                    self.maxvel = max(self.maxvel, linvel)

            # --- Send note ON ---
            if not self.sent and self.sending:
                self.sent = True
                self.sending = False
                self.trigwait = 0

                sampleOffset = max(0, self.triggerpos - self.alignSamples)

                status = 0x90 | self.chan  # note on
                events.append((sampleOffset, status, self.note, velocity))

            # --- Send note OFF ---
            if (
                linvel <= self.cthresh and
                self.sent and
                self.trigwait >= self.retriggerSamples
            ):
                self.sent = False
                self.trigwait = 0
                self.maxvel = 0

                sampleOffset = max(0, self.triggerpos - self.alignSamples)

                status = 0x80 | self.chan  # note off
                events.append((sampleOffset, status, self.note, 0))

        return events

import soundfile as sf
def load_wav(path):
    
    audio, sr = sf.read(path)

    # mono or stereo handling
    if audio.ndim == 1:
        left = right = audio
    else:
        left = audio[:, 0]
        right = audio[:, 1]

    return left,right,sr

from mido import Message, MidiFile, MidiTrack

def write_midi(events, outputPath, sampleRate, bpm=120, ticksPerBeat=480):
    """
    events: list of (sampleOffset, status, note, velocity)
    sampleRate: audio sample rate (e.g. 44100)
    bpm: tempo
    """

    mid = MidiFile(ticks_per_beat=ticksPerBeat)
    track = MidiTrack()
    mid.tracks.append(track)

    # Convert samples → ticks
    secondsPerBeat = 60.0 / bpm
    samplesPerBeat = sampleRate * secondsPerBeat

    def samples_to_ticks(samples):
        return int((samples / samplesPerBeat) * ticksPerBeat)

    # Sort events by time
    events = sorted(events, key=lambda e: e[0])

    lastTick = 0

    for sampleOffset, status, note, velocity in events:
        tick = samples_to_ticks(sampleOffset)
        delta = tick - lastTick
        lastTick = tick

        msgType = 'note_on' if (status & 0xF0) == 0x90 else 'note_off'
        channel = status & 0x0F

        track.append(Message(
            msgType,
            note=note,
            velocity=velocity,
            channel=channel,
            time=delta
        ))

    mid.save(outputPath)

def process_wav(in_path_wav,out_path_midi):
    print(f'processing: {in_path_wav}')
    return

    left,right,sr = load_wav(in_path_wav)

    trigger = DrumTrigger(sampleRate=sr)

    events = trigger.process(left, right)

    # for e in events:
    #     print(e)
        
    write_midi(events,out_path_midi,sr)

# from ..utils.file_utils import *
from pathlib import Path

# LEAF_TYPES = ['kick','snare']
LEAF_TYPES = ['redoblante','toms']

def main(leaf_containers):
    for leaf_container in leaf_containers:
        leaf_container = Path(leaf_container)

        for leaf_type in LEAF_TYPES:
        
            in_path_wav = leaf_container / f'{leaf_type}.wav'
            out_path_midi = leaf_container / f'{leaf_type}.mid'

            process_wav(in_path_wav,out_path_midi)

if __name__=='__main__':
    import sys
    leaf_containers = sys.argv[1:]

    main(leaf_containers)