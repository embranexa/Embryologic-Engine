setup script: https://hise-install-wizard.vercel.app/setup
- couldnt get faust to work; ignore

[phase 6]:
cd ~/HISE
unzip -t tools/SDK/sdk.zip
rm -rf "tools/SDK/ASIOSDK2.3" "tools/SDK/VST3 SDK"
unzip tools/SDK/sdk.zip -d tools/SDK/

[phase 7]:
181: PROJUCER="$HISE_PATH/JUCE/projucer/Projucer"

[phase 7: compile]
201: HISE_BIN="$HISE_PATH/projects/standalone/Builds/LinuxMakefile/build/HISE"

[LAUNCH]:
/home/embryonia/HISE/projects/standalone/Builds/LinuxMakefile/build/HISE

[compiling]:
- ~/Documents/HISE Projects/<project>/Builds/batchCompileLinux.sh
- reaper: ~/Documents/HISE Projects/<project>/Builds/LinuxMakefile/build/
