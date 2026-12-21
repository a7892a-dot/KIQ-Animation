#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
: "${RIGBY_SRC:?Set RIGBY_SRC to the pinned v0.6.2 checkout with the CPU Chromium patch}"
kiq_python=${KIQ_PYTHON:-python3}
kiq_scratch=${KIQ_RENDER_DIR:-$PWD/render-work}
mkdir -p -- "$kiq_scratch"
kiq_frames=$(mktemp -d "$kiq_scratch/frames.XXXXXX")
kiq_gallery=$(mktemp -d "$kiq_scratch/gallery.XXXXXX")
kiq_measure=../rigby-gym-run/measure.py
export RIGBY_SOFTWARE_CHROMIUM=1

"$kiq_python" "$kiq_measure" render-metrics.json rigby-render.log node "$RIGBY_SRC/bin/rigby.js" \
    render kiq-gym-run-v2.rigby --animation gym-run-v2 --engine chromium --allow-software \
    --out "$kiq_frames/frame.png" --format png --width 1080 --height 1920 --fps 30 --start 0 --end 149
rg -i 'swiftshader' rigby-render.log >/dev/null
shopt -s nullglob
kiq_files=("$kiq_frames"/frame_*.png)
[[ ${#kiq_files[@]} -eq 150 ]]

"$kiq_python" "$kiq_measure" encode-metrics.json ffmpeg-encode.log ffmpeg -nostdin -n -hide_banner \
    -framerate 30 -start_number 0 -i "$kiq_frames/frame_%04d.png" -i soundtrack.wav \
    -c:v libx264 -preset medium -crf 17 -threads 4 -pix_fmt yuv420p -profile:v high -level 4.0 \
    -c:a aac -b:a 192k -t 5 -movflags +faststart kiq-gym-run-v2.mp4

ffprobe -v error -count_frames -show_entries \
    stream=codec_name,codec_type,width,height,avg_frame_rate,duration,nb_read_frames,sample_rate,channels:format=duration,size \
    -of json kiq-gym-run-v2.mp4 > mp4-probe.json
ffmpeg -v error -xerror -i kiq-gym-run-v2.mp4 -f null -

node "$RIGBY_SRC/bin/rigby.js" render kiq-gym-run-v2.rigby --animation expression-library \
    --engine chromium --allow-software --out "$kiq_gallery/face.png" --format png --fps 2 --start 0 --end 11
"$kiq_python" review.py "$kiq_gallery"
