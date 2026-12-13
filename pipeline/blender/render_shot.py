"""Assemble and render one shot from a JSON shot list.

Usage (Blender 4.2+ / 5.x, headless):
  blender -b -P pipeline/blender/render_shot.py -- --spec pipeline/shots/pilot_poc.json --shot S01
  blender -b -P pipeline/blender/render_shot.py -- --spec pipeline/shots/pilot_poc.json --shot S01 --still 45 --engine cycles --scale 50

Or with the pip module (pip install bpy, Python 3.11):
  python render_shot.py --spec ... --shot S01 --still 45

Outputs to renders/<episode>/<shot>/ : a PNG sequence (or one still) and the .blend for hand fixes.
"""
import argparse
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import bpy  # noqa: E402

import ook  # noqa: E402


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--shot", required=True)
    ap.add_argument("--engine", default="eevee", choices=["eevee", "cycles"])
    ap.add_argument("--still", type=int, help="render only this frame (relative to shot start)")
    ap.add_argument("--scale", type=int, default=100, help="resolution percentage for previews")
    ap.add_argument("--samples", type=int)
    ap.add_argument("--range", type=int, nargs=2, metavar=("FIRST", "LAST"), help="render only these frames")
    ap.add_argument("--step", type=int, default=1, help="render every Nth frame (previews)")
    ap.add_argument("--out", default="renders")
    return ap.parse_args(argv)


def build(shot, bible):
    f0, f1 = 1, shot["frames"]
    env = shot.get("env", "village")
    night = shot.get("light") in ("night", "emergency")
    pivot = None
    if env == "village":
        _, pivot = ook.village(bible, night=night, seed=shot.get("seed", 5))
    elif env == "table":
        # insert shots: a wooden surface filling the frame
        ook.box("table", (6, 6, 0.2), (0, 0, -0.1), ook.mat("wood", ook.pal(bible, "wood")))
    ook.lighting(shot.get("light", "day"))
    for pl in shot.get("point_lights", []):
        ook.point_light(pl["name"], pl["at"], pl["color"], pl.get("energy", 500))

    chars = {}
    for c in shot.get("characters", []):
        at = list(c["at"])
        if env == "village" and len(at) == 2:
            at.append(ook.ground_height(*at))
        ch = ook.Character(c["id"], bible, at, math.radians(c.get("facing", 0)))
        ch.face(c.get("face", "neutral"), f0)
        chars[c["id"]] = ch
        act = c.get("action", {"type": "idle"})
        a0, a1 = act.get("start", f0), act.get("end", f1)
        t = act["type"]
        if t == "idle":
            ch.idle(a0, a1, act.get("head_pitch", 0.0))
        elif t in ("walk", "run"):
            to = list(act["to"])
            if env == "village" and len(to) == 2:
                to.append(ook.ground_height(*to))
            ch.locomote(a0, a1, at, to, t)
        elif t == "read":
            ch.read(a0, a1)
        elif t == "look_up":
            ch.look_up(a0, a1)
        elif t == "point":
            ch.point(a0, a1, act.get("side", "r"))

    for p in shot.get("props", []):
        if p["type"] == "notebook":
            nb = ook.notebook_prop(p.get("name", "notebook"), loc=p["at"], page_text=p.get("text"))
            nb.rotation_euler = [math.radians(v) for v in p.get("rot", (0, 0, 0))]
            nb.scale = (p.get("scale", 1),) * 3
        elif p["type"] == "comet":
            ook.comet(p.get("at", (30, 80, 55)), p.get("scale", 4), bible)

    for ev in shot.get("events", []):
        if ev["type"] == "bell_ring" and pivot is not None:
            ook.ring_bell(pivot, ev["frame"], ev.get("swings", 3))
        elif ev["type"] == "shockwave":
            ook.shockwave(ev["frame"], ev.get("until", ev["frame"] + 40))
        elif ev["type"] == "face":
            chars[ev["char"]].face(ev["face"], ev["frame"])

    ook.atmosphere(shot.get("haze_start", 25.0))
    cam = shot["camera"]
    ook.camera(cam["preset"], f0, f1, cam["from"], cam.get("to"), cam.get("target", (0, 0, 0)),
               cam.get("target_to"), cam.get("lens", 28), cam.get("shake", 0.0), cam.get("fstop"))
    return f0, f1


def main():
    args = parse_args()
    spec = ook.load_bible(args.spec)
    bible_path = os.path.normpath(os.path.join(os.path.dirname(args.spec), spec["bible"]))
    bible = ook.load_bible(bible_path)
    shot = next(s for s in spec["shots"] if s["id"] == args.shot)

    ook.reset_scene()
    f0, f1 = build(shot, bible)
    scn = ook.configure_render(args.engine, frames=(f0, f1), samples=args.samples)
    scn.render.resolution_percentage = args.scale

    out_dir = os.path.abspath(os.path.join(args.out, spec["episode"], shot["id"]))
    os.makedirs(out_dir, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_dir, f"{shot['id']}.blend"))
    scn.render.image_settings.file_format = "PNG"
    if args.still is not None:
        scn.frame_set(f0 + args.still)
        scn.render.filepath = os.path.join(out_dir, f"{shot['id']}_still_{args.still:04d}.png")
        bpy.ops.render.render(write_still=True)
    else:
        if args.range:
            scn.frame_start, scn.frame_end = args.range
        scn.frame_step = args.step
        scn.render.filepath = os.path.join(out_dir, f"{shot['id']}_")
        bpy.ops.render.render(animation=True)
    print("OOK_DONE", out_dir)


if __name__ == "__main__":
    main()
