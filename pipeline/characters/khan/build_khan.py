"""Procedural low-poly PS2-style 'modern Khan' character.
Run: python build_khan.py OUTDIR
Produces khan.blend, khan.glb and raw renders.
"""
import bpy, bmesh, math, sys, os
import numpy as np
from mathutils import Vector, Matrix

OUT = sys.argv[-1] if len(sys.argv) > 1 else "/tmp/khan_out"
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(7)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# ---------------------------------------------------------------- textures
def make_image(name, arr):
    """arr: HxWx3 float 0..1, row 0 = bottom (Blender convention)."""
    h, w, _ = arr.shape
    img = bpy.data.images.new(name, w, h, alpha=False)
    rgba = np.concatenate([arr, np.ones((h, w, 1))], axis=2).astype(np.float32)
    img.pixels.foreach_set(rgba.ravel())
    img.pack()
    return img

def hexc(h):
    h = h.lstrip('#')
    return np.array([int(h[i:i+2], 16) / 255 for i in (0, 2, 4)]) ** 2.2  # to linear

def noise_tex(w, h, base, amp=0.08, streak=False):
    n = rng.normal(0, 1, (h, w, 1))
    if streak:  # vertical fabric folds, hand-painted feel
        cols = np.cumsum(rng.normal(0, 1, w)); cols = (cols - cols.mean()) / (cols.std() + 1e-6)
        n = n * 0.5 + cols[None, :, None] * 0.9
    arr = base[None, None, :] * (1 + amp * n)
    return np.clip(arr, 0, 1)

# Mongolian "alkhan hee" (hammer / key) meander tile, 16x8 pixels
HAMMER = [
    "################",
    "#..............#",
    "#.####..####...#",
    "#.#..#..#..#...#",
    "#.#..####..#...#",
    "#.#........#...#",
    "#.##########...#",
    "################",
]
def band_tex(w, h, bg, fg, tile=HAMMER, edge=None):
    arr = noise_tex(w, h, bg, 0.06)
    th, tw = len(tile), len(tile[0])
    y0 = (h - th) // 2
    for y in range(th):
        for x in range(w):
            if tile[th - 1 - y][x % tw] == '#':
                arr[y0 + y, x] = fg * (0.9 + 0.2 * rng.random())
    if edge is not None:
        arr[0:1, :] = edge; arr[h-1:h, :] = edge
    return arr

def ulzii_tex(s, bg, fg):
    """Endless knot (ulzii) approximation on a small square, for the buckle."""
    arr = noise_tex(s, s, bg, 0.05)
    yy, xx = np.mgrid[0:s, 0:s] / (s - 1) * 2 - 1
    r = np.sqrt(xx**2 + yy**2)
    ring = (np.abs(r - 0.82) < 0.08)
    lattice = ((np.abs((xx + yy) * 2.2 % 1 - 0.5) < 0.12) | (np.abs((xx - yy) * 2.2 % 1 - 0.5) < 0.12)) & (np.abs(xx) + np.abs(yy) < 0.62)
    m = ring | lattice
    arr[m] = fg
    return arr

def face_tex(w=128, h=128):
    """Cylindrical-UV face paint. u=0.5 is the front (-Y). v=0 chin, v=1 crown."""
    skin = hexc('#8a6247')
    arr = noise_tex(w, h, skin, 0.05)
    def paint(u0, u1, v0, v1, col, a=1.0):
        x0, x1 = int(u0 * w), int(u1 * w); y0, y1 = int(v0 * h), int(v1 * h)
        arr[y0:y1, x0:x1] = arr[y0:y1, x0:x1] * (1 - a) + col * a
    dark = hexc('#1a120d'); hair = hexc('#0f0c0b')
    # cheekbone highlight and hollow cheeks (hand painted shading)
    for s in (-1, 1):
        paint(0.5 + s*0.07 - 0.035, 0.5 + s*0.07 + 0.035, 0.50, 0.56, hexc('#c08a5e'), 0.6)
        paint(0.5 + s*0.08 - 0.03, 0.5 + s*0.08 + 0.03, 0.30, 0.45, hexc('#7a5236'), 0.45)
    # eyes: narrow dark slits with a hint of white, slight upward tilt
    for s in (-1, 1):
        cx = 0.5 + s * 0.055
        paint(cx - 0.035, cx + 0.035, 0.585, 0.605, dark)
        paint(cx - 0.012, cx + 0.012, 0.588, 0.602, hexc('#d9cbb5'), 0.35)
        paint(cx - 0.006, cx + 0.006, 0.588, 0.602, hexc('#050403'))
        # heavy brows, angled down toward the nose (stern)
        for i in range(10):
            t = i / 9
            u = cx - s * 0.04 + s * 0.08 * t
            v = 0.635 + 0.018 * t
            paint(u - 0.006, u + 0.006, v, v + 0.022, hair)
        # eye-socket shadow
        paint(cx - 0.04, cx + 0.04, 0.605, 0.63, hexc('#6b4630'), 0.5)
    # nose shadow and nostrils
    paint(0.49, 0.51, 0.45, 0.6, hexc('#7d5539'), 0.35)
    paint(0.475, 0.525, 0.43, 0.45, hexc('#4a3021'), 0.7)
    # mouth line
    paint(0.465, 0.535, 0.335, 0.348, hexc('#3b2219'))
    # mustache shadow and goatee painted under the geometry
    paint(0.455, 0.545, 0.35, 0.42, hair, 0.85)
    paint(0.47, 0.53, 0.0, 0.31, hair, 0.9)
    paint(0.43, 0.57, 0.0, 0.2, hair, 0.55)  # stubble jaw
    # hairline / temples
    paint(0.0, 1.0, 0.80, 1.0, hair)
    paint(0.0, 0.32, 0.55, 1.0, hair); paint(0.68, 1.0, 0.55, 1.0, hair)
    # faint scar on left cheek
    for i in range(8):
        u = 0.585 + i * 0.006; v = 0.53 - i * 0.012
        paint(u, u + 0.006, v, v + 0.012, hexc('#c99a75'), 0.6)
    return arr

# ---------------------------------------------------------------- materials
def mat_img(name, arr, rough=0.8, metal=0.0, emit=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes['Principled BSDF']
    tex = nt.nodes.new('ShaderNodeTexImage')
    tex.image = make_image(name + '_tex', arr)
    tex.interpolation = 'Closest'  # crunchy low-res texels
    nt.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = rough
    bsdf.inputs['Metallic'].default_value = metal
    bsdf.inputs['Specular IOR Level'].default_value = 0.5 if metal > 0.5 else 0.12
    return m

M = {}
M['coat'] = mat_img('coat', noise_tex(64, 64, hexc('#17171a'), 0.18, streak=True), 0.75)
M['trousers'] = mat_img('trousers', noise_tex(32, 32, hexc('#2c2d30'), 0.12, streak=True), 0.85)
M['boots'] = mat_img('boots', noise_tex(32, 32, hexc('#0d0b0a'), 0.25), 0.45)
M['skin'] = mat_img('skin', noise_tex(32, 32, hexc('#8a6247'), 0.06), 0.7)
M['face'] = mat_img('face', face_tex(), 0.7)
M['hair'] = mat_img('hair', noise_tex(32, 32, hexc('#0b0909'), 0.3, streak=True), 0.9)
M['trim'] = mat_img('trim', band_tex(64, 12, hexc('#1c1a18'), hexc('#8a6a32'), edge=hexc('#4a1a16')), 0.7, 0.0)
M['belt'] = mat_img('belt', band_tex(64, 12, hexc('#3a2416'), hexc('#8f8a80'), edge=hexc('#24160d')), 0.5, 0.2)
M['silver'] = mat_img('silver', ulzii_tex(32, hexc('#8c8a86'), hexc('#3a3835')), 0.35, 0.9)
M['metal'] = mat_img('metal', noise_tex(8, 8, hexc('#7d7b77'), 0.1), 0.35, 0.9)

# ---------------------------------------------------------------- geometry helpers
parts = []

def new_obj(name, bm, mats):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    for m in mats:
        me.materials.append(M[m])
    for p in me.polygons:
        p.use_smooth = False
    ob = bpy.data.objects.new(name, me)
    scene.collection.objects.link(ob)
    parts.append(ob)
    return ob

def lathe(name, rings, n, mat, cap_top=False, cap_bot=False, u_front=0.5, transform=None, v_range=None):
    """rings: list of (z, rx, ry, dy). Builds n-sided rings, cylindrical UVs.
    u=0.5 faces -Y (front)."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new('UVMap')
    grid = []
    for (z, rx, ry, dy) in rings:
        row = []
        for i in range(n):
            a = -math.pi / 2 + 2 * math.pi * (i / n - (u_front - 0.5))  # i=0 at front
            a = 2 * math.pi * i / n - math.pi / 2 - math.pi  # start at back so front is u=.5
            row.append(bm.verts.new((rx * math.cos(a), ry * math.sin(a) + dy, z)))
        grid.append(row)
    zs = [r[0] for r in rings]
    z0, z1 = (min(zs), max(zs)) if v_range is None else v_range
    for j in range(len(rings) - 1):
        for i in range(n):
            i2 = (i + 1) % n
            f = bm.faces.new((grid[j][i], grid[j][i2], grid[j + 1][i2], grid[j + 1][i]))
            for lp in f.loops:
                vi = grid[j].index(lp.vert) if lp.vert in grid[j] else grid[j + 1].index(lp.vert)
                jj = j if lp.vert in grid[j] else j + 1
                u = vi / n
                if lp.vert in (grid[j][i2], grid[j + 1][i2]) and i2 == 0:
                    u = 1.0
                lp[uv].uv = (u, (rings[jj][0] - z0) / (z1 - z0 + 1e-9))
    if cap_bot:
        bm.faces.new(list(reversed(grid[0])))
    if cap_top:
        bm.faces.new(grid[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if transform is not None:
        bmesh.ops.transform(bm, matrix=transform, verts=bm.verts)
    return new_obj(name, bm, [mat])

def box(name, center, size, mat, rot=None):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bm.loops.layers.uv.new('UVMap')
    S = Matrix.Diagonal((*size, 1.0))
    T = Matrix.Translation(center) @ (rot.to_4x4() if rot else Matrix()) @ S
    bmesh.ops.transform(bm, matrix=T, verts=bm.verts)
    uvl = bm.loops.layers.uv.active
    for f in bm.faces:
        for k, lp in enumerate(f.loops):
            lp[uvl].uv = ((0, 0), (1, 0), (1, 1), (0, 1))[k % 4]
    return new_obj(name, bm, [mat])

def poly_from(name, verts, faces, mat):
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new('UVMap')
    vs = [bm.verts.new(v) for v in verts]
    for f in faces:
        face = bm.faces.new([vs[i] for i in f])
        for k, lp in enumerate(face.loops):
            lp[uvl].uv = ((0, 0), (1, 0), (1, 1), (0, 1))[k % 4]
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return new_obj(name, bm, [mat])

def along(start, end):
    """Matrix mapping local +Z (0..1) to the segment start->end."""
    s, e = Vector(start), Vector(end)
    d = e - s
    rot = Vector((0, 0, 1)).rotation_difference(d.normalized()).to_matrix().to_4x4()
    return Matrix.Translation(s) @ rot @ Matrix.Diagonal((1, 1, d.length, 1))

# ---------------------------------------------------------------- body (190 cm)
H = 1.90
# boots
for s in (-1, 1):
    x = s * 0.105
    lathe(f'boot_shaft_{s}', [(0.06, .062, .07, -0.01), (0.20, .058, .062, 0), (0.30, .06, .062, 0)], 8, 'boots', cap_top=False)
    bpy.data.objects[f'boot_shaft_{s}'].location.x = x
    # foot: tapered box with toe cap
    v = [(-.055, -.17, 0), (.055, -.17, 0), (.06, .09, 0), (-.06, .09, 0),
         (-.045, -.15, .07), (.045, -.15, .07), (.06, .08, .11), (-.06, .08, .11),
         (-.05, -.20, 0.0), (.05, -.20, 0.0), (.04, -.195, .045), (-.04, -.195, .045)]
    f = [(0, 1, 2, 3), (4, 7, 6, 5), (3, 2, 6, 7), (1, 9, 10, 5), (0, 4, 11, 8), (8, 11, 10, 9), (8, 9, 1, 0), (11, 4, 5, 10), (1, 5, 6, 2), (0, 3, 7, 4)]
    o = poly_from(f'boot_foot_{s}', [(a + x, b, c) for a, b, c in v], f, 'boots')
    # sole
    box(f'sole_{s}', (x, -0.055, 0.012), (0.13, 0.30, 0.024), 'boots')

# trousers (visible below the coat hem)
for s in (-1, 1):
    o = lathe(f'leg_{s}', [(0.27, .066, .068, 0), (0.50, .075, .078, 0), (0.75, .085, .09, 0), (0.98, .10, .10, 0)], 7, 'trousers')
    o.location.x = s * 0.105

# coat body (deel silhouette): shoulders -> flared skirt to mid-shin
coat_rings = [
    (0.36, .30, .21, 0.0),   # hem
    (0.62, .265, .18, 0.0),
    (0.92, .215, .15, 0.0),  # hips
    (1.04, .185, .128, 0.0), # waist (belt)
    (1.22, .20, .135, 0.0),
    (1.40, .225, .145, 0.0), # chest
    (1.52, .235, .13, 0.0),  # shoulder line
    (1.575, .17, .105, 0.0),
    (1.60, .085, .08, 0.0),  # neck opening
]
lathe('coat', coat_rings, 10, 'coat')
# coat hem border band with hammer pattern
lathe('coat_hem', [(0.355, .305, .215, 0), (0.43, .292, .205, 0)], 10, 'trim')
# collar: standing mandarin-style collar with pattern
lathe('collar', [(1.585, .09, .085, 0.0), (1.665, .082, .078, 0.0)], 10, 'trim')
# belt with Mongolian pattern, plus ulzii buckle
lathe('belt', [(1.00, .19, .133, 0), (1.085, .19, .133, 0)], 10, 'belt')
lathe('buckle', [(0, .045, .045, 0), (0.018, .042, .042, 0)], 8, 'silver', cap_top=True,
      transform=Matrix.Translation((0, -0.135, 1.0425)) @ Matrix.Rotation(math.radians(90), 4, 'X'))
# hanging belt tip, tactical strap
box('belt_tip', (0.07, -0.128, 0.99), (0.035, 0.012, 0.09), 'belt')

# diagonal deel closure flap: collar -> right armpit -> down to belt (character's right = -X)
flap = [(-0.01, -0.092, 1.6), (0.02, -0.093, 1.597), (-0.165, -0.147, 1.43), (-0.138, -0.153, 1.43),
        (-0.165, -0.147, 1.43), (-0.138, -0.153, 1.43), (-0.176, -0.135, 1.09), (-0.15, -0.14, 1.09)]
poly_from('closure_a', [flap[0], flap[1], flap[3], flap[2]], [(0, 1, 2, 3)], 'trim')
poly_from('closure_b', [flap[4], flap[5], flap[7], flap[6]], [(0, 1, 2, 3)], 'trim')
# metal knot buttons along the closure
for p in [(-0.035, -0.118, 1.52), (-0.11, -0.148, 1.445), (-0.16, -0.147, 1.30), (-0.16, -0.142, 1.17)]:
    lathe('button', [(0, .012, .012, 0), (0.012, .012, .012, 0)], 6, 'metal', cap_top=True, cap_bot=True,
          transform=Matrix.Translation(p) @ Matrix.Rotation(math.radians(90), 4, 'X'))
# small chest plate / tactical shoulder tabs
for s in (-1, 1):
    pass  # box(f'epaulette_{s}', (s * 0.19, 0.0, 1.535), (0.10, 0.11, 0.018), 'coat',
        # rot=Matrix.Rotation(math.radians(-s * 14), 3, 'Y'))
    # box(f'epaulette_pin_{s}', (s * 0.215, -0.04, 1.535), (0.018, 0.018, 0.024), 'metal')

# arms in A-pose (~42 deg from vertical): long deel sleeves with patterned cuffs
for s in (-1, 1):
    sh = Vector((s * 0.215, 0.0, 1.50))
    ang = math.radians(40)
    dirv = Vector((s * math.sin(ang), 0.02, -math.cos(ang)))
    elbow = sh + dirv * 0.31
    wrist = elbow + Vector((s * math.sin(math.radians(34)), -0.06, -math.cos(math.radians(34)))).normalized() * 0.27
    # upper arm sleeve
    lathe(f'sleeve_up_{s}', [(0, .072, .072, 0), (0.55, .065, .066, 0), (1.0, .06, .062, 0)], 7, 'coat',
          transform=along(sh, elbow))
    lathe(f'sleeve_lo_{s}', [(0, .06, .062, 0), (0.75, .062, .064, 0), (1.0, .066, .068, 0)], 7, 'coat',
          transform=along(elbow, wrist))
    cuff_end = wrist + (wrist - elbow).normalized() * 0.07
    lathe(f'cuff_{s}', [(0, .068, .07, 0), (1.0, .069, .071, 0)], 7, 'trim', transform=along(wrist - (wrist - elbow).normalized() * 0.01, cuff_end))
    # hand: palm box + thumb, slightly cupped
    hdir = (wrist - elbow).normalized()
    hand_c = cuff_end + hdir * 0.075
    rot = Vector((0, 0, -1)).rotation_difference(hdir).to_matrix()
    box(f'hand_{s}', hand_c, (0.035, 0.085, 0.15), 'skin', rot=rot)
    box(f'thumb_{s}', hand_c + Vector((-s * 0.0, -0.05, 0.03)), (0.025, 0.03, 0.07), 'skin', rot=rot)
    # silver ring
    box(f'ring_{s}', hand_c + hdir * 0.04 + Vector((0, -0.04, 0)), (0.04, 0.012, 0.014), 'metal', rot=rot) if s == 1 else None
    # metal bracelet on left wrist
    if s == -1:
        lathe('bracelet', [(0, .05, .05, 0), (1, .05, .05, 0)], 7, 'metal', transform=along(cuff_end, cuff_end + hdir * 0.02))

# neck
lathe('neck', [(1.58, .058, .06, 0.005), (1.70, .055, .058, 0.0)], 8, 'skin')

# head: 12-sided lathe, chin->crown, sculpted rings for jaw & cheekbones
head_rings = [
    # z,     rx,   ry,   dy
    (1.655, .030, .028, -0.072),  # chin point
    (1.675, .058, .055, -0.045),  # jaw front
    (1.70,  .078, .085, -0.015),  # jaw angle (strong)
    (1.735, .086, .095, -0.005),  # cheek low
    (1.765, .092, .098, 0.0),     # cheekbones (widest)
    (1.80,  .088, .100, 0.004),   # eyes/brow
    (1.835, .086, .102, 0.006),   # forehead
    (1.87,  .074, .090, 0.012),
    (1.895, .045, .056, 0.018),
    (1.905, .012, .012, 0.02),    # crown
]
head = lathe('head', head_rings, 12, 'face', cap_top=True, cap_bot=True)
# flatten the face front a little and push the brow ridge forward (angular PS2 face)
me = head.data
for v in me.vertices:
    if v.co.y < -0.06 and 1.78 < v.co.z < 1.82:
        v.co.y -= 0.006
    if v.co.y < -0.075 and 1.70 < v.co.z < 1.77:
        v.co.y += 0.004
# nose wedge
nose = [(0, -0.112, 1.745), (-0.017, -0.098, 1.742), (0.017, -0.098, 1.742), (0, -0.103, 1.792), (0, -0.092, 1.795)]
poly_from('nose', nose, [(0, 1, 3), (0, 3, 2), (1, 2, 0), (1, 4, 3), (2, 3, 4)], 'skin')
# ears
for s in (-1, 1):
    poly_from(f'ear_{s}', [(s * .088, 0.0, 1.76), (s * .092, 0.02, 1.765), (s * .094, 0.02, 1.80), (s * .089, 0.0, 1.805)],
              [(0, 1, 2, 3)], 'skin')

# hair: cap that covers crown/back, swept back, plus braids and tied tail
hair_rings = [
    (1.74,  .092, .104, 0.012),
    (1.80,  .095, .108, 0.010),
    (1.845, .092, .108, 0.008),
    (1.88,  .079, .095, 0.012),
    (1.905, .05,  .062, 0.018),
    (1.918, .015, .015, 0.02),
]
cap = lathe('hair_cap', hair_rings, 12, 'hair', cap_top=True)
# delete the front faces of the cap (face is exposed below the hairline)
bm = bmesh.new(); bm.from_mesh(cap.data)
kill = [f for f in bm.faces if (f.calc_center_median().y < -0.03 and f.calc_center_median().z < 1.86) or (f.calc_center_median().y < 0.0 and f.calc_center_median().z < 1.79)]
bmesh.ops.delete(bm, geom=kill, context='FACES'); bm.to_mesh(cap.data); bm.free()
# tail tied at the back, hanging down between shoulders
lathe('hair_tail', [(0, .03, .025, 0), (0.4, .035, .028, 0), (1.0, .012, .012, 0)], 6, 'hair',
      transform=along((0, 0.10, 1.78), (0, 0.15, 1.45)))
box('hair_tie', (0, 0.112, 1.765), (0.05, 0.03, 0.025), 'metal')
# braids behind the ears hanging onto the chest (traditional)
for s in (-1, 1):
    top = Vector((s * 0.085, 0.03, 1.77)); mid = Vector((s * 0.11, -0.03, 1.60)); end = Vector((s * 0.12, -0.10, 1.40))
    lathe(f'braid_a_{s}', [(0, .022, .022, 0), (1, .02, .02, 0)], 5, 'hair', transform=along(top, mid))
    lathe(f'braid_b_{s}', [(0, .02, .02, 0), (0.85, .017, .017, 0), (1, .006, .006, 0)], 5, 'hair', transform=along(mid, end))
    box(f'braid_ring_{s}', end - (end - mid) * 0.18, (0.022, 0.022, 0.014), 'metal')

# mustache: long drooping wedges from upper lip past the mouth corners
for s in (-1, 1):
    poly_from(f'mustache_{s}', [(s * 0.003, -0.104, 1.733), (s * 0.03, -0.098, 1.728), (s * 0.044, -0.088, 1.69), (s * 0.038, -0.085, 1.665), (s * 0.02, -0.098, 1.718)],
              [(0, 1, 2, 3, 4)], 'hair')
# pointed beard (distinctive) from chin downward
beard = [(-0.032, -0.083, 1.69), (0.032, -0.083, 1.69), (0.026, -0.09, 1.655), (-0.026, -0.09, 1.655),
         (0.0, -0.095, 1.585), (-0.03, -0.055, 1.67), (0.03, -0.055, 1.67), (0, -0.06, 1.60)]
poly_from('beard', beard, [(0, 1, 2, 3), (3, 2, 4), (5, 0, 3), (1, 6, 2), (3, 4, 7, 5), (2, 6, 7, 4)], 'hair')

# ---------------------------------------------------------------- join into one mesh
for ob in parts:
    ob.select_set(True)
bpy.context.view_layer.objects.active = bpy.data.objects['coat']
bpy.ops.object.join()
khan = bpy.context.active_object
khan.name = 'Khan_PS2'
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
tris = sum(len(p.vertices) - 2 for p in khan.data.polygons)
print('TRIANGLES', tris)

# ---------------------------------------------------------------- export model
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, 'khan_ps2.glb'), export_format='GLB', use_selection=False)

# ---------------------------------------------------------------- render setup
world = bpy.data.worlds.new('W'); scene.world = world
world.use_nodes = True
world.node_tree.nodes['Background'].inputs['Color'].default_value = (0.006, 0.006, 0.008, 1)
world.node_tree.nodes['Background'].inputs['Strength'].default_value = 1.0

# dark floor with soft falloff
bpy.ops.mesh.primitive_plane_add(size=12, location=(0, 0, 0))
floor = bpy.context.active_object
fm = bpy.data.materials.new('floor'); fm.use_nodes = True
fm.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.008, 0.008, 0.009, 1)
fm.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = 0.9
floor.data.materials.append(fm)

def light(name, kind, loc, energy, color, size=1.0, target=(0, 0, 1.1)):
    ld = bpy.data.lights.new(name, kind); ld.energy = energy; ld.color = color
    if kind == 'AREA': ld.size = size
    if kind == 'SPOT': ld.spot_size = math.radians(40); ld.spot_blend = 0.6
    ob = bpy.data.objects.new(name, ld); scene.collection.objects.link(ob)
    ob.location = loc
    d = Vector(target) - Vector(loc)
    ob.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    return ob

light('key', 'AREA', (-1.8, -2.4, 3.0), 260, (1.0, 0.86, 0.7), 1.2)
light('rim', 'AREA', (1.6, 2.0, 2.6), 380, (0.6, 0.7, 1.0), 0.8)
light('fill', 'AREA', (2.5, -2.0, 1.2), 25, (0.7, 0.75, 0.9), 2.0)
light('pool', 'SPOT', (0, -0.6, 4.0), 120, (1.0, 0.9, 0.8), target=(0, 0, 0))

cam_d = bpy.data.cameras.new('cam'); cam_d.lens = 68
cam = bpy.data.objects.new('cam', cam_d); scene.collection.objects.link(cam); scene.camera = cam

scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.samples = 48
scene.cycles.use_denoising = True
scene.view_settings.view_transform = 'Standard'
scene.view_settings.look = 'None'
scene.render.film_transparent = False

def shoot(name, cam_loc, target=(0, 0, 0.98), res=(330, 440)):
    cam.location = cam_loc
    cam.rotation_euler = (Vector(target) - Vector(cam_loc)).to_track_quat('-Z', 'Y').to_euler()
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.render.resolution_percentage = 100
    scene.render.filepath = os.path.join(OUT, name)
    bpy.ops.render.render(write_still=True)

views = sys.argv[-2] if len(sys.argv) > 2 else 'all'
# three-quarter front hero
shoot('raw_34.png', (2.9, -3.6, 1.3))
if views == 'all':
    shoot('raw_front.png', (0, -4.8, 1.05))
    shoot('raw_side.png', (4.8, 0, 1.05))
    shoot('raw_back.png', (0, 4.8, 1.05))
    shoot('raw_face.png', (0.5, -1.25, 1.78), target=(0, 0, 1.72), res=(330, 330))

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, 'khan_ps2.blend'))
print('DONE', OUT)
