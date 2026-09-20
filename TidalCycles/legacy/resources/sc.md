SuperDirt.start;

[LOG-OSC]
s.dumpOSC(0);

[SAMPLES]
~dirt.soundLibrary.bufferEvents.keys.asArray.sort.postln;
~dirt.postSampleInfo;

[MIDI]

MIDIClient.init;
~midiOut = MIDIOut.newByName("Midi Through", "Midi Through Port-0"); 
~dirt.soundLibrary.addMIDI(\mydevice, ~midiOut);
~midiOut.latency = 0;