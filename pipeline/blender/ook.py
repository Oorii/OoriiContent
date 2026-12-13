"""ook.py - Oorii toolkit: reusable low-poly building blocks for Blender 4.2+ / 5.x.

Everything here is built from code (no external assets), so every shot of every
episode gets identical characters, palette and lighting. Import from a shot
script that Blender runs headless:

    blender -b -P pipeline/blender/render_shot.py -- --spec pipeline/shots/pilot_poc.json --shot S01

Design rules
- Characters come only from continuity/<bible>.json (look) + an expression name.
- Animation is keyframed procedurally (walk, run, read, look_up, point, idle),
  so there is no rig to break and no AI morphing.
- Lighting and camera moves are presets, chosen per shot by name.
"""
import json
import math
import os
import random

import bmesh
import bpy
from mathutils import Euler, Vector

FPS = 30
_MATS = {}


# ---------------------------------------------------------------- scene setup
def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _MATS.clear()
    scn = bpy.context.scene
    scn.render.fps = FPS
    return scn


def eevee_engine_id():
    items = bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items.keys()
    for name in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        if name in items:
            return name
    return "CYCLES"


def configure_render(engine="eevee", width=1080, height=1920, samples=None, frames=(1, 90)):
    scn = bpy.context.scene
    r = scn.render
    r.resolution_x, r.resolution_y, r.resolution_percentage = width, height, 100
    r.fps = FPS
    scn.frame_start, scn.frame_end = frames
    if engine == "cycles":
        r.engine = "CYCLES"
        scn.cycles.samples = samples or 32
        scn.cycles.use_denoising = True
        scn.cycles.device = "CPU"
    else:
        r.engine = eevee_engine_id()
        ee = scn.eevee
        if hasattr(ee, "taa_render_samples"):
            ee.taa_render_samples = samples or 32
        for flag in ("use_gtao", "use_bloom", "use_shadows", "use_raytracing"):
            if hasattr(ee, flag):
                setattr(ee, flag, True)
    # Saturated game-cinematic colour: AgX with the Punchy look where available.
    vt = [i.identifier for i in scn.view_settings.bl_rna.properties["view_transform"].enum_items]
    scn.view_settings.view_transform = "AgX" if "AgX" in vt else "Filmic"
    looks = [i.identifier for i in scn.view_settings.bl_rna.properties["look"].enum_items]
    for lk in ("AgX - Punchy", "Punchy", "Medium High Contrast"):
        if lk in looks:
            scn.view_settings.look = lk
            break
    return scn


# ---------------------------------------------------------------- materials
def mat(name, color, rough=0.75, emit=0.0, alpha=1.0):
    """Flat, saturated, slightly rough material. Cached by name."""
    if name in _MATS:
        return _MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    rgba = (*color[:3], 1.0)
    bsdf.inputs["Base Color"].default_value = rgba
    bsdf.inputs["Roughness"].default_value = rough
    if emit > 0:
        key = "Emission Color" if "Emission Color" in bsdf.inputs else "Emission"
        bsdf.inputs[key].default_value = rgba
        bsdf.inputs["Emission Strength"].default_value = emit
    if alpha < 1.0:
        bsdf.inputs["Alpha"].default_value = alpha
        if hasattr(m, "surface_render_method"):
            m.surface_render_method = "BLENDED"
        elif hasattr(m, "blend_method"):
            m.blend_method = "BLEND"
    m.diffuse_color = rgba
    _MATS[name] = m
    return m


# ---------------------------------------------------------------- mesh helpers
def _obj(name, bm, material=None, parent=None, coll=None):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = False
    ob = bpy.data.objects.new(name, me)
    (coll or bpy.context.scene.collection).objects.link(ob)
    if material:
        ob.data.materials.append(material)
    if parent:
        ob.parent = parent
    return ob


def box(name, size, loc=(0, 0, 0), material=None, parent=None, bevel=0.0, rot=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    ob = _obj(name, bm, material, parent)
    ob.location = loc
    ob.rotation_euler = rot
    if bevel:
        mod = ob.modifiers.new("bevel", "BEVEL")
        mod.width, mod.segments, mod.limit_method = bevel, 2, "ANGLE"
    return ob


def cone(name, r1, r2, depth, segs=6, loc=(0, 0, 0), material=None, parent=None):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r1, radius2=r2, depth=depth)
    ob = _obj(name, bm, material, parent)
    ob.location = loc
    return ob


def ico(name, radius, subdiv=1, loc=(0, 0, 0), material=None, parent=None, jitter=0.0, seed=0):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=radius)
    if jitter:
        rnd = random.Random(seed)
        for v in bm.verts:
            v.co += v.co.normalized() * rnd.uniform(-jitter, jitter) * radius
    ob = _obj(name, bm, material, parent)
    ob.location = loc
    return ob


def empty(name, loc=(0, 0, 0), parent=None):
    ob = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    if parent:
        ob.parent = parent
    return ob


def text(name, body, size=0.3, loc=(0, 0, 0), rot=(0, 0, 0), material=None, parent=None):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body, cu.size, cu.align_x, cu.align_y = body, size, "CENTER", "CENTER"
    cu.extrude = 0.005
    ob = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(ob)
    ob.location, ob.rotation_euler = loc, rot
    if material:
        ob.data.materials.append(material)
    if parent:
        ob.parent = parent
    return ob


# ---------------------------------------------------------------- continuity
def load_bible(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def pal(bible, key):
    return bible["palette"][key]


# ---------------------------------------------------------------- characters
EXPRESSIONS = {
    #            brow tilt (rad), brow raise, mouth,  pupil scale
    "neutral":    (0.00, 0.00, "flat", 1.0),
    "happy":      (0.10, 0.02, "smile", 1.0),
    "surprised":  (0.00, 0.06, "open", 0.7),
    "worried":    (-0.35, 0.03, "frown", 0.9),
    "determined": (0.35, -0.02, "flat", 1.0),
    "scared":     (-0.30, 0.06, "open", 0.6),
    "sad":        (-0.40, 0.00, "frown", 1.0),
}


class Character:
    """Block humanoid. Pivots (empties) at hip, shoulders, neck so limbs swing naturally.

    Height ~2.0 m at scale 1.0. Head is wider than tall (our silhouette, not a
    copy of any platform's default avatar).
    """

    def __init__(self, cid, bible, loc=(0, 0, 0), facing=0.0):
        spec = bible["characters"][cid]
        self.id = cid
        s = spec.get("scale", 1.0)
        P = bible["palette"]
        skin = mat(f"{cid}_skin", P[spec["skin"]], 0.6)
        shirt = mat(f"{cid}_shirt", spec["shirt"])
        pants = mat(f"{cid}_pants", spec["pants"])
        shoes = mat(f"{cid}_shoes", spec["shoes"])
        hair = mat(f"{cid}_hair", spec["hair"]["color"], 0.9)
        white = mat("eye_white", (0.97, 0.97, 0.97), 0.3)
        black = mat("ink", P["ink"], 0.4)

        self.root = empty(f"{cid}", loc)
        self.root.rotation_euler[2] = facing
        self.root.scale = (s, s, s)
        r = self.root
        self.hip = empty(f"{cid}_hip", (0, 0, 0.80), r)
        self.torso = box(f"{cid}_torso", (0.62, 0.34, 0.66), (0, 0, 0.33), shirt, self.hip, 0.03)
        self.neck = empty(f"{cid}_neck", (0, 0, 0.68), self.hip)
        self.head = box(f"{cid}_head", (0.62, 0.52, 0.50), (0, 0, 0.27), skin, self.neck, 0.06)
        # legs
        self.leg_l = empty(f"{cid}_leg_l", (0.16, 0, 0.0), self.hip)
        self.leg_r = empty(f"{cid}_leg_r", (-0.16, 0, 0.0), self.hip)
        for leg in (self.leg_l, self.leg_r):
            box(leg.name + "_m", (0.26, 0.30, 0.68), (0, 0, -0.36), pants, leg, 0.02)
            box(leg.name + "_shoe", (0.28, 0.38, 0.12), (0, -0.03, -0.74), shoes, leg, 0.02)
        # arms (hang from shoulders)
        self.arm_l = empty(f"{cid}_arm_l", (0.42, 0, 0.60), self.hip)
        self.arm_r = empty(f"{cid}_arm_r", (-0.42, 0, 0.60), self.hip)
        for arm in (self.arm_l, self.arm_r):
            box(arm.name + "_m", (0.20, 0.24, 0.56), (0, 0, -0.26), shirt, arm, 0.02)
            box(arm.name + "_hand", (0.18, 0.20, 0.16), (0, 0, -0.60), skin, arm, 0.02)
        self._build_hair(spec["hair"]["style"], hair)
        self._build_face(white, black)
        self._build_accessory(spec, P)
        self.face_keys = []

    # -- look
    def _build_hair(self, style, m):
        h = self.head
        box(f"{self.id}_hair_top", (0.66, 0.56, 0.14), (0, 0.02, 0.27), m, h, 0.03)
        if style == "bob":
            box(f"{self.id}_hair_back", (0.66, 0.14, 0.42), (0, 0.24, 0.06), m, h, 0.03)
            box(f"{self.id}_hair_l", (0.10, 0.50, 0.34), (0.32, 0.03, 0.08), m, h, 0.02)
            box(f"{self.id}_hair_r", (0.10, 0.50, 0.34), (-0.32, 0.03, 0.08), m, h, 0.02)
            box(f"{self.id}_fringe", (0.50, 0.08, 0.06), (0.04, -0.25, 0.235), m, h, 0.02)
        elif style == "bun":
            box(f"{self.id}_hair_back", (0.64, 0.12, 0.30), (0, 0.24, 0.12), m, h, 0.03)
            ico(f"{self.id}_bun", 0.15, 1, (0, 0.18, 0.42), m, h)
        else:  # short
            box(f"{self.id}_hair_back", (0.64, 0.10, 0.20), (0, 0.24, 0.16), m, h, 0.02)

    def _build_face(self, white, black):
        h, z, y = self.head, 0.03, -0.265
        self.brows, self.pupils = [], []
        for side in (1, -1):
            box(f"{self.id}_eye{side}", (0.13, 0.02, 0.15), (0.13 * side, y, z), white, h)
            p = box(f"{self.id}_pupil{side}", (0.07, 0.02, 0.09), (0.13 * side, y - 0.012, z - 0.01), black, h)
            self.pupils.append(p)
            b = box(f"{self.id}_brow{side}", (0.15, 0.02, 0.035), (0.13 * side, y - 0.005, z + 0.12), black, h)
            self.brows.append(b)
        self.mouths = {
            "flat": box(f"{self.id}_m_flat", (0.16, 0.02, 0.03), (0, y, -0.13), black, h),
            "smile": box(f"{self.id}_m_smile", (0.18, 0.02, 0.06), (0, y, -0.12), black, h),
            "open": box(f"{self.id}_m_open", (0.11, 0.02, 0.12), (0, y, -0.14), black, h),
            "frown": box(f"{self.id}_m_frown", (0.14, 0.02, 0.03), (0, y, -0.15), black, h, rot=(0, 0.0, 0)),
        }
        # smile/frown read better as shallow V shapes: tilt the bars' ends via rotation
        self.mouths["smile"].scale = (1, 1, 0.6)
        self.mouths["frown"].rotation_euler = (0, 0.0, 0)

    def _build_accessory(self, spec, P):
        kind = spec.get("accessory")
        m = mat(f"{self.id}_acc", spec.get("accessory_color", (0.1, 0.1, 0.1)))
        if kind == "scarf":
            box(f"{self.id}_scarf", (0.66, 0.38, 0.12), (0, 0, 0.66), m, self.hip, 0.03)
            box(f"{self.id}_scarf_tail", (0.14, 0.05, 0.30), (0.16, -0.19, 0.50), m, self.hip, 0.02)
        elif kind == "glasses":
            for side in (1, -1):
                box(f"{self.id}_lens{side}", (0.17, 0.01, 0.17), (0.13 * side, -0.285, 0.03), m, self.head)
        elif kind == "mustache":
            box(f"{self.id}_mustache", (0.26, 0.03, 0.06), (0, -0.275, -0.07), m, self.head, 0.01)

    # -- expressions (keyframed, so a shot can change face mid-take)
    def face(self, name, frame):
        tilt, raise_, mouth, pup = EXPRESSIONS[name]
        for i, b in enumerate(self.brows):
            side = 1 if i == 0 else -1
            b.rotation_euler = (0, -tilt * side, 0)
            b.location.z = 0.15 + raise_
            b.keyframe_insert("rotation_euler", frame=frame)
            b.keyframe_insert("location", frame=frame)
        for p in self.pupils:
            p.scale = (pup, 1, pup)
            p.keyframe_insert("scale", frame=frame)
        for key, ob in self.mouths.items():
            hidden = key != mouth
            ob.hide_render = ob.hide_viewport = hidden
            ob.keyframe_insert("hide_render", frame=frame)
            ob.keyframe_insert("hide_viewport", frame=frame)

    # -- body animation helpers
    def _key_pose(self, f, legs=0.0, arms=0.0, bob=0.0, head_pitch=0.0, arm_l=None, arm_r=None):
        self.leg_l.rotation_euler = (legs, 0, 0)
        self.leg_r.rotation_euler = (-legs, 0, 0)
        self.arm_l.rotation_euler = arm_l if arm_l is not None else (-arms, 0, 0)
        self.arm_r.rotation_euler = arm_r if arm_r is not None else (arms, 0, 0)
        self.hip.location.z = 0.80 + bob
        self.neck.rotation_euler = (head_pitch, 0, 0)
        for ob, path in ((self.leg_l, "rotation_euler"), (self.leg_r, "rotation_euler"),
                         (self.arm_l, "rotation_euler"), (self.arm_r, "rotation_euler"),
                         (self.hip, "location"), (self.neck, "rotation_euler")):
            ob.keyframe_insert(path, frame=f)

    def idle(self, f0, f1, head_pitch=0.0):
        for f in range(f0, f1 + 1, 15):
            self._key_pose(f, bob=0.012 * math.sin(f / 15 * math.pi), head_pitch=head_pitch)

    def look_up(self, f0, f1):
        self._key_pose(f0)
        self._key_pose(min(f0 + 12, f1), head_pitch=-0.45)
        self._key_pose(f1, head_pitch=-0.5)

    def read(self, f0, f1, notebook=True):
        """Both arms raised in front, head tilted down; optional notebook prop."""
        up = (-1.25, 0, 0.18)
        up_r = (-1.25, 0, -0.18)
        for f in range(f0, f1 + 1, 20):
            self._key_pose(f, head_pitch=0.30 + 0.03 * math.sin(f / 9), arm_l=up, arm_r=up_r)
        if notebook:
            return notebook_prop(f"{self.id}_notebook", parent=self.hip, loc=(0, -0.55, 0.55))

    def point(self, f0, f1, side="r"):
        arm = (-1.5, 0, 0)
        self._key_pose(f0)
        if side == "r":
            self._key_pose(f0 + 8, arm_r=arm)
            self._key_pose(f1, arm_r=arm)
        else:
            self._key_pose(f0 + 8, arm_l=arm)
            self._key_pose(f1, arm_l=arm)

    def locomote(self, f0, f1, start, end, speed="walk"):
        """Move root from start to end, facing travel direction, with a limb cycle."""
        swing, bob, cycle = (0.55, 0.05, 16) if speed == "walk" else (0.95, 0.10, 10)
        start, end = Vector(start), Vector(end)
        d = end - start
        self.root.rotation_euler[2] = math.atan2(d.x, -d.y)
        self.root.location = start
        self.root.keyframe_insert("location", frame=f0)
        self.root.location = end
        self.root.keyframe_insert("location", frame=f1)
        for f in range(f0, f1 + 1, max(1, cycle // 4)):
            ph = (f - f0) / cycle * 2 * math.pi
            self._key_pose(f, legs=swing * math.sin(ph), arms=swing * 0.8 * math.sin(ph),
                           bob=bob * abs(math.cos(ph)))
        self._key_pose(f1 + 1)


def notebook_prop(name, parent=None, loc=(0, 0, 0), page_text=None, bible_paper=(0.95, 0.92, 0.82)):
    cover = mat("notebook_cover", (0.90, 0.68, 0.15))
    paper = mat("paper", bible_paper, 0.9)
    root = empty(name, loc, parent)
    box(name + "_cover", (0.50, 0.04, 0.36), (0, 0.02, 0), cover, root, 0.01)
    box(name + "_pages", (0.46, 0.03, 0.33), (0, -0.01, 0), paper, root)
    box(name + "_ribbon", (0.03, 0.035, 0.30), (0.21, -0.012, -0.08), mat("ribbon", (0.8, 0.1, 0.1)), root)
    if page_text:
        text(name + "_txt", page_text, 0.05, (0, -0.03, 0), (math.pi / 2, 0, 0), mat("ink", (0.06, 0.05, 0.05)), root)
    return root


# ---------------------------------------------------------------- environment
def ground(bible, size=120, seed=1):
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=60, y_segments=60, size=size / 2)
    rnd = random.Random(seed)
    for v in bm.verts:
        r = v.co.xy.length
        hill = 2.2 * math.exp(-(r / 14) ** 2)            # village hill in the centre
        rim = 0 if r < 40 else (r - 40) * 0.35             # bowl rising to the mountains
        v.co.z = hill + rim + rnd.uniform(-0.08, 0.08)
    return _obj("ground", bm, mat("grass", pal(bible, "grass"), 0.9))


def ground_height(x, y):
    r = math.hypot(x, y)
    return 2.2 * math.exp(-(r / 14) ** 2) + (0 if r < 40 else (r - 40) * 0.35)


def mountain_ring(bible, count=14, radius=62, seed=3):
    rnd = random.Random(seed)
    rock, snow = mat("rock", pal(bible, "rock"), 0.95), mat("snow", pal(bible, "snow"), 0.6)
    for i in range(count):
        a = i / count * 2 * math.pi + rnd.uniform(-0.1, 0.1)
        h = rnd.uniform(18, 34)
        x, y = math.cos(a) * radius, math.sin(a) * radius
        m = cone(f"mtn{i}", rnd.uniform(12, 18), 0, h, 7, (x, y, h / 2 + 4), rock)
        m.rotation_euler[2] = rnd.uniform(0, 3)
        cap = cone(f"mtn{i}_snow", m.data.vertices[0].co.length * 0.28, 0, h * 0.28, 7,
                   (x, y, 4 + h * 0.86 + 0.2), snow)
        cap.rotation_euler = m.rotation_euler


def tree(name, loc, seed, bible, scale=1.0):
    rnd = random.Random(seed)
    root = empty(name, loc)
    root.scale = (scale,) * 3
    cone(name + "_trunk", 0.22, 0.16, 1.6, 6, (0, 0, 0.8), mat("wood", pal(bible, "wood")), root)
    leaf = mat("leaf", pal(bible, "grass_dark"), 0.9)
    for k in range(3):
        off = (rnd.uniform(-0.4, 0.4), rnd.uniform(-0.4, 0.4), 2.0 + k * 0.55)
        ico(f"{name}_blob{k}", rnd.uniform(0.75, 1.05) * (1 - k * 0.18), 1, off, leaf, root, 0.12, seed + k)
    return root


def house(name, loc, rot_z, wall, roof, bible, night=False):
    root = empty(name, loc)
    root.rotation_euler[2] = rot_z
    w = mat(f"wall_{name}", wall)
    rf = mat(f"roof_{name}", roof)
    box(name + "_body", (3.2, 3.0, 2.6), (0, 0, 1.3), w, root, 0.04)
    # gable roof from a 3-sided prism
    bm = bmesh.new()
    pts = [(-1.9, -1.7, 0), (1.9, -1.7, 0), (0, -1.7, 1.6), (-1.9, 1.7, 0), (1.9, 1.7, 0), (0, 1.7, 1.6)]
    vs = [bm.verts.new(p) for p in pts]
    for f in ((0, 1, 2), (5, 4, 3), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)):
        bm.faces.new([vs[i] for i in f])
    roof_ob = _obj(name + "_roof", bm, rf, root)
    roof_ob.location = (0, 0, 2.6)
    glow = mat("window_on", pal(bible, "window_night"), 0.5, emit=6.0) if night else mat("window_off", (0.15, 0.2, 0.3), 0.2)
    for x in (-0.8, 0.8):
        box(f"{name}_win{x}", (0.6, 0.06, 0.6), (x, -1.52, 1.5), glow, root)
    box(name + "_door", (0.7, 0.06, 1.2), (0, -1.52, 0.6), mat("wood", pal(bible, "wood")), root)
    return root


def bell_tower(bible, loc=(0, 0, 0)):
    stone = mat("stone", pal(bible, "stone"), 0.9)
    roof = mat("tower_roof", (0.55, 0.15, 0.12))
    root = empty("tower", loc)
    box("tower_base", (4, 4, 12), (0, 0, 6), stone, root, 0.05)
    for i, (x, y) in enumerate(((-1.7, -1.7), (1.7, -1.7), (-1.7, 1.7), (1.7, 1.7))):
        box(f"tower_pillar{i}", (0.6, 0.6, 4), (x, y, 14), stone, root, 0.03)
    box("tower_floor", (4.2, 4.2, 0.4), (0, 0, 12.1), stone, root)
    box("tower_cap", (4.6, 4.6, 0.5), (0, 0, 16.2), stone, root)
    cone("tower_spire", 3.4, 0, 4.5, 4, (0, 0, 18.7), roof, root).rotation_euler[2] = math.pi / 4
    # bell: pivot at the yoke so it swings
    pivot = empty("bell_pivot", (0, 0, 15.6), root)
    bronze = mat("bronze", pal(bible, "bronze"), 0.35)
    cone("bell", 1.1, 0.55, 1.8, 10, (0, 0, -1.0), bronze, pivot)
    box("bell_yoke", (1.6, 0.3, 0.3), (0, 0, 0), mat("wood", pal(bible, "wood")), pivot)
    # door + sign (continuity: "RING AT 7. EVERY DAY. NO MATTER WHAT.")
    box("tower_door", (1.6, 0.1, 2.6), (0, -2.02, 1.3), mat("wood", pal(bible, "wood")), root)
    sign = box("tower_sign", (1.8, 0.06, 0.8), (0, -2.12, 3.4), mat("sign", (0.55, 0.36, 0.2)), root)
    text("tower_sign_txt", "RING AT 7.\nEVERY DAY.\nNO MATTER WHAT.", 0.17, (0, -2.16, 3.4),
         (math.pi / 2, 0, 0), mat("ink", pal(bible, "ink")), root)
    return root, pivot


def ring_bell(pivot, f0, swings=3, amp=0.5, period=24):
    for i in range(swings * 2 + 1):
        f = f0 + i * period // 2
        a = 0 if i == 0 or i == swings * 2 else amp * (1 if i % 2 else -1) * (1 - i / (swings * 2 + 1))
        pivot.rotation_euler = (a, 0, 0)
        pivot.keyframe_insert("rotation_euler", frame=f)


def shockwave(f0, f1, center=(0, 0, 15.6), max_r=60):
    """Visual metaphor for the forgetting: a pale ring expands from the bell."""
    bm = bmesh.new()
    n, inner = 96, 0.94
    outer_v = [bm.verts.new((math.cos(i / n * 2 * math.pi), math.sin(i / n * 2 * math.pi), 0)) for i in range(n)]
    inner_v = [bm.verts.new((inner * math.cos(i / n * 2 * math.pi), inner * math.sin(i / n * 2 * math.pi), 0)) for i in range(n)]
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((outer_v[i], outer_v[j], inner_v[j], inner_v[i]))
    ring = _obj("shockwave", bm, mat("shock", (0.85, 0.95, 1.0), 0.2, emit=3.0, alpha=0.55))
    ring.location = center
    for f, s in ((f0 - 1, 0.01), (f0, 0.5), (f1, max_r)):
        ring.scale = (s, s, 1)   # flat annulus grows in XY only; band width scales with radius
        ring.keyframe_insert("scale", frame=f)
    ring.hide_render = True
    ring.keyframe_insert("hide_render", frame=f0 - 1)
    ring.hide_render = False
    ring.keyframe_insert("hide_render", frame=f0)
    ring.hide_render = True
    ring.keyframe_insert("hide_render", frame=f1 + 1)
    return ring


def village(bible, night=False, seed=5, houses=24, trees=40):
    rnd = random.Random(seed)
    ground(bible)
    mountain_ring(bible)
    tower, pivot = bell_tower(bible, (0, 0, ground_height(0, 0) - 0.2))
    walls = [(0.95, 0.90, 0.78), (0.86, 0.55, 0.40), (0.98, 0.85, 0.55), (0.75, 0.82, 0.90)]
    roofs = [(0.75, 0.18, 0.15), (0.20, 0.35, 0.70), (0.30, 0.55, 0.30), (0.55, 0.30, 0.55)]
    for i in range(houses):
        a = i / houses * 2 * math.pi
        r = 13 + (i % 2) * 6 + rnd.uniform(-0.8, 0.8)
        x, y = math.cos(a) * r, math.sin(a) * r
        house(f"house{i:02d}", (x, y, ground_height(x, y) - 0.1), a + math.pi / 2,
              rnd.choice(walls), rnd.choice(roofs), bible, night)
    for i in range(trees):
        a, r = rnd.uniform(0, 2 * math.pi), rnd.uniform(24, 44)
        x, y = math.cos(a) * r, math.sin(a) * r
        tree(f"tree{i:02d}", (x, y, ground_height(x, y)), seed + i, bible, rnd.uniform(1.0, 1.8))
    return tower, pivot


# ---------------------------------------------------------------- lighting
LIGHTING = {
    #          sun rot (deg x, z)   sun color         energy  sky color             sky str
    "dawn":    ((78, 60), (1.0, 0.62, 0.38), 3.5, (0.55, 0.45, 0.60), 0.9),
    "day":     ((45, 30), (1.0, 0.96, 0.90), 4.0, (0.45, 0.65, 0.95), 1.0),
    "dusk":    ((82, -120), (1.0, 0.45, 0.25), 3.0, (0.35, 0.25, 0.45), 0.7),
    "night":   ((55, 200), (0.55, 0.65, 1.0), 0.6, (0.03, 0.05, 0.12), 0.35),
    "interior": ((60, 30), (1.0, 0.85, 0.65), 1.0, (0.10, 0.09, 0.08), 0.4),
    "emergency": ((60, 30), (1.0, 0.15, 0.10), 0.8, (0.20, 0.02, 0.02), 0.4),
}


def lighting(preset):
    (rx, rz), col, energy, sky, sky_str = LIGHTING[preset]
    sun_data = bpy.data.lights.new("sun", "SUN")
    sun_data.color, sun_data.energy, sun_data.angle = col, energy, math.radians(2.5)
    sun = bpy.data.objects.new("sun", sun_data)
    bpy.context.scene.collection.objects.link(sun)
    sun.rotation_euler = (math.radians(rx), 0, math.radians(rz))
    world = bpy.data.worlds.new("world")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (*sky, 1)
    bg.inputs["Strength"].default_value = sky_str
    return sun


def point_light(name, loc, color, energy=500, radius=0.5):
    d = bpy.data.lights.new(name, "POINT")
    d.color, d.energy, d.shadow_soft_size = color, energy, radius
    ob = bpy.data.objects.new(name, d)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    return ob


# ---------------------------------------------------------------- camera
def camera(preset, f0, f1, start, end=None, target=(0, 0, 0), target_end=None, lens=28, shake=0.0):
    """Presets: static, push_in, pull_out, dolly, crane_up, orbit. Camera always tracks an empty,
    so composition is set by (position, target) pairs, never by hand-tuned rotations."""
    cd = bpy.data.cameras.new("cam")
    cd.lens = lens
    cd.sensor_fit = "VERTICAL"
    cam = bpy.data.objects.new("cam", cd)
    bpy.context.scene.collection.objects.link(cam)
    bpy.context.scene.camera = cam
    tgt = empty("cam_target", target)
    con = cam.constraints.new("TRACK_TO")
    con.target, con.track_axis, con.up_axis = tgt, "TRACK_NEGATIVE_Z", "UP_Y"
    start = Vector(start)
    end = Vector(end) if end else start
    if preset == "orbit":
        c = Vector(target)
        rad = (start.xy - c.xy).length
        a0 = math.atan2(start.y - c.y, start.x - c.x)
        sweep = math.radians(40)
        for i in range(9):
            f = f0 + (f1 - f0) * i // 8
            a = a0 + sweep * i / 8
            cam.location = (c.x + rad * math.cos(a), c.y + rad * math.sin(a), start.z)
            cam.keyframe_insert("location", frame=f)
    else:
        cam.location = start
        cam.keyframe_insert("location", frame=f0)
        if preset != "static":
            cam.location = end
            cam.keyframe_insert("location", frame=f1)
    if target_end:
        tgt.keyframe_insert("location", frame=f0)
        tgt.location = target_end
        tgt.keyframe_insert("location", frame=f1)
    if shake:
        rnd = random.Random(11)
        for f in range(f0, f1 + 1, 4):
            cam.delta_location = (rnd.uniform(-shake, shake), 0, rnd.uniform(-shake, shake))
            cam.keyframe_insert("delta_location", frame=f)
    return cam


# ---------------------------------------------------------------- comet (flashback / sky prop)
def comet(loc=(30, 80, 55), scale=4.0, bible=None):
    root = empty("comet", loc)
    root.scale = (scale,) * 3
    col = (0.70, 0.90, 1.0) if bible is None else pal(bible, "comet")
    ico("comet_head", 1.0, 2, (0, 0, 0), mat("comet_head", col, 0.2, emit=12), root)
    tail = cone("comet_tail", 0.9, 0.0, 9, 10, (0, 4.5, 0), mat("comet_tail", col, 0.2, emit=4, alpha=0.5), root)
    tail.rotation_euler = (math.pi / 2, 0, 0)
    return root
