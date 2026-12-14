"""Interior sets and set dressing for the pilot. Built from ook primitives, so they share the look.

Every interior is an open-front room: floor, back wall, two side walls, a ceiling strip. The camera
sits on the open -y side. Rooms bring their own practical lights so a shot spec stays short.
Coordinates: room origin at floor centre, back wall at +y.
"""
import math
import random

import bpy

import ook
from ook import box, cone, ico, empty, text, mat, pal


def area_light(name, loc, rot, color, energy, size=2.0):
    d = bpy.data.lights.new(name, "AREA")
    d.color, d.energy, d.size = color, energy, size
    ob = bpy.data.objects.new(name, d)
    bpy.context.scene.collection.objects.link(ob)
    ob.location, ob.rotation_euler = loc, rot
    return ob


def room(name, w, d, h, wall, floor, ceiling=True):
    root = empty(name)
    box(name + "_floor", (w + 0.4, d + 0.4, 0.2), (0, 0, -0.1), floor, root)
    box(name + "_back", (w + 0.4, 0.2, h), (0, d / 2 + 0.1, h / 2), wall, root)
    for s in (-1, 1):
        box(f"{name}_side{s}", (0.2, d + 0.4, h), (s * (w / 2 + 0.1), 0, h / 2), wall, root)
    if ceiling:
        box(name + "_ceil", (w + 0.4, d * 0.7, 0.2), (0, d * 0.15, h + 0.1), wall, root)
    # skirting + ceiling beams for low-poly detail
    beam = mat("beam", (0.24, 0.13, 0.07), 0.8)
    box(name + "_skirt", (w, 0.08, 0.18), (0, d / 2 - 0.04, 0.09), beam, root)
    for x in (-w / 3, 0, w / 3):
        box(f"{name}_beam{x:.1f}", (0.22, d, 0.22), (x, 0, h - 0.11), beam, root)
    return root


def window(name, loc, size, glow=(1.0, 0.86, 0.62), emit=6.0, parent=None):
    """Bright window pane on a wall (+cross bars). The pane is emissive: the 'outside' is daylight."""
    trim = mat("trim", (0.97, 0.97, 0.95), 0.6)
    w, h = size
    box(name + "_frame", (w + 0.16, 0.08, h + 0.16), loc, trim, parent)
    box(name + "_pane", (w, 0.1, h), loc, mat(name + "_glow", glow, 0.5, emit=emit), parent)
    x, y, z = loc
    box(name + "_barv", (0.06, 0.12, h), (x, y - 0.01, z), trim, parent)
    box(name + "_barh", (w, 0.12, 0.06), (x, y - 0.01, z), trim, parent)


def note(name, body, loc, rot=(math.pi / 2, 0, 0), size=(0.7, 0.5), text_size=0.07, parent=None):
    paper = mat("paper", (0.95, 0.92, 0.82), 0.9)
    root = empty(name, loc, parent)
    root.rotation_euler = rot
    box(name + "_sheet", (size[0], size[1], 0.01), (0, 0, 0), paper, root)
    text(name + "_txt", body, text_size, (0, 0, 0.008), (0, 0, 0), mat("ink", (0.06, 0.05, 0.05)), root)
    box(name + "_tape", (0.16, 0.05, 0.012), (0, size[1] / 2 - 0.02, 0.006), mat("tape", (0.95, 0.85, 0.4)), root)
    return root


def table(name, loc, top=(1.8, 1.0), h=0.85, parent=None, wood=(0.55, 0.36, 0.2)):
    m = mat(name + "_wood", wood, 0.7)
    root = empty(name, loc, parent)
    box(name + "_top", (top[0], top[1], 0.08), (0, 0, h), m, root, 0.01)
    for sx in (-1, 1):
        for sy in (-1, 1):
            box(f"{name}_leg{sx}{sy}", (0.08, 0.08, h), (sx * (top[0] / 2 - 0.1), sy * (top[1] / 2 - 0.1), h / 2), m, root)
    return root


def chair(name, loc, rot_z=0.0, parent=None):
    m = mat("chair_wood", (0.45, 0.28, 0.15), 0.75)
    root = empty(name, loc, parent)
    root.rotation_euler[2] = rot_z
    box(name + "_seat", (0.5, 0.5, 0.06), (0, 0, 0.5), m, root)
    box(name + "_back", (0.5, 0.06, 0.6), (0, 0.22, 0.83), m, root)
    for sx in (-1, 1):
        for sy in (-1, 1):
            box(f"{name}_leg{sx}{sy}", (0.05, 0.05, 0.5), (sx * 0.2, sy * 0.2, 0.25), m, root)
    return root


def candle(name, loc, parent=None, energy=60):
    wax = mat("wax", (0.96, 0.93, 0.85), 0.6)
    flame = mat("flame", (1.0, 0.62, 0.2), 0.5, emit=30)
    root = empty(name, loc, parent)
    cone(name + "_holder", 0.1, 0.12, 0.03, 10, (0, 0, 0.015), mat("brass", (0.8, 0.6, 0.25), 0.35), root)
    cone(name + "_wax", 0.035, 0.035, 0.2, 8, (0, 0, 0.13), wax, root)
    ico(name + "_flame", 0.025, 1, (0, 0, 0.26), flame, root).scale = (1, 1, 1.8)
    lt = ook.point_light(name + "_light", (0, 0, 0), (1.0, 0.65, 0.35), energy, 0.05)
    lt.parent = root
    lt.location = (0, 0, 0.32)
    return root


# ---------------------------------------------------------------- bakery
def bakery(bible):
    """Tomas's bakery: warm plaster walls, brick oven with a glowing mouth, counter of loaves,
    and the mirror with the morning note."""
    room("bakery", 7, 5, 3.2, mat("plaster_warm", (0.93, 0.80, 0.62), 0.9), mat("tiles", (0.55, 0.32, 0.22), 0.8))
    brick = mat("brick", (0.55, 0.25, 0.18))
    # oven on the right wall
    box("oven_body", (2.0, 1.6, 2.0), (2.3, 1.4, 1.0), brick, None, 0.03)
    box("oven_mouth", (0.9, 0.1, 0.6), (2.3, 0.58, 1.05), mat("oven_glow", (1.0, 0.45, 0.12), 0.5, emit=12))
    box("oven_door", (1.0, 0.06, 0.08), (2.3, 0.55, 0.72), mat("iron", (0.12, 0.12, 0.13), 0.5))
    cone("oven_flue", 0.3, 0.25, 1.4, 8, (2.3, 1.6, 2.7), brick)
    ook.point_light("oven_light", (2.3, 0.2, 1.1), (1.0, 0.5, 0.2), 120, 0.3)
    # counter with loaves
    wood = mat("counter_wood", (0.48, 0.3, 0.16), 0.75)
    box("counter", (2.6, 0.8, 0.95), (-1.6, 0.9, 0.475), wood, None, 0.02)
    crust = [mat("crust1", (0.78, 0.48, 0.18), 0.8), mat("crust2", (0.66, 0.38, 0.14), 0.8)]
    rnd = random.Random(4)
    for i in range(7):
        b = ico(f"loaf{i}", 0.16, 2, (-2.7 + i * 0.36, 0.9 + rnd.uniform(-0.2, 0.2), 1.05), crust[i % 2])
        b.scale = (1.5, 1.0, 0.7)
        for p in b.data.polygons:
            p.use_smooth = True
    # shelves of flour sacks on the back wall
    for i in range(3):
        box(f"shelf{i}", (2.4, 0.4, 0.06), (-1.6, 2.3, 1.6 + i * 0.55), wood)
        for k in range(4):
            box(f"sack{i}{k}", (0.4, 0.3, 0.42), (-2.5 + k * 0.6, 2.3, 1.84 + i * 0.55), mat("sack", (0.9, 0.85, 0.7)), None, 0.05)
    # mirror + note on the left wall (faces +x)
    frame = mat("mirror_frame", (0.35, 0.22, 0.12), 0.6)
    glass = mat("mirror", (0.85, 0.9, 0.95), 0.05)
    mr = empty("mirror", (-3.45, -0.6, 1.75))
    box("mirror_frame", (0.06, 1.0, 1.3), (0, 0, 0), frame, mr)
    box("mirror_glass", (0.07, 0.86, 1.16), (0.01, 0, 0), glass, mr)
    note("bake_note", "YOU'RE A BAKER.\nTHE OVEN IS HOT.", (-3.39, -0.6, 1.95), (math.pi / 2, 0, math.pi / 2), (0.62, 0.34), 0.06)
    window("bake_win", (0.2, 2.49, 1.8), (1.2, 1.0))
    area_light("bake_fill", (0, -3.5, 2.8), (math.radians(70), 0, 0), (1.0, 0.92, 0.8), 260, 4)


# ---------------------------------------------------------------- Hale kitchen
def kitchen(bible):
    room("kitchen", 6, 4.5, 3.0, mat("plaster_blue", (0.70, 0.82, 0.88), 0.9), mat("planks", (0.62, 0.42, 0.24), 0.8))
    table("k_table", (0, 0.4, 0), (1.8, 1.0), wood=(0.6, 0.4, 0.22))
    chair("k_chair_l", (-0.75, 0.4, 0), math.pi / 2)
    chair("k_chair_r", (0.75, 0.4, 0), -math.pi / 2)
    window("k_win", (0, 2.24, 1.7), (1.4, 1.1), (1.0, 0.92, 0.75), 7)
    # dresser with plates on the back wall
    wood = mat("dresser", (0.36, 0.5, 0.45), 0.7)
    box("dresser", (1.6, 0.5, 1.0), (-2.0, 1.9, 0.5), wood, None, 0.02)
    for i in range(4):
        cone(f"plate{i}", 0.18, 0.18, 0.03, 12, (-2.5 + i * 0.34, 1.95, 1.25), mat("plate", (0.95, 0.95, 0.92), 0.3)).rotation_euler = (math.pi / 2, 0, 0)
    pot = ico("pot", 0.25, 2, (2.0, 1.9, 0.25), mat("pot", (0.8, 0.3, 0.2), 0.6))
    pot.scale = (1, 1, 0.8)
    ook.notebook_prop("hale_book", loc=(0, 0.25, 0.9), page_text="YOU'RE MARRIED.\nYOU LOVE\nEACH OTHER.").rotation_euler = (-math.pi / 2, 0, 0)
    area_light("k_fill", (0, -3.0, 2.6), (math.radians(65), 0, 0), (1.0, 0.95, 0.88), 240, 4)
    area_light("k_window_light", (0, 2.0, 2.0), (math.radians(-70), 0, 0), (1.0, 0.9, 0.7), 120, 1.5)


# ---------------------------------------------------------------- stairwell inside the tower
def stairwell(bible, steps=40, height=11.0, radius=1.45):
    """Square stone shaft, wooden stairs spiralling up the walls, the bell rope down the middle,
    slit windows throwing dawn light. Origin at the shaft floor centre."""
    stone = mat("stone_in", [c * 0.85 for c in pal(bible, "stone")], 0.95)
    wood = mat("stair_wood", (0.5, 0.32, 0.17), 0.8)
    half = 2.2
    box("shaft_floor", (2 * half, 2 * half, 0.2), (0, 0, -0.1), stone)
    for i, (x, y, sx, sy) in enumerate(((0, half, 2 * half, 0.3), (0, -half, 2 * half, 0.3),
                                        (half, 0, 0.3, 2 * half), (-half, 0, 0.3, 2 * half))):
        box(f"shaft_wall{i}", (sx, sy, height + 2), (x, y, (height + 2) / 2), stone)
    for k in range(steps):
        a = k / steps * 2 * math.pi * 2.25
        z = k / steps * height
        st = box(f"step{k}", (1.2, 0.45, 0.12), (math.cos(a) * radius, math.sin(a) * radius, z), wood)
        st.rotation_euler[2] = a + math.pi / 2
    # slit windows (emissive) high on each wall
    glow = mat("slit_glow", (1.0, 0.85, 0.6), 0.5, emit=4)
    for i, (x, y, rz) in enumerate(((0, half - 0.14, 0), (half - 0.14, 0, math.pi / 2), (-half + 0.14, 0, math.pi / 2))):
        for z in (3.5, 8.0):
            box(f"slit{i}_{z}", (0.25, 0.05, 1.0), (x, y, z), glow).rotation_euler[2] = rz
    # rope from the belfry down the middle
    rope = mat("rope", (0.82, 0.68, 0.42), 0.9)
    cone("rope", 0.035, 0.035, height, 6, (0, 0, height / 2 + 0.8), rope)
    ico("rope_knot", 0.08, 1, (0, 0, 0.85), rope)
    # bright opening at the top (the belfry) and warm light falling in
    box("shaft_top", (2 * half, 2 * half, 0.1), (0, 0, height + 2.05), mat("sky_open", (0.85, 0.9, 1.0), 0.5, emit=1.5))
    area_light("shaft_sun", (0, 0, height + 1.5), (0, 0, 0), (1.0, 0.88, 0.7), 220, 3.5)
    ook.point_light("shaft_low", (0.8, -0.8, 2.5), (1.0, 0.75, 0.5), 150, 0.5)
    return [(math.cos(k / steps * 2 * math.pi * 2.25) * radius,
             math.sin(k / steps * 2 * math.pi * 2.25) * radius,
             k / steps * height + 0.06) for k in range(steps)]


# ---------------------------------------------------------------- archive under the bell
def archive(bible, desk=True):
    """Low stone room: shelves floor to ceiling, mustard notebooks with year plaques, a desk and
    candle, a ladder up to the hatch. The years run 1966 (founding) to 2026."""
    stone = mat("stone_in", [c * 0.85 for c in pal(bible, "stone")], 0.95)
    room("archive", 7, 6, 3.4, stone, mat("flag", (0.42, 0.40, 0.40), 0.95), ceiling=False)
    box("archive_ceil", (7.4, 6.4, 0.2), (0, 0, 3.5), stone)
    box("hatch_hole", (1.0, 1.0, 0.22), (1.6, -1.0, 3.5), mat("hatch_light", (1.0, 0.9, 0.7), 0.5, emit=6))
    wood = mat("shelf_wood", (0.42, 0.26, 0.14), 0.8)
    covers = [mat("nb_c0", (0.90, 0.68, 0.15), 0.7), mat("nb_c1", (0.80, 0.58, 0.12), 0.7),
              mat("nb_c2", (0.95, 0.75, 0.25), 0.7), mat("nb_c3", (0.70, 0.45, 0.15), 0.7)]
    rnd = random.Random(9)
    year = 1966
    plaque = mat("plaque", (0.95, 0.92, 0.82), 0.8)
    ink = mat("ink", (0.06, 0.05, 0.05), 0.4)

    def shelf_unit(nm, x0, y0, along, length, rot):
        nonlocal year
        u = empty(nm, (x0, y0, 0))
        u.rotation_euler[2] = rot
        box(nm + "_back", (length, 0.05, 3.3), (0, 0.18, 1.65), wood, u)
        for lvl in range(6):
            z = 0.15 + lvl * 0.55
            box(f"{nm}_board{lvl}", (length, 0.4, 0.04), (0, 0, z), wood, u)
            x = -length / 2 + 0.06
            while x < length / 2 - 0.08:
                t = rnd.uniform(0.04, 0.07)
                hgt = rnd.uniform(0.3, 0.42)
                box(f"{nm}_b{lvl}_{x:.2f}", (t, 0.28, hgt), (x + t / 2, 0.02, z + 0.02 + hgt / 2),
                    covers[rnd.randrange(4)], u)
                x += t + 0.005
            if lvl in (1, 4):
                box(f"{nm}_pl{lvl}", (0.34, 0.02, 0.1), (0, -0.21, z + 0.02), plaque, u)
                text(f"{nm}_yr{lvl}", str(year), 0.07, (0, -0.225, z + 0.02), (math.pi / 2, 0, 0), ink, u)
                year += 4
        return u

    shelf_unit("shelfB", 0, 2.8, "x", 6.6, 0)
    shelf_unit("shelfL", -3.3, 0, "y", 5.4, math.pi / 2)
    shelf_unit("shelfR", 3.3, 0.3, "y", 4.6, -math.pi / 2)
    # ladder to the hatch
    for s in (-0.25, 0.25):
        box(f"ladder_rail{s}", (0.06, 0.06, 3.6), (1.6 + s, -1.3, 1.75), wood).rotation_euler[0] = -0.2
    for k in range(9):
        box(f"ladder_rung{k}", (0.5, 0.05, 0.05), (1.6, -1.3 - 0.07 * k + 0.25, 0.3 + k * 0.38), wood)
    if desk:
        table("a_desk", (-1.2, 0.6, 0), (1.4, 0.8), wood=(0.38, 0.24, 0.12))
        candle("a_candle", (-0.75, 0.75, 0.89), energy=80)
        for i in range(3):
            nb = box(f"desk_nb{i}", (0.36, 0.26, 0.04), (-1.5 + i * 0.05, 0.6 + i * 0.03, 0.91 + i * 0.04), covers[i])
            nb.rotation_euler[2] = 0.2 * i
    ook.point_light("archive_fill", (0, -2.0, 2.8), (1.0, 0.75, 0.5), 160, 1.0)
    area_light("hatch_beam", (1.6, -1.0, 3.3), (0, 0, 0), (1.0, 0.92, 0.75), 200, 0.9)


# ---------------------------------------------------------------- hoist (flashback S21)
def hoist(bible, loc, bell_z=(1.2, 7.5), f0=1, f1=150):
    """Wooden A-frame crane beside the tower lifting the new bell: the founders' day."""
    wood = mat("hoist_wood", (0.45, 0.3, 0.16), 0.8)
    rope = mat("rope", (0.82, 0.68, 0.42), 0.9)
    root = empty("hoist", loc)
    for s in (-1, 1):
        box(f"hoist_leg{s}", (0.3, 0.3, 10.5), (s * 1.6, 0, 5.0), wood, root).rotation_euler[1] = s * 0.16
    box("hoist_top", (4.0, 0.35, 0.35), (0, 0, 10.1), wood, root)
    piv = empty("hoist_bell", (0, 0, bell_z[0]), root)
    cone("hoist_bell_mesh", 1.1, 0.55, 1.8, 10, (0, 0, 0), mat("bronze", pal(bible, "bronze"), 0.35), piv)
    piv.keyframe_insert("location", frame=f0)
    piv.location.z = bell_z[1]
    piv.keyframe_insert("location", frame=f1)
    # rope from the top beam down to the bell, re-stretched each keyframe
    r = cone("hoist_rope", 0.04, 0.04, 1.0, 6, (0, 0, 0), rope, root)
    for f, z in ((f0, bell_z[0]), (f1, bell_z[1])):
        length = 10.0 - (z + 0.9)
        r.scale = (1, 1, length)
        r.location = (0, 0, z + 0.9 + length / 2)
        r.keyframe_insert("scale", frame=f)
        r.keyframe_insert("location", frame=f)
    # pull rope running to the crowd
    box("hoist_pull", (0.06, 9.0, 0.06), (0, -4.5, 5.0), rope, root).rotation_euler[0] = 0.95
    return root


# ---------------------------------------------------------------- villagers (crowds)
SHIRTS = [(0.8, 0.3, 0.25), (0.3, 0.5, 0.8), (0.4, 0.65, 0.3), (0.9, 0.75, 0.3), (0.6, 0.4, 0.7), (0.85, 0.85, 0.82)]
PANTS = [(0.2, 0.22, 0.3), (0.35, 0.28, 0.22), (0.25, 0.3, 0.25), (0.3, 0.3, 0.32)]
HAIRS = [(0.12, 0.08, 0.06), (0.45, 0.28, 0.12), (0.85, 0.65, 0.3), (0.6, 0.6, 0.62), (0.7, 0.25, 0.1)]


def villager_spec(bible, i):
    """Add a generated background villager to the bible's characters and return its id.
    Seeded by index, so villager 7 looks the same in every shot."""
    rnd = random.Random(1000 + i)
    cid = f"villager{i:02d}"
    bible["characters"][cid] = {
        "role": "background villager", "scale": rnd.uniform(0.95, 1.12),
        "skin": rnd.choice(["skin", "skin", "skin_dark"]),
        "hair": {"style": rnd.choice(["short", "bob", "bun"]), "color": rnd.choice(HAIRS)},
        "shirt": rnd.choice(SHIRTS), "pants": rnd.choice(PANTS), "shoes": (0.2, 0.15, 0.12),
        "accessory": rnd.choice([None, None, "scarf", "glasses"]), "accessory_color": rnd.choice(SHIRTS),
    }
    return cid
