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
pipeline/post/assemble.sh renders/EP01 audio/EP01 out/EP01.mp4
```

## Status

- Tested headless with the `bpy` 5.0.1 module (Cycles CPU, low samples): S01, S07 and S08 build and render.
- EEVEE path is written but not yet tested on a GPU; that is the next proof-of-concept step on the real machine.
- `assemble.sh` tested end to end with synthetic audio: concat, sidechain ducking, SFX placement, captions, loudness to -14 LUFS.
- The look is deliberately plain in this pass. Next: volumetric fog, displaced terrain, saturated grade, cloud-blob foliage density.
