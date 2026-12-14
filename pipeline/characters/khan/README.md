# Khan (modern-day Genghis Khan) – PS2-style low-poly character

- `build_khan.py` builds the ~1.3k-triangle character procedurally (Blender 4.2+/5.x or `pip install bpy`),
  exports `khan_ps2.glb` + `khan_ps2.blend`, and renders 3/4, front, side, back and face views.
  `python build_khan.py all OUTDIR`
- `ps2post.py raw_*.png` applies the PS2 look: muted colour, 5-bit ordered dithering, 3x nearest upscale, slight blur.
- Height is 1.90 m, feet at z=0, facing -Y, A-pose. Textures are tiny procedural images with Closest filtering
  (Mongolian hammer-pattern trim on collar, cuffs, hem; ulzii-knot buckle; painted face).
