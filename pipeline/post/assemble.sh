#!/usr/bin/env bash
# Assemble a finished 9:16 Reel from rendered shot sequences + narration + music + SFX + captions.
#
#   pipeline/post/assemble.sh RENDERS_DIR AUDIO_DIR OUT.mp4
#
# RENDERS_DIR/edit.txt   shot IDs in cut order, one per line (optional 2nd column: seconds to trim from the end,
#                        negative = hold the last frame that much longer,
#                        optional 3rd column 'fb' = flashback grade: desaturated, slightly blue)
# RENDERS_DIR/<SHOT>/<SHOT>_####.png   frames from render_shot.py (any numbering; --step 2 renders are fine)
# AUDIO_DIR/timing.json  word timings (ElevenLabs with-timestamps JSON or [{word,start,end}]) -> captions
# AUDIO_DIR/narration.(mp3|wav)  optional; music.(mp3|wav) optional (ducked under narration)
# AUDIO_DIR/sfx.txt      optional: "<seconds> <file> [gain_db]" per line
#
# Env: FPS_IN=30 (use 15 for --step 2 renders; frames are motion-interpolated back to 30)
#      GRADE=1 (saturation, soft bloom, vignette), EMPHASIS="never,bell" (red caption words)
set -euo pipefail
R=${1:?renders dir}; A=${2:?audio dir}; OUT=${3:?output mp4}
FPS=30; FPS_IN=${FPS_IN:-30}; GRADE=${GRADE:-1}; EMPHASIS=${EMPHASIS:-}
HERE=$(cd "$(dirname "$0")" && pwd)
FONTS="$HERE/../assets/fonts"
TMP=$(mktemp -d)

INTERP=""
[ "$FPS_IN" != "$FPS" ] && INTERP="minterpolate=fps=$FPS:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1,"
LOOK=""
[ "$GRADE" = "1" ] && LOOK="eq=saturation=1.12:contrast=1.04,format=gbrp,split[a][b];[b]curves=all='0/0 0.6/0 1/1',gblur=sigma=18[gl];[a][gl]blend=all_mode=screen:all_opacity=0.35,vignette=angle=PI/5,format=yuv420p,"

# 1. picture: each shot -> 1080x1920 30 fps intermediate, then concat
: > "$TMP/list.txt"
EDIT=${EDIT:-$R/edit.txt}
while read -r SHOT TRIM TAG; do
  [ -z "${SHOT:-}" ] && continue
  FB=""
  [ "${TAG:-}" = "fb" ] && FB="eq=saturation=0.45:brightness=-0.02,colorbalance=bs=0.08:bm=0.04:bh=0.02,"
  # hold the last frame so every shot lasts exactly (images / FPS_IN): interpolation otherwise eats
  # a few frames per shot and captions drift by seconds over a full episode
  # a negative TRIM holds the last frame that many extra seconds (place_vo.py uses it so a line can finish)
  N=$(ls "$R/$SHOT/${SHOT}"_*.png | wc -l)
  HOLD=$(python3 -c "t=float('${TRIM:-0}' or 0); print(max(0.0,-t))")
  ffmpeg -nostdin -v error -y -framerate "$FPS_IN" -pattern_type glob -i "$R/$SHOT/${SHOT}_*.png" \
    -vf "scale=1080:1920:flags=lanczos,${INTERP}${LOOK}${FB}tpad=stop_mode=clone:stop_duration=$(python3 -c "print(0.5+$HOLD)"),format=yuv420p" -r $FPS \
    -t "$(python3 -c "print($N/$FPS_IN+$HOLD)")" \
    -c:v libx264 -crf 14 -preset medium "$TMP/$SHOT.mp4"
  if [ -n "${TRIM:-}" ] && python3 -c "import sys; sys.exit(0 if float('$TRIM')>0 else 1)"; then
    D=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$TMP/$SHOT.mp4")
    ffmpeg -nostdin -v error -y -i "$TMP/$SHOT.mp4" -t "$(python3 -c "print($D-$TRIM)")" -c copy "$TMP/${SHOT}_t.mp4"
    mv "$TMP/${SHOT}_t.mp4" "$TMP/$SHOT.mp4"
  fi
  echo "file '$TMP/$SHOT.mp4'" >> "$TMP/list.txt"
done < "$EDIT"
ffmpeg -nostdin -v error -y -f concat -safe 0 -i "$TMP/list.txt" -c copy "$TMP/picture.mp4"
DUR=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$TMP/picture.mp4")

# 2. captions
python3 "$HERE/subtitles.py" "$A/timing.json" "$TMP/captions.ass" --emphasis "$EMPHASIS"

# 3. audio: silence bed for the full length, narration on top, music ducked, SFX at absolute times
INPUTS=(-f lavfi -t "$DUR" -i "anullsrc=r=48000:cl=stereo")
FILT=""; MIX="[1:a]"; COUNT=1; n=2
NAR=$(ls "$A"/narration.* 2>/dev/null | head -1 || true)
MUS=$(ls "$A"/music.* 2>/dev/null | head -1 || true)
if [ -n "$NAR" ]; then
  INPUTS+=(-i "$NAR"); FILT+="[$n:a]aformat=channel_layouts=stereo,asplit=2[nar][narsc];"; MIX+="[nar]"; COUNT=$((COUNT+1)); n=$((n+1))
fi
if [ -n "$MUS" ]; then
  INPUTS+=(-i "$MUS")
  if [ -n "$NAR" ]; then
    FILT+="[$n:a]aformat=channel_layouts=stereo,volume=0.5[mus];[mus][narsc]sidechaincompress=threshold=0.05:ratio=8:attack=20:release=300[duck];"
  else
    FILT+="[$n:a]aformat=channel_layouts=stereo,volume=0.5[duck];"
  fi
  MIX+="[duck]"; COUNT=$((COUNT+1)); n=$((n+1))
elif [ -n "$NAR" ]; then
  FILT+="[narsc]anullsink;"
fi
if [ -f "$A/sfx.txt" ]; then
  while read -r T F G; do
    [ -z "${T:-}" ] && continue
    INPUTS+=(-i "$A/$F"); MS=$(python3 -c "print(int(float('$T')*1000))")
    FILT+="[$n:a]aformat=channel_layouts=stereo,volume=${G:-0}dB,adelay=${MS}|${MS}[s$n];"
    MIX+="[s$n]"; COUNT=$((COUNT+1)); n=$((n+1))
  done < "$A/sfx.txt"
fi
FILT+="${MIX}amix=inputs=${COUNT}:normalize=0:duration=first,loudnorm=I=-14:TP=-1.5:LRA=11[aout]"

ffmpeg -nostdin -v error -y -i "$TMP/picture.mp4" "${INPUTS[@]}" \
  -filter_complex "[0:v]subtitles=$TMP/captions.ass:fontsdir=$FONTS[v];$FILT" \
  -map "[v]" -map "[aout]" \
  -c:v libx264 -crf 17 -preset slow -profile:v high -pix_fmt yuv420p -r $FPS \
  -c:a aac -b:a 192k -ar 48000 -movflags +faststart -t "$DUR" "$OUT"
echo "done -> $OUT ($DUR s)"
rm -rf "$TMP"
