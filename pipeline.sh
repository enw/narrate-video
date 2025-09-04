#!/bin/sh

# add voiceover
poetry run python narrate_video.py --video choicemapper-2025-09-04_1080p.mp4 --script choicemapper_2025-09-04.txt --out choicemapper_shimmer_2025-09-04.mp4 --voice shimmer  && open choicemapper_shimmer_2025-09-04.mp4

# add background music
ffmpeg -y -i choicemapper_shimmer_2025-09-04.mp4 -i background.mp3 \
-filter_complex "[1:a]volume=0.2[a1];[0:a][a1]amix=inputs=2:duration=first:dropout_transition=2[a]" \
-map 0:v -map "[a]" -c:v copy -c:a aac output.mp4

open output.mp4


