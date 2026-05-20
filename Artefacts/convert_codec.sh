#!/usr/bin/env bash
#
# Convert all MP4/MOV files in a directory to DaVinci Resolve–compatible formats.
# - HEVC (Main10 / Dolby Vision): -> DNxHR HQX (10-bit)
# - H.264 or DNxHR: -> CineForm (if available), else DNxHR HQ
# Automatically organizes files into *_source and *_cineform or *_dnxhr folders.

set -e  # Exit on any error

echo "🎬 DaVinci Resolve Adaptive Conversion Script"
echo

# Prompt for target directory
read -rp "Enter path to directory containing videos: " srcDir
srcDir=$(realpath "$srcDir")
if [ ! -d "$srcDir" ]; then
    echo "❌ Directory not found: $srcDir"
    exit 1
fi

# Detect CineForm support
if ffmpeg -hide_banner -encoders 2>/dev/null | grep -q "\bcfhd\b"; then
    cineformAvailable=true
else
    cineformAvailable=false
fi

# Determine output folders dynamically
sourceFolderName=$(basename "$srcDir")
outDirHQX="${srcDir}/${sourceFolderName}_dnxhr"
outDirCF="${srcDir}/${sourceFolderName}"
outDirSource="${srcDir}/${sourceFolderName}_source"
mkdir -p "$outDirHQX" "$outDirCF" "$outDirSource"

# Gather list of input files
shopt -s nullglob
files=("$srcDir"/*.{mp4,MP4,mov,MOV})
total=${#files[@]}
if (( total == 0 )); then
    echo "⚠️  No video files found in: $srcDir"
    exit 0
fi

echo "Processing $total files in: $srcDir"
echo

# Progress bar setup
progress() {
    local n=$1 total=$2
    local width=30
    local filled=$(( width * n / total ))
    printf "\r[%-${width}s] %d/%d" $(printf "#%.0s" $(seq 1 $filled)) "$n" "$total"
}

# Process files
count=0
for f in "${files[@]}"; do
    count=$((count + 1))

    base=$(basename "${f%.*}")
    echo -ne "\n➡️ [$count/$total] Processing: $base"

    # Always convert to CineForm
    outFile="$outDirCF/${base}.mov"
    if ffmpeg -hide_banner -loglevel error -i "$f" \
        -map 0:v:0 -map 0:a:0 \
        -c:v cfhd -pix_fmt yuv422p10le -q:v 3 \
        -c:a pcm_s16le \
        "$outFile"; then
        echo -e " ✅  → CineForm"
        mv "$f" "$outDirSource/"
    else
        echo -e " ❌ Failed to convert $base — skipping"
    fi

    progress "$count" "$total"
done



echo -e "\n\n✨ All conversions complete!"
echo "🗂️  Originals moved to: $outDirSource"
echo "🎞️  Converted files saved to: $outDirCF and/or $outDirHQX"

