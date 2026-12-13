#!/usr/bin/env bash
# Assemble a finished 9:16 Reel from rendered shot sequences + narration + music + SFX.
#
#   pipeline/post/assemble.sh renders/EP01 audio/EP01 out/EP01.mp4
#
# Expects:
#   renders/EP01/edit.txt     one line per shot in cut order:  S01 1 105   (shot, first frame, last frame)
#   renders/EP01/Sxx/Sxx_0001.png ...   PNG sequences from render_shot.py
#   audio/EP01/narration.mp3  ElevenLabs narration
#   audio/EP01/timing.json    ElevenLabs with-timestamps JSON (for captions)
#   audio/EP01/music.mp3      optional bed (ducked under narration)
#   audio/EP01/sfx.txt        optional: "<seconds> <file>" per line, e.g. "3.0 bell.mp3"
set -euo pipefail
R=${1:?renders dir}; A=${2:?audio dir}; OUT=${3:?output mp4}
FPS=30
TMP=$(mktemp -d)
HERE=$(cd "$(dirname "$0")" && pwd)

# 1. each shot -> ProRes-quality intermediate, then concat in edit order
: > "$TMP/list.txt"
while read -r SHOT F0 F1; do
  [ -z "${SHOT:-}" ] && continue
  N=$((F1 - F0 + 1))
  ffmpeg -nostdin -v error -y -framerate $FPS -start_number "$F0" -i "$R/$SHOT/${SHOT}_%04d.png" \
    -frames:v "$N" -vf "scale=1080:1920:flags=lanczos,format=yuv420p" -c:v libx264 -crf 14 -preset slow \
    "$TMP/$SHOT.mp4"
  echo "file '$TMP/$SHOT.mp4'" >> "$TMP/list.txt"
done < "$R/edit.txt"
ffmpeg -v error -y -f concat -safe 0 -i "$TMP/list.txt" -c copy "$TMP/picture.mp4"

# 2. captions
python3 "$HERE/subtitles.py" "$A/timing.json" "$TMP/captions.ass"

# 3. audio: narration on top, music ducked under it (sidechain), SFX at absolute times
INPUTS=(-i "$A/narration.mp3")
FILT="[1:a]aformat=channel_layouts=stereo,asplit=2[nar][narsc];"
MIX="[nar]"; COUNT=1; n=2
if [ -f "$A/music.mp3" ]; then
  INPUTS+=(-i "$A/music.mp3")
  FILT+="[$n:a]aformat=channel_layouts=stereo,volume=0.35[mus];[mus][narsc]sidechaincompress=threshold=0.05:ratio=8:attack=20:release=300[duck];"
  MIX+="[duck]"; COUNT=$((COUNT+1)); n=$((n+1))
else
  FILT+="[narsc]anullsink;"
fi
if [ -f "$A/sfx.txt" ]; then
  while read -r T F; do
    [ -z "${T:-}" ] && continue
    INPUTS+=(-i "$A/$F"); MS=$(python3 -c "print(int(float('$T')*1000))")
    FILT+="[$n:a]aformat=channel_layouts=stereo,adelay=${MS}|${MS}[s$n];"
    MIX+="[s$n]"; COUNT=$((COUNT+1)); n=$((n+1))
  done < "$A/sfx.txt"
fi
FILT+="${MIX}amix=inputs=${COUNT}:normalize=0:duration=first,loudnorm=I=-14:TP=-1.5:LRA=11[aout]"

ffmpeg -v error -y -i "$TMP/picture.mp4" "${INPUTS[@]}" -filter_complex "$FILT" \
  -map 0:v -map "[aout]" -vf "subtitles=$TMP/captions.ass" \
  -c:v libx264 -crf 17 -preset slow -profile:v high -pix_fmt yuv420p -r $FPS \
  -c:a aac -b:a 192k -movflags +faststart -shortest "$OUT"
echo "done -> $OUT"
rm -rf "$TMP"
