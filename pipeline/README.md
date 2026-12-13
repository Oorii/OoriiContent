# OoriiContent production pipeline (phase 1: proof of concept)

Code-first low-poly pipeline: every character, set, light and camera move is built by
script from one continuity file, so episode 40 looks like episode 1.

```
continuity/pilot_bible.json   characters, palette, locations, props (single source of truth)
shots/pilot_poc.json          shot list: env, light, characters + actions, events, camera preset
blender/ook.py                toolkit: Character, village, tower, lighting + camera presets
blender/render_shot.py        builds one shot from the shot list and renders it (headless)
post/subtitles.py             ElevenLabs timing JSON -> word-by-word yellow captions (.ass)
post/assemble.sh              PNG sequences + narration + music + SFX + captions -> 1080x1920 MP4
post/synth_sfx.py             placeholder bell/whoosh/rustle/hit/pad wavs (no credits, swap for licensed SFX)
assets/fonts/                 Montserrat Black (SIL OFL) used for captions
```

## Run it (Windows, Blender 4.2 LTS or newer)

```powershell
cd OoriiContent
# preview still, fast
& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" -b -P pipeline\blender\render_shot.py -- --spec pipeline\shots\pilot_poc.json --shot S01 --still 60 --scale 50
# full shot, EEVEE, 1080x1920 PNG sequence + a .blend for hand fixes
& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" -b -P pipeline\blender\render_shot.py -- --spec pipeline\shots\pilot_poc.json --shot S01
```

Output lands in `renders/EP01/<shot>/`. Open the saved `.blend` to tweak by hand;
anything you fix by hand more than twice belongs in `ook.py`.

Assembly (Git Bash or WSL, needs ffmpeg on PATH):

```bash
# edit.txt in the renders dir lists shot IDs in order (optional trim seconds after each)
# audio dir: narration.mp3 + timing.json (optional), music.wav (optional), sfx.txt lines "<sec> <file> [gain_db]"
GRADE=1 EMPHASIS="never,bell,forgets" pipeline/post/assemble.sh renders/EP01 audio/EP01 out/EP01.mp4
# FPS_IN=15 if you rendered every 2nd frame (render_shot.py --step 2); frames are interpolated to 30
```

## Status

- Tested headless with the `bpy` 5.0.1 module (Cycles CPU, 10 samples, 50% scale, every 2nd frame): S01, S02, S12, S13 render and assemble into a 13 s test clip.
- Look pass 2 done: gradient sky, distance haze, patchwork fields, timbered houses, round trees, snow mountains, fresnel pulse dome, eye glints, DOF.
- EEVEE path is written but untested on a GPU; on the real machine EEVEE should cut render time by 20-50x.
- Next: real narration (ElevenLabs, paid plan before publishing), licensed music/SFX, the remaining 50+ shots.
