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
import sets  # noqa: E402
from mathutils import Vector  # noqa: E402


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


def make_frame(shot):
    """Shot coordinates can be local to a set piece: origin 'belfry' (tower floor) or
    {"object": "house03"} (a house root, door at about (0, -1.6, 0)). Returns (to_world, yaw)."""
    o = shot.get("origin")
    if not o:
        return (lambda p: Vector(p)), 0.0
    if o == "belfry":
        off = Vector((0, 0, ook.tower_base_z() + ook.BELFRY_Z))
        return (lambda p: Vector(p) + off), 0.0
    ob = bpy.data.objects[o["object"]]
    bpy.context.view_layer.update()
    M = ob.matrix_world.copy()
    return (lambda p: M @ Vector(p)), ob.matrix_world.to_euler()[2]


def build(shot, bible):
    f0, f1 = 1, shot["frames"]
    env = shot.get("env", "village")
    night = shot.get("light") in ("night", "emergency")
    pivot = None
    stair_path = None
    if env == "village":
        _, pivot = ook.village(bible, night=night, seed=shot.get("seed", 5))
    elif env == "table":
        # insert shots: a wooden surface filling the frame
        ook.box("table", (6, 6, 0.2), (0, 0, -0.1), ook.mat("wood", ook.pal(bible, "wood")))
    elif env == "bakery":
        sets.bakery(bible)
    elif env == "kitchen":
        sets.kitchen(bible)
    elif env == "stairwell":
        stair_path = sets.stairwell(bible)
    elif env == "archive":
        sets.archive(bible)
    ook.lighting(shot.get("light", "day"))
    W, yaw = make_frame(shot)
    for pl in shot.get("point_lights", []):
        ook.point_light(pl["name"], W(pl["at"]), pl["color"], pl.get("energy", 500), pl.get("radius", 0.5))

    cast = list(shot.get("characters", []))
    for k, cr in enumerate(shot.get("crowd", [])):          # generated background villagers
        cid = sets.villager_spec(bible, cr["seed"])
        cast.append({**cr, "id": cid})

    chars = {}
    for c in cast:
        at = list(c["at"])
        snap = env == "village" and not shot.get("origin") and len(at) == 2
        if snap:
            at.append(ook.ground_height(*at))
        pos = Vector(at) if snap else W(at)
        ch = ook.Character(c["id"], bible, pos, math.radians(c.get("facing", 0)) + yaw)
        ch.face(c.get("face", "neutral"), f0)
        chars[c["id"]] = ch
        act = c.get("action", {"type": "idle"})
        a0, a1 = act.get("start", f0), act.get("end", f1)
        t = act["type"]
        if t == "idle":
            ch.idle(a0, a1, act.get("head_pitch", 0.0))
        elif t in ("walk", "run"):
            to = list(act["to"])
            if snap and len(to) == 2:
                to.append(ook.ground_height(*to))
            ch.locomote(a0, a1, pos, Vector(to) if snap else W(to), t)
        elif t == "stairs":                      # follow the spiral stair from step i to step j
            i, j = act.get("steps", (0, len(stair_path) - 1))
            ch.follow(a0, a1, [W(p) for p in stair_path[i:j + 1]], act.get("speed", "run"))
        elif t == "read":
            ch.read(a0, a1, act.get("notebook", True))
        elif t == "look_up":
            ch.look_up(a0, a1)
        elif t == "point":
            ch.point(a0, a1, act.get("side", "r"))
        elif t == "sit":
            ch.sit(a0, a1, act.get("head_pitch", 0.25))
            if act.get("notebook", True):
                nb = ook.notebook_prop(f"{c['id']}_lapbook", parent=ch.hip, loc=(0, -0.62, 0.25))
                nb.rotation_euler = (-1.1, 0, 0)
        elif t == "crawl":
            ch.crawl(a0, a1, pos, W(act["to"]))
        elif t == "reach":
            ch.reach(a0, a1, act.get("height", -1.9))
        elif t == "hug":
            ch.hug(a0, a1)

    for p in shot.get("props", []):
        kind = p["type"]
        if kind == "notebook":
            nb = ook.notebook_prop(p.get("name", "notebook"), loc=W(p["at"]), page_text=p.get("text"))
            nb.rotation_euler = [math.radians(v) for v in p.get("rot", (0, 0, 0))]
            nb.scale = (p.get("scale", 1),) * 3
            if p.get("text_size"):
                t_ob = bpy.data.objects.get(p.get("name", "notebook") + "_txt")
                if t_ob:
                    t_ob.data.size = p["text_size"]
            ob = nb
        elif kind == "note":
            ob = sets.note(p.get("name", "note"), p["text"], W(p["at"]),
                           [math.radians(v) for v in p.get("rot", (90, 0, 0))],
                           p.get("size", (0.7, 0.5)), p.get("text_size", 0.07))
        elif kind == "page":                     # loose sheet lying on the table, text up
            ob = sets.note(p.get("name", "page"), p["text"], W(p["at"]), (0, 0, math.radians(p.get("rot_z", 0))),
                           p.get("size", (1.0, 1.4)), p.get("text_size", 0.12))
            if p.get("torn"):
                dark = ook.mat("tear", (0.10, 0.08, 0.06), 0.9)
                for k in range(7):   # zig-zag rip down the right edge
                    ook.box(f"tear{k}", (0.025, 0.22, 0.02), (0.40 + 0.04 * ((-1) ** k), -0.6 + k * 0.2, 0.012),
                            dark, ob, rot=(0, 0, 0.45 * ((-1) ** k)))
                stain = ook.ico("stain", 0.07, 2, (-0.3, -0.55, 0.009), ook.mat("stain", (0.55, 0.65, 0.85), 0.3), ob)
                stain.scale = (1.3, 1, 0.05)
        elif kind == "comet":
            ob = ook.comet(p.get("at", (30, 80, 55)), p.get("scale", 4), bible)
        elif kind == "candle":
            ob = sets.candle(p.get("name", "candle"), W(p["at"]), energy=p.get("energy", 60))
        elif kind == "hand":                     # a hand entering frame (inserts)
            skin = ook.mat("hand_skin", ook.pal(bible, "skin"), 0.6)
            ob = ook.empty(p.get("name", "hand"), W(p["at"]))
            ook.box(ob.name + "_palm", (0.5, 0.6, 0.12), (0, 0, 0), skin, ob, 0.03)
            ook.box(ob.name + "_sleeve", (0.62, 0.9, 0.5), (0, -0.7, 0), ook.mat("sleeve", p.get("sleeve", (0.1, 0.55, 0.58))), ob, 0.03)
        elif kind == "hoist":
            ob = sets.hoist(bible, W(p["at"]), tuple(p.get("bell_z", (1.2, 7.5))), f0, f1)
        else:
            continue
        if "move_to" in p:                       # simple keyed move: [frame_a, frame_b]
            fa, fb = p.get("move_frames", (f0, f1))
            ob.keyframe_insert("location", frame=fa)
            ob.location = W(p["move_to"])
            ob.keyframe_insert("location", frame=fb)
        if "show" in p:                          # visible only between these frames
            a, b = p["show"]
            for obj in [ob] + list(ob.children_recursive):
                for f, hide in ((f0, a > f0), (a, False), (b + 1, True)):
                    obj.hide_render = hide
                    obj.keyframe_insert("hide_render", frame=f)

    for ev in shot.get("events", []):
        if ev["type"] == "bell_ring" and pivot is not None:
            ook.ring_bell(pivot, ev["frame"], ev.get("swings", 3))
        elif ev["type"] == "shockwave":
            ook.shockwave(ev["frame"], ev.get("until", ev["frame"] + 40),
                          (0, 0, ook.tower_base_z() + 15.6))
        elif ev["type"] == "face":
            chars[ev["char"]].face(ev["face"], ev["frame"])
        elif ev["type"] == "talk":
            chars[ev["char"]].talk(ev["frame"], ev["until"], ev.get("face", "happy"))
        elif ev["type"] == "clock":
            h, m = map(int, ev["time"].split(":"))
            ook.set_clock(h, m, ev.get("frame"))

    ook.atmosphere(shot.get("haze_start", 25.0))
    cam = shot["camera"]
    ook.camera(cam["preset"], f0, f1, W(cam["from"]), W(cam["to"]) if cam.get("to") else None,
               W(cam.get("target", (0, 0, 0))), W(cam["target_to"]) if cam.get("target_to") else None,
               cam.get("lens", 28), cam.get("shake", 0.0), cam.get("fstop"))
    if cam.get("track") in chars:                # aim at a moving character's head
        con = bpy.data.objects["cam_target"].constraints.new("COPY_LOCATION")
        con.target = chars[cam["track"]].neck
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
