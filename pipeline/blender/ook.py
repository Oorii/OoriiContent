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
        scn.cycles.max_bounces = 3
        scn.cycles.diffuse_bounces = 2
        scn.cycles.glossy_bounces = 1
        scn.cycles.transmission_bounces = 1
        scn.cycles.transparent_max_bounces = 4
        scn.cycles.caustics_reflective = scn.cycles.caustics_refractive = False
        scn.render.use_persistent_data = True   # keep BVH between frames of an animation
        scn.cycles.volume_bounces = 0
        scn.cycles.use_adaptive_sampling = True
        scn.cycles.adaptive_threshold = 0.05
        if hasattr(scn.cycles, "denoiser"):
            scn.cycles.denoiser = "OPENIMAGEDENOISE"
    else:
        r.engine = eevee_engine_id()
        ee = scn.eevee
        if hasattr(ee, "taa_render_samples"):
            ee.taa_render_samples = samples or 32
        for flag in ("use_gtao", "use_bloom", "use_shadows", "use_raytracing"):
            if hasattr(ee, flag):
                setattr(ee, flag, True)
    # Game-cinematic colour: "Standard" keeps saturated albedo colours saturated (AgX desaturates them).
    scn.view_settings.view_transform = "Standard"
    scn.view_settings.look = "None"
    scn.view_settings.exposure = 0.0
    scn.view_settings.gamma = 1.0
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
    "happy":      (-0.12, 0.03, "smile", 1.0),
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
            p = box(f"{self.id}_pupil{side}", (0.08, 0.02, 0.10), (0.13 * side, y - 0.012, z - 0.01), black, h)
            box(f"{self.id}_glint{side}", (0.025, 0.01, 0.03), (0.02, -0.012, 0.025), white, p)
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
            glass = mat("lens_glass", (0.75, 0.88, 1.0), 0.05, alpha=0.18)
            for side in (1, -1):   # clear lens + dark rim on top and bottom, so the eyes still read
                box(f"{self.id}_lens{side}", (0.17, 0.01, 0.17), (0.13 * side, -0.285, 0.03), glass, self.head)
                box(f"{self.id}_rim{side}", (0.19, 0.02, 0.02), (0.13 * side, -0.287, -0.065), m, self.head)
            box(f"{self.id}_bridge", (0.08, 0.02, 0.02), (0, -0.287, 0.02), m, self.head)
        elif kind == "mustache":
            box(f"{self.id}_mustache", (0.26, 0.03, 0.06), (0, -0.275, -0.07), m, self.head, 0.01)

    # -- expressions (keyframed, so a shot can change face mid-take)
    def face(self, name, frame):
        tilt, raise_, mouth, pup = EXPRESSIONS[name]
        for i, b in enumerate(self.brows):
            side = 1 if i == 0 else -1
            # Ry(+a) on the +x brow lifts its inner (-x) end. So -tilt (worried/sad) -> inner ends up,
            # +tilt (determined) -> inner ends down. Checked on a render, not by intuition.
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
        up = (-1.25, 0, -0.35)     # forearms angle inward so both hands meet the notebook edges
        up_r = (-1.25, 0, 0.35)
        for f in range(f0, f1 + 1, 20):
            self._key_pose(f, head_pitch=0.30 + 0.03 * math.sin(f / 9), arm_l=up, arm_r=up_r)
        if notebook:
            return notebook_prop(f"{self.id}_notebook", parent=self.hip, loc=(0, -0.66, 0.44))

    def point(self, f0, f1, side="r"):
        arm = (-1.5, 0, 0)
        self._key_pose(f0)
        if side == "r":
            self._key_pose(f0 + 8, arm_r=arm)
            self._key_pose(f1, arm_r=arm)
        else:
            self._key_pose(f0 + 8, arm_l=arm)
            self._key_pose(f1, arm_l=arm)

    def follow(self, f0, f1, points, speed="run"):
        """Move along waypoints (e.g. a spiral stair), facing the direction of travel."""
        swing, bob, cycle = (0.55, 0.05, 16) if speed == "walk" else (0.95, 0.10, 10)
        pts = [Vector(p) for p in points]
        n = len(pts) - 1
        for i, p in enumerate(pts):
            f = f0 + round((f1 - f0) * i / n)
            d = pts[min(i + 1, n)] - pts[max(i - 1, 0)]
            self.root.location = p
            self.root.rotation_euler[2] = math.atan2(d.x, -d.y)
            self.root.keyframe_insert("location", frame=f)
            self.root.keyframe_insert("rotation_euler", frame=f)
        for f in range(f0, f1 + 1, max(1, cycle // 4)):
            ph = (f - f0) / cycle * 2 * math.pi
            self._key_pose(f, legs=swing * math.sin(ph), arms=swing * 0.8 * math.sin(ph),
                           bob=bob * abs(math.cos(ph)))

    def sit(self, f0, f1, head_pitch=0.25):
        """Sitting on the floor, legs forward; arms holding something in the lap."""
        self.hip.location.z = 0.22
        for f in range(f0, f1 + 1, 20):
            self.leg_l.rotation_euler = self.leg_r.rotation_euler = (-1.5, 0, 0)
            self.arm_l.rotation_euler = (-1.0, 0, -0.3)
            self.arm_r.rotation_euler = (-1.0, 0, 0.3)
            self.hip.location.z = 0.22
            self.neck.rotation_euler = (head_pitch + 0.03 * math.sin(f / 9), 0, 0)
            for ob, path in ((self.leg_l, "rotation_euler"), (self.leg_r, "rotation_euler"),
                             (self.arm_l, "rotation_euler"), (self.arm_r, "rotation_euler"),
                             (self.hip, "location"), (self.neck, "rotation_euler")):
                ob.keyframe_insert(path, frame=f)

    def crawl(self, f0, f1, start, end):
        """On hands and knees under the bell."""
        start, end = Vector(start), Vector(end)
        d = end - start
        self.root.rotation_euler[2] = math.atan2(d.x, -d.y)
        self.root.location = start
        self.root.keyframe_insert("location", frame=f0)
        self.root.location = end
        self.root.keyframe_insert("location", frame=f1)
        self.hip.rotation_euler = (-1.25, 0, 0)
        self.hip.keyframe_insert("rotation_euler", frame=f0)
        for f in range(f0, f1 + 1, 6):
            ph = (f - f0) / 24 * 2 * math.pi
            self._key_pose(f, legs=1.4 + 0.25 * math.sin(ph), bob=-0.35, head_pitch=-0.9,
                           arm_l=(-1.35 + 0.25 * math.sin(ph), 0, 0), arm_r=(-1.35 - 0.25 * math.sin(ph), 0, 0))
            self.leg_r.rotation_euler = (1.4 - 0.25 * math.sin(ph), 0, 0)
            self.leg_r.keyframe_insert("rotation_euler", frame=f)

    def reach(self, f0, f1, height=-1.9):
        """Arm reaching up (pulling the bell rope, tying the page)."""
        for f in range(f0, f1 + 1, 12):
            k = math.sin((f - f0) / 24 * math.pi) * 0.25
            self._key_pose(f, arm_r=(height + k, 0, 0.1), arm_l=(height - k, 0, -0.1), head_pitch=-0.25)

    def hug(self, f0, f1):
        self._key_pose(f0)
        for f in range(f0 + 10, f1 + 1, 20):
            self._key_pose(f, arm_l=(-1.35, 0, -0.55), arm_r=(-1.35, 0, 0.55), head_pitch=0.05)

    def talk(self, f0, f1, face="happy"):
        """Flap between the open and resting mouth every 5 frames."""
        for i, f in enumerate(range(f0, f1, 5)):
            self.face("surprised" if i % 2 == 0 else face, f)
        self.face(face, f1)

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
def mat_vcol(name, rough=0.85, smooth_sheen=0.0):
    """Material that takes its colour from the mesh's per-face colour attribute 'Col'."""
    if name in _MATS:
        return _MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    attr = nt.nodes.new("ShaderNodeAttribute")
    attr.attribute_name = "Col"
    nt.links.new(attr.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = rough
    _MATS[name] = m
    return m


def paint_faces(me, color_fn):
    """Per-face flat colours: color_fn(face_center, face_normal, index) -> (r, g, b)."""
    attr = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
    for poly in me.polygons:
        c = color_fn(poly.center, poly.normal, poly.index)
        for li in poly.loop_indices:
            attr.data[li].color = (*c, 1.0)


def _jit(rnd, c, amt):
    k = 1 + rnd.uniform(-amt, amt)
    return tuple(max(0.0, min(1.0, v * k)) for v in c)


def _noise2(x, y, seed=0):
    return (math.sin(x * 0.11 + seed) * math.cos(y * 0.13 - seed) * 0.6
            + math.sin(x * 0.31 + y * 0.27 + seed * 2) * 0.3
            + math.sin(x * 0.73 - y * 0.61) * 0.1)


def ground_height(x, y):
    r = math.hypot(x, y)
    hill = 2.2 * math.exp(-(r / 14) ** 2)
    rim = 0 if r < 40 else (r - 40) * 0.35
    roll = 0.0 if r < 22 else min(1.0, (r - 22) / 10) * 0.9 * _noise2(x, y, 3)
    return hill + rim + roll


FIELD_COLORS = [(0.98, 0.80, 0.10), (0.95, 0.35, 0.20), (0.62, 0.35, 0.80), (0.95, 0.95, 0.85),
                (0.40, 0.72, 0.18), (0.98, 0.62, 0.12)]


def ground(bible, size=150, seed=1, segs=150):
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=segs, y_segments=segs, size=size / 2)
    rnd = random.Random(seed)
    for v in bm.verts:
        v.co.z = ground_height(v.co.x, v.co.y) + rnd.uniform(-0.05, 0.05)
    ob = _obj("ground", bm, mat_vcol("ground_mat", 0.95))
    g, gd = pal(bible, "grass"), pal(bible, "grass_dark")
    path = (0.62, 0.48, 0.32)
    frnd = random.Random(seed + 7)

    def col(c, n, i):
        r = math.hypot(c.x, c.y)
        a = math.degrees(math.atan2(c.y, c.x)) % 360
        if 15.3 < r < 16.9 or (r < 12 and abs(c.x) < 0.9 and c.y < -3):   # ring road + path to tower door
            return _jit(frnd, path, 0.08)
        if 26 < r < 41 and not (80 < a < 100):                            # patchwork fields, gap for the road out
            cell = int(a // 9) * 7 + int((r - 26) // 3.8)
            base = FIELD_COLORS[(cell * 5 + seed) % len(FIELD_COLORS)]
            return _jit(frnd, base, 0.10)
        t = min(1.0, max(0.0, (r - 20) / 30))
        base = tuple(g[k] * (1 - t) + gd[k] * t for k in range(3))
        return _jit(frnd, base, 0.12)

    paint_faces(ob.data, col)
    return ob


def mountain(name, loc, radius, height, seed, bible):
    rnd = random.Random(seed)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
    for v in bm.verts:
        z = v.co.z
        if z < 0:                      # bury the lower half so no flat skirt faces show
            v.co.x *= radius * 1.05
            v.co.y *= radius * 1.05
            v.co.z = -3.0
            continue
        taper = (1 - z) ** 1.25 + 0.03
        v.co.x *= radius * taper
        v.co.y *= radius * taper
        v.co.z = z * height
        v.co += Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1))) * radius * 0.06
    ob = _obj(name, bm, mat_vcol("mountain_mat", 0.9))
    ob.location = loc
    rock, snow, grass = pal(bible, "rock"), pal(bible, "snow"), pal(bible, "grass_dark")
    crnd = random.Random(seed + 1)
    snow_line = height * crnd.uniform(0.58, 0.70)

    def col(c, n, i):
        if c.z > snow_line + crnd.uniform(-1.5, 1.5) and n.z > 0.25:
            return _jit(crnd, snow, 0.03)
        if c.z < height * 0.22 and n.z > 0.45:
            return _jit(crnd, grass, 0.12)
        return _jit(crnd, rock, 0.10)

    paint_faces(ob.data, col)
    return ob


def mountain_ring(bible, count=16, radius=66, seed=3):
    rnd = random.Random(seed)
    for i in range(count):
        a = i / count * 2 * math.pi + rnd.uniform(-0.12, 0.12)
        r = radius + rnd.uniform(-4, 8)
        x, y = math.cos(a) * r, math.sin(a) * r
        mountain(f"mtn{i}", (x, y, ground_height(x, y) - 2), rnd.uniform(14, 22), rnd.uniform(26, 46), seed * 100 + i, bible)


def tree(name, loc, seed, bible, scale=1.0, kind=None):
    rnd = random.Random(seed)
    kind = kind or ("pine" if rnd.random() < 0.3 else "round")
    root = empty(name, loc)
    root.scale = (scale,) * 3
    cone(name + "_trunk", 0.22, 0.16, 1.6, 6, (0, 0, 0.8), mat("wood", pal(bible, "wood")), root)
    shades = [(0.16, 0.48, 0.12), (0.22, 0.56, 0.14), (0.12, 0.38, 0.10), (0.28, 0.60, 0.18)]
    if kind == "pine":
        m = mat(f"pine{seed % 3}", shades[seed % 3], 0.9)
        for k in range(3):
            cone(f"{name}_tier{k}", 1.2 - k * 0.32, 0.1, 1.5, 7, (0, 0, 1.8 + k * 0.9), m, root)
        return root
    for k in range(rnd.randint(3, 5)):
        off = (rnd.uniform(-0.6, 0.6), rnd.uniform(-0.6, 0.6), 2.1 + rnd.uniform(0, 0.9))
        b = ico(f"{name}_blob{k}", rnd.uniform(0.75, 1.1), 2, off,
                mat(f"leaf{(seed + k) % 4}", shades[(seed + k) % 4], 0.9), root, 0.05, seed + k)
        for p in b.data.polygons:
            p.use_smooth = True
    return root


def house(name, loc, rot_z, wall, roof, bible, night=False):
    root = empty(name, loc)
    root.rotation_euler[2] = rot_z
    w = mat(f"wall_{name}", wall, 0.85)
    rf = mat(f"roof_{name}", roof, 0.7)
    beam = mat("beam", (0.24, 0.13, 0.07), 0.8)
    trim = mat("trim", (0.97, 0.97, 0.95), 0.6)
    box(name + "_base", (3.4, 3.2, 0.5), (0, 0, 0.25), mat("stone", pal(bible, "stone"), 0.9), root, 0.04)
    box(name + "_body", (3.2, 3.0, 2.8), (0, 0, 1.6), w, root, 0.03)
    # half-timbering: corner posts, mid rail, diagonal braces on the front
    for x in (-1.6, 1.6):
        for y in (-1.5, 1.5):
            box(f"{name}_post{x}{y}", (0.18, 0.18, 2.8), (x, y, 1.6), beam, root)
    box(name + "_rail_f", (3.3, 0.12, 0.16), (0, -1.53, 1.9), beam, root)
    box(name + "_rail_b", (3.3, 0.12, 0.16), (0, 1.53, 1.9), beam, root)
    for x, s in ((-1.05, 1), (1.05, -1)):
        box(f"{name}_brace{x}", (0.12, 0.10, 1.2), (x, -1.54, 2.45), beam, root, rot=(0, 0.6 * s, 0))
    # roof with overhang
    bm = bmesh.new()
    pts = [(-2.1, -1.9, 0), (2.1, -1.9, 0), (0, -1.9, 1.7), (-2.1, 1.9, 0), (2.1, 1.9, 0), (0, 1.9, 1.7)]
    vs = [bm.verts.new(p) for p in pts]
    for f in ((0, 1, 2), (5, 4, 3), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)):
        bm.faces.new([vs[i] for i in f])
    roof_ob = _obj(name + "_roof", bm, rf, root)
    roof_ob.location = (0, 0, 3.0)
    box(name + "_chimney", (0.5, 0.5, 1.2), (1.0, 0.6, 4.1), mat("brick", (0.55, 0.25, 0.18)), root, 0.02)
    glow = mat("window_on", pal(bible, "window_night"), 0.5, emit=8.0) if night else mat("window_off", (0.20, 0.32, 0.48), 0.15)
    flowers = mat("flowerbox", (0.92, 0.25, 0.35), 0.8)
    for x in (-0.85, 0.85):
        box(f"{name}_frame{x}", (0.72, 0.07, 0.72), (x, -1.52, 1.35), trim, root)
        box(f"{name}_win{x}", (0.56, 0.09, 0.56), (x, -1.53, 1.35), glow, root)
        box(f"{name}_fbox{x}", (0.72, 0.22, 0.16), (x, -1.62, 0.95), flowers, root)
    box(name + "_door", (0.7, 0.08, 1.3), (0, -1.53, 1.15), mat("wood", pal(bible, "wood")), root)
    return root


def bell_tower(bible, loc=(0, 0, 0)):
    stone = mat("stone", pal(bible, "stone"), 0.9)
    roof = mat("tower_roof", (0.55, 0.15, 0.12))
    root = empty("tower", loc)
    box("tower_base", (6, 6, 12), (0, 0, 6), stone, root, 0.05)
    for i, (x, y) in enumerate(((-2.6, -2.6), (2.6, -2.6), (-2.6, 2.6), (2.6, 2.6))):
        box(f"tower_pillar{i}", (0.7, 0.7, 4), (x, y, 14), stone, root, 0.03)
    box("tower_floor", (6.3, 6.3, 0.4), (0, 0, 12.1), stone, root)
    box("tower_cap", (6.9, 6.9, 0.5), (0, 0, 16.2), stone, root)
    cone("tower_spire", 5.0, 0, 5.5, 4, (0, 0, 19.2), roof, root).rotation_euler[2] = math.pi / 4
    # bell: pivot at the yoke so it swings
    pivot = empty("bell_pivot", (0, 0, 15.6), root)
    bronze = mat("bronze", pal(bible, "bronze"), 0.35)
    cone("bell", 1.1, 0.55, 1.8, 10, (0, 0, -1.0), bronze, pivot)
    box("bell_yoke", (1.6, 0.3, 0.3), (0, 0, 0), mat("wood", pal(bible, "wood")), pivot)
    # belfry details: hatch under the bell (archive below) and the rope down the stairwell
    box("tower_hatch", (1.0, 1.0, 0.06), (0, 0, 12.33), mat("hatch_wood", (0.42, 0.26, 0.14), 0.8), root)
    box("tower_hatch_ring", (0.2, 0.04, 0.04), (0, -0.35, 12.38), mat("iron", (0.12, 0.12, 0.13), 0.5), root)
    cone("bell_rope", 0.035, 0.035, 2.6, 6, (0.55, 0, -1.3), mat("rope", (0.82, 0.68, 0.42), 0.9), pivot)
    # clock on the south face (clue: 7:01)
    clock(root, (0, -3.02, 9.6))
    # door + sign (continuity: "RING AT 7. EVERY DAY. NO MATTER WHAT.")
    box("tower_door", (1.6, 0.1, 2.6), (0, -3.02, 1.3), mat("wood", pal(bible, "wood")), root)
    sign = box("tower_sign", (1.8, 0.06, 0.8), (0, -3.12, 3.4), mat("sign", (0.55, 0.36, 0.2)), root)
    text("tower_sign_txt", "RING AT 7.\nEVERY DAY.\nNO MATTER WHAT.", 0.17, (0, -3.16, 3.4),
         (math.pi / 2, 0, 0), mat("ink", pal(bible, "ink")), root)
    return root, pivot


def clock(parent, loc, radius=0.9):
    face = cone("clock_face", radius, radius, 0.08, 24, loc, mat("clock_face", (0.96, 0.93, 0.84), 0.6), parent)
    face.rotation_euler = (math.pi / 2, 0, 0)
    cone("clock_rim", radius + 0.1, radius + 0.1, 0.06, 24, (loc[0], loc[1] + 0.03, loc[2]),
         mat("brass", (0.8, 0.6, 0.25), 0.35), parent).rotation_euler = (math.pi / 2, 0, 0)
    ink = mat("ink_clock", (0.08, 0.07, 0.07), 0.4)
    for k in range(12):
        a = k / 12 * 2 * math.pi
        box(f"clock_tick{k}", (0.06, 0.02, 0.16 if k % 3 == 0 else 0.09),
            (loc[0] + math.sin(a) * radius * 0.82, loc[1] - 0.05, loc[2] + math.cos(a) * radius * 0.82), ink, parent,
            rot=(0, a, 0))
    hp = empty("clock_hour", (loc[0], loc[1] - 0.07, loc[2]), parent)
    box("clock_hour_hand", (0.07, 0.02, radius * 0.5), (0, 0, radius * 0.22), ink, hp)
    mp = empty("clock_min", (loc[0], loc[1] - 0.09, loc[2]), parent)
    box("clock_min_hand", (0.045, 0.02, radius * 0.75), (0, 0, radius * 0.34), ink, mp)
    set_clock(7, 0)


def set_clock(h, m, frame=None):
    """Hands are pivots rotating about the face normal (y). Clockwise as seen from -y = +y rotation."""
    hp, mp = bpy.data.objects.get("clock_hour"), bpy.data.objects.get("clock_min")
    if not hp:
        return
    hp.rotation_euler = (0, ((h % 12) + m / 60) / 12 * 2 * math.pi, 0)
    mp.rotation_euler = (0, m / 60 * 2 * math.pi, 0)
    if frame is not None:
        hp.keyframe_insert("rotation_euler", frame=frame)
        mp.keyframe_insert("rotation_euler", frame=frame)


def tower_base_z():
    return ground_height(0, 0) - 0.2


BELFRY_Z = 12.33   # belfry floor top, relative to the tower root


def ring_bell(pivot, f0, swings=3, amp=0.5, period=24):
    for i in range(swings * 2 + 1):
        f = f0 + i * period // 2
        a = 0 if i == 0 or i == swings * 2 else amp * (1 if i % 2 else -1) * (1 - i / (swings * 2 + 1))
        pivot.rotation_euler = (a, 0, 0)
        pivot.keyframe_insert("rotation_euler", frame=f)


def shockwave(f0, f1, center=(0, 0, 15.6), max_r=60):
    """Visual metaphor for the forgetting: a glassy pulse sphere expands from the bell.
    Fresnel makes the rim glow and the middle stay clear, so it reads from any angle."""
    ring = ico("shockwave", 1.0, 3, center)
    for p in ring.data.polygons:
        p.use_smooth = True
    m = bpy.data.materials.new("shock")
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        if n.type != "OUTPUT_MATERIAL":
            nt.nodes.remove(n)
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.25
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (0.75, 0.90, 1.0, 1)
    em.inputs["Strength"].default_value = 1.2
    pw = nt.nodes.new("ShaderNodeMath")
    pw.operation = "POWER"
    pw.inputs[1].default_value = 4.0          # keep only a thin glowing rim
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lw.outputs["Facing"], pw.inputs[0])
    nt.links.new(pw.outputs[0], mix.inputs["Fac"])
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    m["ook_hazed"] = True
    if hasattr(m, "surface_render_method"):
        m.surface_render_method = "BLENDED"
    ring.data.materials.append(m)
    ring.visible_shadow = False if hasattr(ring, "visible_shadow") else None
    for f, sc in ((f0 - 1, 0.01), (f0, 0.5), (f1, max_r)):
        ring.scale = (sc, sc, sc * 0.45)
        ring.keyframe_insert("scale", frame=f)
    ring.hide_render = True
    ring.keyframe_insert("hide_render", frame=f0 - 1)
    ring.hide_render = False
    ring.keyframe_insert("hide_render", frame=f0)
    ring.hide_render = True
    ring.keyframe_insert("hide_render", frame=f1 + 1)
    return ring


def village(bible, night=False, seed=5, houses=24, trees=90):
    rnd = random.Random(seed)
    ground(bible)
    mountain_ring(bible)
    tower, pivot = bell_tower(bible, (0, 0, ground_height(0, 0) - 0.2))
    walls = [(0.95, 0.90, 0.78), (0.86, 0.55, 0.40), (0.98, 0.85, 0.55), (0.75, 0.82, 0.90)]
    roofs = [(0.75, 0.18, 0.15), (0.20, 0.35, 0.70), (0.30, 0.55, 0.30), (0.55, 0.30, 0.55)]
    for i in range(houses):
        a = (i + 0.5) / houses * 2 * math.pi   # half-step offset keeps the south lane to the tower door clear
        r = 13 + (i % 2) * 6 + rnd.uniform(-0.8, 0.8)
        x, y = math.cos(a) * r, math.sin(a) * r
        house(f"house{i:02d}", (x, y, ground_height(x, y) - 0.1), a + math.pi / 2,
              rnd.choice(walls), rnd.choice(roofs), bible, night)
    for i in range(trees):
        a, r = rnd.uniform(0, 2 * math.pi), rnd.choice([rnd.uniform(21, 25.5), rnd.uniform(42, 58)])
        x, y = math.cos(a) * r, math.sin(a) * r
        tree(f"tree{i:02d}", (x, y, ground_height(x, y)), seed + i, bible, rnd.uniform(1.0, 1.8))
    return tower, pivot


# ---------------------------------------------------------------- lighting
LIGHTING = {
    #          sun rot (deg x, z)   sun color            sun W  sky zenith            sky horizon           sky str  fog
    "dawn":    ((68, 55), (1.0, 0.82, 0.62), 4.5, (0.24, 0.48, 0.92), (0.98, 0.82, 0.68), 1.0, 0.0012),
    "day":     ((48, 35), (1.0, 0.96, 0.88), 5.0, (0.22, 0.48, 0.95), (0.75, 0.88, 1.00), 1.0, 0.0012),
    "dusk":    ((80, -120), (1.0, 0.50, 0.28), 3.5, (0.18, 0.20, 0.45), (1.00, 0.50, 0.30), 0.8, 0.0018),
    "night":   ((55, 200), (0.50, 0.62, 1.00), 0.7, (0.01, 0.02, 0.06), (0.06, 0.10, 0.22), 0.6, 0.0025),
    "sunrise": ((80, 70), (1.0, 0.70, 0.45), 4.0, (0.30, 0.50, 0.90), (1.00, 0.72, 0.50), 1.0, 0.0012),
    "interior": ((60, 30), (1.0, 0.85, 0.65), 1.0, (0.10, 0.09, 0.08), (0.12, 0.10, 0.08), 0.4, 0.0),
    "emergency": ((60, 30), (1.0, 0.15, 0.10), 0.8, (0.20, 0.02, 0.02), (0.30, 0.04, 0.04), 0.4, 0.0),
}


def lighting(preset, fog=None):
    (rx, rz), col, energy, zen, hor, sky_str, fog_d = LIGHTING[preset]
    fog_d = fog_d if fog is None else fog
    sun_data = bpy.data.lights.new("sun", "SUN")
    sun_data.color, sun_data.energy, sun_data.angle = col, energy, math.radians(3)
    sun = bpy.data.objects.new("sun", sun_data)
    bpy.context.scene.collection.objects.link(sun)
    sun.rotation_euler = (math.radians(rx), 0, math.radians(rz))
    world = bpy.data.worlds.new("world")
    bpy.context.scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes["Background"]
    # vertical gradient sky: horizon colour near the ground, zenith overhead
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    ramp.color_ramp.elements[0].position = 0.0     # Generated.z of the world = view direction z (-1..1)
    ramp.color_ramp.elements[0].color = (*hor, 1)
    ramp.color_ramp.elements[1].position = 0.38
    ramp.color_ramp.elements[1].color = (*zen, 1)
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = sky_str
    bpy.context.scene["ook_haze"] = (*hor, fog_d)
    return sun


def atmosphere(start=25.0, end=None):
    """Aerial perspective: blend every surface toward the horizon colour with camera distance.

    Cheap (no volumes, works in EEVEE and Cycles) and gives the hazy depth the reference has.
    Call after all objects exist. Density from the lighting preset sets how far the haze reaches.
    """
    h = bpy.context.scene.get("ook_haze")
    if not h or h[3] <= 0:
        return
    col, dens = h[:3], h[3]
    end = end or (start + 1.0 / dens * 0.35)
    for m in bpy.data.materials:
        if not m.use_nodes or m.get("ook_hazed"):
            continue
        nt = m.node_tree
        out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
        if not out or not out.inputs["Surface"].links:
            continue
        src = out.inputs["Surface"].links[0].from_socket
        cam = nt.nodes.new("ShaderNodeCameraData")
        rng = nt.nodes.new("ShaderNodeMapRange")
        rng.inputs["From Min"].default_value = start
        rng.inputs["From Max"].default_value = end
        rng.inputs["To Max"].default_value = 0.6
        emi = nt.nodes.new("ShaderNodeEmission")
        emi.inputs["Color"].default_value = (*col, 1)
        mix = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(cam.outputs["View Distance"], rng.inputs["Value"])
        nt.links.new(rng.outputs["Result"], mix.inputs["Fac"])
        nt.links.new(src, mix.inputs[1])
        nt.links.new(emi.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs["Surface"])
        m["ook_hazed"] = True


def point_light(name, loc, color, energy=500, radius=0.5):
    d = bpy.data.lights.new(name, "POINT")
    d.color, d.energy, d.shadow_soft_size = color, energy, radius
    ob = bpy.data.objects.new(name, d)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    return ob


# ---------------------------------------------------------------- camera
def camera(preset, f0, f1, start, end=None, target=(0, 0, 0), target_end=None, lens=28, shake=0.0, fstop=None):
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
    if fstop:  # shallow depth of field, focused on the tracked target
        cd.dof.use_dof = True
        cd.dof.focus_object = tgt
        cd.dof.aperture_fstop = fstop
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
