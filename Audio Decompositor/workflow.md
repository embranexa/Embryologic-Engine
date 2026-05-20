[setup]


# system dependencies:
sudo apt-get update
sudo apt-get install build-essential libasound2-dev libjack-dev portaudio19-dev

# install magenta library
# https://medium.com/@birenmer/setting-up-magenta-tensorflow-latest-version-on-ubuntu-linux-c369836137e5
git clone https://github.com/magenta/magenta.git
curl https://raw.githubusercontent.com/tensorflow/magenta/main/magenta/tools/magenta-install.sh > /tmp/magenta-install.sh
bash /tmp/magenta-install.sh
conda activate magenta
pip install magenta

# download checkpoint
https://storage.googleapis.com/magentadata/models/onsets_frames_transcription/e-gmd_checkpoint.zip

# run
# https://github.com/magenta/magenta/blob/main/magenta/models/onsets_frames_transcription/README.md
MODEL_DIR=checkpoints/e-gmd_checkpoint

onsets_frames_transcription_transcribe 
  --model_dir="${MODEL_DIR}" \
  --config="drums" \
  <drums_recording1.wav, drums_recording2.wav, ...>

DRUM_WAV=Stem\ Splitter/separated/htdemucs/KITE\ THEORY\ -\ VAMPIRE\ NIGHT\ \[OFFICIAL\ MUSIC\ VIDEO\]\ \[bsfrG6FZ9Ho\]/drums.wav

onsets_frames_transcription_transcribe --model_dir="${MODEL_DIR}" --config="drums" "${DRUM_WAV}"