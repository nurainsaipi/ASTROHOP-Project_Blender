"""
ASTRO EXPLORER - 2.5D orbital platformer arena generator
Target: Blender 5.0.1 / UPBGE 0.50 (bpy)

Axes:  X = level progression, Z = height, Y = depth (camera looks along +Y).
Run:   Scripting workspace > Open this file > Run Script (Alt+P).

Safe to run repeatedly: only objects tagged by this script, inside its own
collections, are replaced. Nothing else in the .blend is deleted.

Collision rule: every solid object is VISIBLE (platform decks and obstacle
rocks). Everything decorative is a separate object set to NO_COLLISION.
"""

import math
import random

import bpy
import bmesh
from mathutils import Matrix, Vector, noise


# =====================================================================
# 1. CONFIGURATION  (edit these, then run the script again)
# =====================================================================

PLAYER_HEIGHT = 1.8
PLAYER_WIDTH = 0.8              # used by the jump validator

PLAYER_MAX_JUMP_HEIGHT = 2.6    # matched to UPBGE character physics
PLAYER_MAX_JUMP_DISTANCE = 4.8  # horizontal reach in a full running jump
GAP_SAFETY = 0.70               # hardest gap = 70% of max reach
RISE_SAFETY = 0.65              # hardest climb = 65% of max jump height

DEPTH_PLANE = 0.0               # Y of the gameplay plane
PLATFORM_THICKNESS = 0.6
PLATFORM_DEPTH = 3.2
PLATFORM_WIDTH_SMALL = 2.6
PLATFORM_WIDTH_MEDIUM = 4.8
PLATFORM_WIDTH_LARGE = 12.0
PLATFORM_SPACING = 1.0          # gap multiplier (0.8 easier, 1.1 harder; capped)
PLATFORM_HEIGHT_VARIATION = 1.0 # height-change multiplier (capped when climbing)
CHECKPOINT_HUB_WIDTH = 18.0     # minimum X width of the checkpoint areas
CHECKPOINT_HUB_DEPTH = 5.4      # Y depth of the checkpoint areas
LEVEL_LENGTH = 260.0            # balanced length across all 8 planet zones
LEVEL_DEPTH = 14.0              # how far back background rocks may go
ROCK_DENSITY = 0.7              # balanced for smooth UPBGE framerate
ORBITAL_DETAIL_DENSITY = 0.9    # rings, lights, mechanical details
PLANET_DEPTH = 2.2              # Y of visual planet spheres (close behind lane)
PLANET_CLEAR_RADIUS = 4.0       # background rocks avoid this circle (X-Z)

RANDOM_SEED = 7
CREATE_PREVIEW_LIGHTS = True
CREATE_PREVIEW_CAMERA = False


# =====================================================================
# 2. CONSTANTS
# =====================================================================

TAG = "astro_arena"
ROOT = "Arena_Orbital"
C_MAIN = "Arena_Main_Platforms"
C_FLOAT = "Arena_Floating_Platforms"
C_AST = "Arena_Asteroid_Platforms"
C_ORB = "Arena_Orbital_Structures"
C_ROCK = "Arena_Asteroid_Decorations"
C_SPACE = "Arena_Space_Details"
C_PLANET = "Arena_Planet_Markers"
C_CHECK = "Arena_Checkpoint_Markers"
SUB_COLLECTIONS = (C_MAIN, C_FLOAT, C_AST, C_ORB, C_ROCK, C_SPACE, C_PLANET, C_CHECK)

PLANETS = ("Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune")

# name: (hex, metallic, roughness, emission strength)
MATERIALS = {
    "deck":      ("#5F6B7A", 0.25, 0.55, 0.0),
    "deck_top":  ("#8793A6", 0.15, 0.60, 0.0),
    "struct":    ("#2C3656", 0.45, 0.45, 0.0),
    "metal":     ("#9AA3B5", 0.70, 0.35, 0.0),
    "yellow":    ("#FFC857", 0.05, 0.45, 0.5),
    "green":     ("#1D9E75", 0.10, 0.50, 0.35),
    "white":     ("#F4F6FA", 0.05, 0.40, 0.15),
    "cyan":      ("#5FE3F2", 0.00, 0.40, 1.0),
    "purple":    ("#8A6CD1", 0.20, 0.45, 0.7),
    "purple_dk": ("#4B3F7A", 0.20, 0.55, 0.0),
    "rock_blue": ("#586786", 0.00, 0.90, 0.0),
    "rock_dark": ("#3A4154", 0.00, 0.95, 0.0),
    "rock_mauve":("#6A5F83", 0.00, 0.90, 0.0),
    "rock_light":("#9CA4B8", 0.00, 0.85, 0.0),
    "thruster":  ("#FF9D45", 0.00, 0.40, 2.2),
}
ROCK_MATS = ("rock_blue", "rock_dark", "rock_mauve")


# =====================================================================
# 3. LEVEL DESIGN
# =====================================================================
# Each step is placed relative to the previous platform.
#   kind  : start small medium large elevated asteroid walkway final
#   w     : width multiplier of the type's base width
#   gap   : 0..1 fraction of the SAFE horizontal reach for that height change
#   rise  : fraction of the SAFE climb (negative = drop)
#   dir   : +1 jump to the right, -1 jump back to the left (switchback)

def S(kind, w=1.0, gap=0.5, rise=0.0, direction=1, **extra):
    d = dict(kind=kind, w=w, gap=gap, rise=rise, dir=direction)
    d.update(extra)
    return d


ZONES = [
    # 1 Mercury - Starting Orbital Station
    ("green", [S("start", 1.2)]),
    # 2 Venus - first floating challenge
    ("yellow", [
        S("small", 1.20, 0.45, 0.35), S("small", 0.95, 0.60, 0.55),
        S("medium", 0.95, 0.55, -0.45), S("small", 1.05, 0.75, 0.60),
        S("small", 0.85, 0.55, 0.45), S("large", 1.00, 0.65, -0.50, hub=True),
    ]),
    # 3 Earth - rocky asteroid area
    ("cyan", [
        S("asteroid", 1.45, 0.55, 0.20, hurdles=(0.56,)),
        S("asteroid", 0.78, 0.65, 0.85), S("asteroid", 0.85, 0.60, -1.40),
        S("asteroid", 1.80, 0.80, 0.00, hurdles=(0.50,), gap_rock=True),
        S("asteroid", 0.70, 0.60, 0.90), S("asteroid", 1.15, 0.55, 0.65),
    ]),
    # 4 Mars - ascending orbital stairs
    ("yellow", [
        S("elevated", 0.65, 0.35, 0.65), S("small", 1.00, 0.45, 0.70),
        S("medium", 0.92, 0.40, 0.65), S("small", 0.95, 0.65, 0.55),
        S("asteroid", 0.75, 0.40, 0.75), S("small", 1.00, 0.50, 0.80),
        S("large", 0.85, 0.45, 0.65, hub=True),
    ]),
    # 5 Jupiter - vertical challenge: drop down, then zig-zag up a tower
    ("purple", [
        S("small", 1.15, 0.50, -1.60), S("medium", 1.05, 0.50, -1.60),
        S("small", 0.90, 0.90, 0.95), S("elevated", 0.66, 0.15, 0.95),
        S("small", 0.90, 0.90, 0.95, -1), S("elevated", 0.60, 0.15, 0.95, -1),
        S("small", 0.90, 0.90, 0.95), S("large", 0.80, 0.45, 0.90),
    ]),
    # 6 Saturn - curved walkway and big resting station
    ("green", [
        S("walkway", 1.00, 0.45, -0.60), S("large", 1.45, 0.35, 0.00, hub=True),
    ]),
    # 7 Uranus - advanced platforming
    ("cyan", [
        S("small", 0.92, 0.60, 0.45), S("small", 0.85, 0.75, 0.60),
        S("asteroid", 0.72, 0.70, -0.90), S("small", 0.85, 0.80, 0.70),
        S("walkway", 0.60, 0.55, -0.30), S("small", 0.85, 0.85, -0.80),
        S("asteroid", 1.40, 0.70, 0.20, hurdles=(0.52,)),
        S("small", 0.85, 0.80, 0.80, gap_rock=True), S("elevated", 0.52, 0.80, 0.75),
        S("small", 0.85, 0.90, -0.40), S("large", 0.75, 0.70, 0.30),
    ]),
    # 8 Neptune - final destination
    ("purple", [
        S("elevated", 0.85, 0.50, 0.70), S("small", 1.00, 0.55, 0.80),
        S("elevated", 0.75, 0.50, 0.80), S("final", 1.75, 0.50, 0.75),
    ]),
]

BASE_WIDTH = {
    "start": "large", "large": "large", "final": "large", "walkway": "large",
    "medium": "medium", "elevated": "medium", "asteroid": "medium", "small": "small",
}
NAME_FOR = {
    "small": ("Platform_Small", C_FLOAT), "medium": ("Platform_Medium", C_FLOAT),
    "elevated": ("Platform_Elevated", C_FLOAT), "asteroid": ("Platform_Asteroid", C_AST),
    "large": ("Platform_Large", C_MAIN), "walkway": ("Platform_Walkway", C_MAIN),
    "start": ("Platform_Start", C_MAIN), "final": ("Platform_Final", C_MAIN),
}


# =====================================================================
# 4. JUMP MATHS AND LAYOUT
# =====================================================================

def reach_for(dz):
    """Horizontal distance coverable when landing dz higher than take-off
    (simple parabolic jump). Drops are not allowed to lengthen gaps."""
    h, d = PLAYER_MAX_JUMP_HEIGHT, PLAYER_MAX_JUMP_DISTANCE
    if dz <= 0:
        return d
    if dz >= h:
        return 0.0
    return 0.5 * d * (1.0 + math.sqrt(1.0 - dz / h))


def base_width(kind):
    return {"small": PLATFORM_WIDTH_SMALL, "medium": PLATFORM_WIDTH_MEDIUM,
            "large": PLATFORM_WIDTH_LARGE}[BASE_WIDTH[kind]]


def compute_layout(extra_large=0.0, switchback=True):
    plats, prev = [], None
    for zi, (accent, steps) in enumerate(ZONES):
        for step in steps:
            kind = step["kind"]
            width = base_width(kind) * step["w"]
            if step.get("hub"):
                width = max(width, CHECKPOINT_HUB_WIDTH)
            if kind in ("start", "large", "final"):
                width += extra_large
            if prev is None:
                x0, top, gap, dz = -width * 0.5, 0.0, 0.0, 0.0
            else:
                rf = step["rise"] * PLATFORM_HEIGHT_VARIATION
                rf = min(rf, 1.0)
                dz = rf * RISE_SAFETY * PLAYER_MAX_JUMP_HEIGHT
                frac = max(0.1, min(step["gap"] * PLATFORM_SPACING, 1.0))
                gap = frac * GAP_SAFETY * reach_for(dz)
                top = prev["top"] + dz
                d = step["dir"] if switchback else 1
                x0 = prev["x1"] + gap if d > 0 else prev["x0"] - gap - width
            p = dict(step, zone=zi, accent=accent, x0=x0, x1=x0 + width,
                     w_abs=width, top=top, gap_abs=gap, dz=dz,
                     arc=0.9 if kind == "walkway" else 0.0)
            if not switchback:
                p["dir"] = 1
            plats.append(p)
            prev = p
    return plats


def layout_with_length(switchback=True):
    plats = compute_layout(0.0, switchback)
    length = max(p["x1"] for p in plats) - min(p["x0"] for p in plats)
    n_large = sum(1 for p in plats if p["kind"] in ("start", "large", "final"))
    if length < LEVEL_LENGTH and n_large:
        plats = compute_layout((LEVEL_LENGTH - length) / n_large, switchback)
    return plats


def plan_level():
    """Build the layout and prove it. If your jump values are too small for the
    zone 5 zig-zag tower (not enough headroom), it becomes a straight climb."""
    for switchback in (True, False):
        plats = layout_with_length(switchback)
        obstacles = build_obstacles(plats)
        results = validate_route(plats, obstacles)
        if all(n for _, n in results):
            break
    if not switchback:
        print("NOTE: zone 5 built as a straight climb (zig-zag did not fit).")
    return plats, obstacles, results


def hurdle_size():
    return min(0.9, PLAYER_MAX_JUMP_HEIGHT * 0.32), 0.9   # height, width


def top_at(p, x):
    """Walkable height of platform p at world x."""
    if not p["arc"]:
        return p["top"]
    t = max(0.0, min(1.0, (x - p["x0"]) / p["w_abs"]))
    return p["top"] + p["arc"] * math.sin(math.pi * t)


def build_obstacles(plats):
    """Positions of solid rock obstacles, as boxes in the X-Z plane."""
    obs = []
    h, w = hurdle_size()
    for i, p in enumerate(plats):
        for f in p.get("hurdles", ()):
            cx = p["x0"] + p["w_abs"] * f
            obs.append(dict(kind="hurdle", owner=i, x0=cx - w / 2, x1=cx + w / 2,
                            z0=p["top"], z1=p["top"] + h))
        if p.get("gap_rock") and i > 0:
            q = plats[i - 1]
            cx = (q["x1"] + p["x0"]) * 0.5
            size = min(0.8, p["gap_abs"] * 0.4)
            z1 = min(q["top"], p["top"]) + 0.25
            obs.append(dict(kind="floating", owner=i, x0=cx - size / 2, x1=cx + size / 2,
                            z0=z1 - size, z1=z1))
    return obs


# =====================================================================
# 5. JUMP VALIDATOR  (2D simulation in the X-Z plane, no air double-jump)
# =====================================================================

def solid_boxes(plats, obstacles):
    boxes = []
    for p in plats:
        n = 10 if p["arc"] else 1
        step = p["w_abs"] / n
        for k in range(n):
            a = p["x0"] + k * step
            surf = min(top_at(p, a), top_at(p, a + step))
            boxes.append((a, a + step, p["top"] - PLATFORM_THICKNESS, surf))
    boxes += [(o["x0"], o["x1"], o["z0"], o["z1"]) for o in obstacles]
    return boxes


def hits(boxes, x, feet):
    half = PLAYER_WIDTH * 0.5 - 0.02
    for bx0, bx1, bz0, bz1 in boxes:
        if (x + half > bx0 and x - half < bx1
                and feet + 0.06 < bz1 and feet + PLAYER_HEIGHT > bz0):
            return True
    return False


def try_jump(boxes, start_x, start_z, direction, speed, delay, land_a, land_b, land_p):
    """One jump. s=1 is the time of a flat full jump (apex at s=0.5)."""
    h = PLAYER_MAX_JUMP_HEIGHT
    prev_feet, s = start_z, 0.0
    while s < 2.5:
        s += 0.0125
        x = start_x + direction * speed * max(0.0, s - delay)
        feet = start_z + 4.0 * h * s * (1.0 - s)
        if s > 0.5 and land_a <= x <= land_b:
            surf = top_at(land_p, x)
            if prev_feet >= surf >= feet:
                return not hits(boxes, x, surf)
        if hits(boxes, x, feet):
            return False
        prev_feet = feet
    return False


def count_solutions(boxes, src, take_a, take_b, dst, land_a, land_b, direction):
    """How many take-off point / air-speed combinations land successfully."""
    good = 0
    for i in range(13):
        sx = take_a + (take_b - take_a) * i / 12.0
        sz = top_at(src, sx)
        if hits(boxes, sx, sz):
            continue
        for j in range(1, 17):
            speed = PLAYER_MAX_JUMP_DISTANCE * j / 16.0
            for delay in (0.0, 0.15, 0.3):
                if try_jump(boxes, sx, sz, direction, speed, delay, land_a, land_b, dst):
                    good += 1
    return good


def validate_route(plats, obstacles):
    boxes = solid_boxes(plats, obstacles)
    m = 0.15

    def segments(i):
        """Walkable stretches of platform i, split by its hurdles."""
        p = plats[i]
        cuts = sorted((o["x0"], o["x1"]) for o in obstacles
                      if o["kind"] == "hurdle" and o["owner"] == i)
        out, left = [], p["x0"]
        for a, b in cuts:
            out.append((left, a))
            left = b
        out.append((left, p["x1"]))
        return out

    results = []
    for i, p in enumerate(plats):
        segs = segments(i)
        for k in range(len(segs) - 1):            # jumping over hurdles
            a, b = segs[k], segs[k + 1]
            n = count_solutions(boxes, p, max(a[0] + m, a[1] - 3.0), a[1] - 0.4,
                                p, b[0] + 0.4, b[1] - m, 1)
            results.append(("hurdle on #%d" % i, n))
        if i == 0:
            continue
        q = plats[i - 1]
        d = p["dir"]
        src_seg = segments(i - 1)[-1 if d > 0 else 0]
        dst_seg = segments(i)[0 if d > 0 else -1]
        if d > 0:
            take = (max(src_seg[0] + m, src_seg[1] - 2.5), src_seg[1] + 0.2)
        else:
            take = (src_seg[0] - 0.2, min(src_seg[1] - m, src_seg[0] + 2.5))
        n = count_solutions(boxes, q, take[0], take[1], p,
                            dst_seg[0] + m, dst_seg[1] - m, d)
        results.append(("jump #%d -> #%d (zone %d)" % (i - 1, i, p["zone"] + 1), n))
    return results


# =====================================================================
# 6. BLENDER HELPERS
# =====================================================================

def srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex_rgba(h):
    h = h.lstrip("#")
    return tuple(srgb_to_linear(int(h[i:i + 2], 16) / 255.0) for i in (0, 2, 4)) + (1.0,)


def make_materials():
    out = {}
    for key, (hx, metal, rough, emit) in MATERIALS.items():
        name = "AE_" + key
        mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        if mat.node_tree is None:
            mat.use_nodes = True
        nodes = mat.node_tree.nodes
        nodes.clear()
        bsdf = nodes.new("ShaderNodeBsdfPrincipled")
        outn = nodes.new("ShaderNodeOutputMaterial")
        outn.location = (320, 0)
        col = hex_rgba(hx)
        bsdf.inputs["Base Color"].default_value = col
        bsdf.inputs["Metallic"].default_value = metal
        bsdf.inputs["Roughness"].default_value = rough
        if emit > 0:
            bsdf.inputs["Emission Color"].default_value = col
            bsdf.inputs["Emission Strength"].default_value = emit
        mat.node_tree.links.new(bsdf.outputs["BSDF"], outn.inputs["Surface"])
        mat.diffuse_color = col
        mat.metallic, mat.roughness = metal, rough
        out[key] = mat
    return out


def clear_previous_arena():
    """Remove only objects this script created, only inside its collections."""
    root = bpy.data.collections.get(ROOT)
    if root is None:
        return
    cols = [root] + list(root.children_recursive)
    doomed = {o for c in cols if c.name.split(".")[0] in (ROOT,) + SUB_COLLECTIONS
              for o in c.objects if o.get(TAG)}
    # keep the world position of anything of YOURS parented to an arena object
    bpy.context.view_layer.update()
    for o in bpy.data.objects:
        if o not in doomed and o.parent in doomed:
            mw = o.matrix_world.copy()
            o.parent = None
            o.matrix_world = mw
    datas = {o.data for o in doomed if o.data is not None}
    for o in list(doomed):
        bpy.data.objects.remove(o, do_unlink=True)
    for d in datas:
        if d.users:
            continue
        if isinstance(d, bpy.types.Mesh):
            bpy.data.meshes.remove(d)
        elif isinstance(d, bpy.types.Light):
            bpy.data.lights.remove(d)
        elif isinstance(d, bpy.types.Camera):
            bpy.data.cameras.remove(d)


def make_collections():
    scene = bpy.context.scene
    root = bpy.data.collections.get(ROOT) or bpy.data.collections.new(ROOT)
    if root.name not in scene.collection.children and \
            root not in scene.collection.children_recursive:
        scene.collection.children.link(root)
    cols = {ROOT: root}
    for name in SUB_COLLECTIONS:
        c = bpy.data.collections.get(name) or bpy.data.collections.new(name)
        if name not in root.children:
            root.children.link(c)
        cols[name] = c
    return cols


def set_collision(obj, mode):
    """mode: 'NONE', 'MESH' (static triangle mesh) or 'HULL' (static convex)."""
    obj["ae_collision"] = mode
    game = getattr(obj, "game", None)       # exists only in UPBGE
    if game is None:
        return
    if mode == "NONE":
        game.physics_type = "NO_COLLISION"
        game.use_collision_bounds = False
    else:
        game.physics_type = "STATIC"
        game.use_collision_bounds = True
        game.collision_bounds_type = "TRIANGLE_MESH" if mode == "MESH" else "CONVEX_HULL"


def add_object(name, data, col, location=(0, 0, 0), parent=None, collision="NONE"):
    obj = bpy.data.objects.new(name, data)
    obj[TAG] = True
    col.objects.link(obj)
    if parent is not None:
        obj.parent = parent       # child coordinates are local to the parent
    obj.location = location
    set_collision(obj, collision)
    return obj


class MeshBuilder:
    """Collects many low-poly parts into one mesh (fewer objects, fewer draws)."""

    def __init__(self, mats):
        self.mats, self.verts, self.faces, self.fmat, self.slots = mats, [], [], [], []

    def slot(self, key):
        if key not in self.slots:
            self.slots.append(key)
        return self.slots.index(key)

    def add(self, verts, faces, key):
        base, s = len(self.verts), self.slot(key)
        self.verts.extend(Vector(v) for v in verts)
        for f in faces:
            self.faces.append([base + i for i in f])
            self.fmat.append(s)

    def loft(self, rings, key, cap_bottom=True, cap_top=True, top_key=None):
        """Connect equal-length closed rings (bottom first)."""
        n = len(rings[0])
        verts = [v for r in rings for v in r]
        faces = []
        for k in range(len(rings) - 1):
            for i in range(n):
                j = (i + 1) % n
                faces.append((k * n + i, k * n + j, (k + 1) * n + j, (k + 1) * n + i))
        if cap_bottom:
            faces.append(tuple(reversed(range(n))))
        if cap_top and not top_key:
            faces.append(tuple((len(rings) - 1) * n + i for i in range(n)))
        self.add(verts, faces, key)
        if cap_top and top_key:
            self.add(rings[-1], [tuple(range(n))], top_key)

    def box(self, c, size, key, rot=None):
        hx, hy, hz = (s * 0.5 for s in size)
        pts = [Vector((x, y, z)) for z in (-hz, hz)
               for x, y in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))]
        if rot is not None:
            pts = [rot @ p for p in pts]
        pts = [p + Vector(c) for p in pts]
        self.add(pts, [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5),
                       (2, 3, 7, 6), (3, 0, 4, 7)], key)

    def cylinder(self, c, r0, r1, height, key, sides=10, squash_y=1.0):
        c = Vector(c)
        rings = []
        for z, r in ((0.0, r0), (height, r1)):
            rings.append([c + Vector((math.cos(a) * r, math.sin(a) * r * squash_y, z))
                          for a in (2 * math.pi * i / sides for i in range(sides))])
        self.loft(rings, key)

    def tube(self, center, a, b, key, thick=0.07, tilt=0.0, yaw=0.0, segs=48,
             sides=4, start=0.0, end=2 * math.pi):
        """Elliptical ring (or arc) swept with a small polygon section."""
        center = Vector(center)
        rot = Matrix.Rotation(yaw, 3, "Y") @ Matrix.Rotation(tilt, 3, "X")
        closed = abs((end - start) - 2 * math.pi) < 1e-6
        count = segs if closed else segs + 1
        verts = []
        for i in range(count):
            t = start + (end - start) * i / segs
            p = Vector((a * math.cos(t), b * math.sin(t), 0.0))
            tan = Vector((-a * math.sin(t), b * math.cos(t), 0.0)).normalized()
            side = Vector((tan.y, -tan.x, 0.0))
            for k in range(sides):
                u = 2 * math.pi * k / sides
                v = p + side * math.cos(u) * thick + Vector((0, 0, math.sin(u) * thick))
                verts.append(center + rot @ v)
        faces = []
        for i in range(segs):
            j = (i + 1) % count
            for k in range(sides):
                l = (k + 1) % sides
                faces.append((i * sides + k, j * sides + k, j * sides + l, i * sides + l))
        if not closed:
            faces.append(tuple(range(sides)))
            faces.append(tuple(reversed(range((count - 1) * sides, count * sides))))
        self.add(verts, faces, key)

    def rock(self, c, scale, key, rng, detail=1, rough=0.35):
        verts, faces = rock_data(rng, detail, rough)
        rot = Matrix.Rotation(rng.uniform(0, 6.28), 3, "Z") @ \
            Matrix.Rotation(rng.uniform(-0.4, 0.4), 3, "X")
        s = Vector(scale)
        pts = []
        for v in verts:
            r = rot @ v
            pts.append(Vector((r.x * s.x, r.y * s.y, r.z * s.z)) + Vector(c))
        self.add(pts, faces, key)

    def crystal(self, c, radius, height, key, lean=0.0):
        c = Vector(c)
        rot = Matrix.Rotation(lean, 3, "Y")
        pts = []
        for z, r in ((0.0, radius * 0.7), (height * 0.65, radius)):
            for i in range(5):
                a = 2 * math.pi * i / 5
                pts.append(c + rot @ Vector((math.cos(a) * r, math.sin(a) * r, z)))
        pts.append(c + rot @ Vector((0, 0, height)))
        faces = [(i, (i + 1) % 5, 5 + (i + 1) % 5, 5 + i) for i in range(5)]
        faces += [(5 + i, 5 + (i + 1) % 5, 10) for i in range(5)]
        faces.append((4, 3, 2, 1, 0))
        self.add(pts, faces, key)

    def mesh(self, name, smooth=False, weld=False):
        me = bpy.data.meshes.new(name)
        me.from_pydata([tuple(v) for v in self.verts], [], self.faces)
        for key in self.slots:
            me.materials.append(self.mats[key])
        me.polygons.foreach_set("material_index", self.fmat)
        bm = bmesh.new()
        bm.from_mesh(me)
        if weld:                                  # watertight collision meshes
            bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
        for poly in me.polygons:
            poly.use_smooth = smooth
        me.update()
        return me

    def obj(self, name, col, location=(0, 0, 0), parent=None, collision="NONE",
            smooth=False):
        if not self.verts:
            return None
        return add_object(name, self.mesh(name, smooth, collision != "NONE"), col, location, parent, collision)


def rock_data(rng, detail=1, rough=0.35):
    """Noisy low-poly icosphere of radius ~1 (12 or 42 vertices)."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=1 + detail, radius=1.0)
    offset = Vector((rng.uniform(-50, 50), rng.uniform(-50, 50), rng.uniform(-50, 50)))
    for v in bm.verts:
        n = noise.noise(v.co * 1.6 + offset)
        v.co *= 1.0 + n * rough * 1.4 + rng.uniform(-rough, rough) * 0.4
    bm.verts.ensure_lookup_table()
    bm.verts.index_update()
    verts = [v.co.copy() for v in bm.verts]
    faces = [[v.index for v in f.verts] for f in bm.faces]
    bm.free()
    return verts, faces


# =====================================================================
# 7. PLATFORM GENERATORS  (local origin = centre of the walking surface)
# =====================================================================

def outline(half_w, half_d, n=28, power=4.5, jitter=0.0, rng=None):
    """Rounded (superellipse) footprint in the X-Y plane."""
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n
        c, s = math.cos(a), math.sin(a)
        x = math.copysign(abs(c) ** (2 / power), c) * half_w
        y = math.copysign(abs(s) ** (2 / power), s) * half_d
        if jitter and i not in (0, n // 2):          # keep the full width
            k = 1.0 - rng.uniform(0.0, jitter)
            x, y = x * k, y * (1.0 - rng.uniform(-jitter, jitter))
        pts.append((x, y))
    return pts


def deck_slab(mb, hw, hd, side_key, top_key, power, jitter=0.0, rng=None):
    """Flat-topped solid slab with softly bevelled edges: this is the collider."""
    shape = outline(hw, hd, power=power, jitter=jitter, rng=rng)
    t = PLATFORM_THICKNESS

    def ring(z, inset):
        return [Vector((x * (1 - inset / hw), y * (1 - inset / hd), z)) for x, y in shape]

    mb.loft([ring(-t, 0.22), ring(-t * 0.72, 0.0), ring(-0.09, 0.0), ring(0.0, 0.07)],
            side_key, top_key=top_key)


def deck_walkway(mb, p, hd, side_key, top_key):
    """Arc-shaped solid walkway with a continuous top surface."""
    n, w, t = 24, p["w_abs"], PLATFORM_THICKNESS
    rows = []
    for i in range(n + 1):
        u = i / n
        x = -w / 2 + w * u
        z = p["arc"] * math.sin(math.pi * u)
        d = hd * (0.86 + 0.14 * math.sin(math.pi * u))
        rows.append([Vector((x, -d, z - t)), Vector((x, d, z - t)),
                     Vector((x, d, z)), Vector((x, -d, z))])
    verts = [v for r in rows for v in r]
    sides, tops = [], []
    for i in range(n):
        a, b = i * 4, (i + 1) * 4
        sides += [(a, b, b + 1, a + 1), (a + 1, b + 1, b + 2, a + 2), (a + 3, a, b, b + 3)]
        tops.append((a + 2, b + 2, b + 3, a + 3))
    sides += [(0, 1, 2, 3), (n * 4 + 3, n * 4 + 2, n * 4 + 1, n * 4)]
    mb.add(verts, sides, side_key)
    mb.add(verts, tops, top_key)


def edge_trim(mb, p, hd, accent):
    """Front lights and stripe. Everything stays at or below the walking surface."""
    w = p["w_abs"]
    n = max(2, int(w / 1.15 * ORBITAL_DETAIL_DENSITY))
    for i in range(n):
        x = -w * 0.38 + w * 0.76 * (i / max(1, n - 1))
        z = top_at(p, x + (p["x0"] + p["x1"]) / 2) - p["top"]
        y = -hd * (0.86 + 0.14 * math.sin(math.pi * (x / w + 0.5))) if p["arc"] else -hd
        slope = 0.0
        if p["arc"]:
            slope = -math.atan(p["arc"] * math.pi / w * math.cos(math.pi * (x / w + 0.5)))
        rot = Matrix.Rotation(slope, 3, "Y")
        mb.box((x, y + 0.01, z - 0.29), (0.56, 0.14, 0.27), "struct", rot)
        mb.box((x, y - 0.065, z - 0.29), (0.38, 0.04, 0.08), accent, rot)
    if not p["arc"]:
        mb.box((0, -hd + 0.03, -0.085), (w * 0.82, 0.08, 0.055), "white")


def hub_underside(mb, p, hd, accent, rng, pods):
    """Mechanical bowl under orbital platforms, with a glowing thruster."""
    hw, t = p["w_abs"] / 2, PLATFORM_THICKNESS
    depth = min(2.4, 0.55 + p["w_abs"] * 0.12)

    def ring(z, kx, ky):
        return [Vector((x * kx, y * ky, z)) for x, y in outline(hw, hd, n=14, power=2.4)]

    mb.loft([ring(-t - depth, 0.22, 0.28), ring(-t - depth * 0.55, 0.55, 0.62),
             ring(-t + 0.04, 0.86, 0.84)], "struct")
    r = hw * 0.20
    mb.cylinder((0, 0, -t - depth - 0.16), r * 0.85, r, 0.18, "metal", 12, 0.8)
    mb.cylinder((0, 0, -t - depth - 0.22), r * 0.5, r * 0.62, 0.08, "thruster", 12, 0.8)
    mb.tube((0, 0, -t - depth * 0.55), hw * 0.57, hd * 0.64, accent, 0.05, segs=28)
    for i in range(pods):
        x = (-1 + 2 * (i + 0.5) / pods) * hw * 0.72
        mb.cylinder((x, -hd * 0.35, -t - 0.62), 0.14, 0.24, 0.65, "metal", 8)
        mb.cylinder((x, -hd * 0.35, -t - 0.70), 0.09, 0.14, 0.08, "cyan", 8)


def rock_underside(mb, p, hd, rng, key):
    """Hanging asteroid body beneath a flat deck (visual only)."""
    hw, t = p["w_abs"] / 2, PLATFORM_THICKNESS
    depth = min(3.4, 0.9 + p["w_abs"] * 0.28)
    shape = outline(hw, hd, n=13, power=2.6)
    rings = []
    for lvl, k in ((1.0, 0.16), (0.72, 0.46), (0.40, 0.66), (0.15, 0.93), (0.0, 0.90)):
        sx = rng.uniform(-0.12, 0.12) * hw * lvl
        ring = []
        for x, y in shape:
            j = rng.uniform(0.80, 1.08) if lvl > 0 else 1.0
            ring.append(Vector((x * k * j + sx, y * k * j,
                                -t + 0.05 - depth * lvl - rng.uniform(0, 0.22) * lvl)))
        rings.append(ring)
    mb.loft(rings, key)
    for _ in range(int(2 + p["w_abs"] * 0.5)):
        s = rng.uniform(0.22, 0.55)
        mb.rock((rng.uniform(-0.7, 0.7) * hw, rng.uniform(-0.3, 0.75) * hd,
                 -t - rng.uniform(0.35, depth * 0.55)),
                (s, s * 0.8, s * rng.uniform(0.6, 1.1)), rng.choice(ROCK_MATS), rng, 0)


def edge_formations(mb, p, hd, rng, amount):
    """Stones and crystals on the REAR rim, outside the player lane."""
    hw = p["w_abs"] / 2
    for _ in range(int(round(amount * ROCK_DENSITY))):
        x = rng.choice((-1, 1)) * rng.uniform(0.35, 0.82) * hw
        base = top_at(p, x + (p["x0"] + p["x1"]) / 2) - p["top"]
        s = rng.uniform(0.20, 0.42)
        mb.rock((x, hd * 0.76, base + s * 0.35), (s, s * 0.65, s * 0.85),
                rng.choice(ROCK_MATS + ("rock_light",)), rng, 0)
        if rng.random() < 0.45:
            key = rng.choice(("cyan", "purple"))
            for k in range(3):
                mb.crystal((x + (k - 1) * 0.2, hd * 0.68, base), 0.09,
                           rng.uniform(0.35, 0.75), key, (k - 1) * 0.28)


def station_props(mb, p, hd, accent, rng):
    """Consoles, antenna and railing along the rear of large stations."""
    hw, y = p["w_abs"] / 2, hd * 0.74
    n = max(4, int(p["w_abs"] / 1.6))
    for i in range(n + 1):
        x = -hw * 0.8 + hw * 1.6 * i / n
        mb.cylinder((x, hd * 0.90, 0), 0.06, 0.05, 0.55, "metal", 6)
    mb.box((0, hd * 0.90, 0.57), (hw * 1.62, 0.08, 0.07), accent)
    for x in (-hw * 0.52, hw * 0.34):
        mb.box((x, y, 0.28), (0.9, 0.38, 0.56), "struct")
        mb.box((x, y - 0.2, 0.40), (0.68, 0.04, 0.24), "cyan")
    mx = hw * rng.uniform(-0.15, 0.1)
    mb.cylinder((mx, y, 0), 0.14, 0.08, 1.9, "metal", 8)
    mb.cylinder((mx, y, 1.85), 0.12, 0.55, 0.24, "white", 12)
    mb.rock((mx, y, 2.3), (0.13, 0.13, 0.13), "yellow", rng, 0, 0.0)
    for x in (-hw * 0.2, hw * 0.62):      # inlaid pads, almost flush with the deck
        mb.cylinder((x, 0, -0.02), 0.62, 0.62, 0.032, accent, 20)
        mb.cylinder((x, 0, -0.018), 0.46, 0.46, 0.036, "deck_top", 20)


def crosses_lane(points, own, plats):
    """Would these world-space points pass through the space where the player
    stands on a DIFFERENT platform?"""
    for q in plats:
        if q is own:
            continue
        for v in points:
            if (v.y - DEPTH_PLANE < 0.55 and q["x0"] - 0.15 < v.x < q["x1"] + 0.15
                    and 0.0 < v.z - top_at(q, v.x) < PLAYER_HEIGHT + 0.15):
                return True
    return False


def orbital_rings(name, col, parent, p, hd, accent, mats, rng, count, plats):
    """Tilted ellipses: the front dips below the deck, the back rises behind it."""
    made = []
    hw = p["w_abs"] / 2
    for i in range(count):
        mb = MeshBuilder(mats)
        a = hw + 0.55 + i * 0.50
        b = hd * 1.30 + i * 0.55
        tilt = math.radians(rng.uniform(17, 27) + i * 7)
        zc = -PLATFORM_THICKNESS - 0.25 - i * 0.22
        key = accent if i == 0 else ("purple" if i == 1 else "metal")
        rot = Matrix.Rotation(tilt, 3, "X")
        origin = Vector(((p["x0"] + p["x1"]) / 2, DEPTH_PLANE, p["top"]))
        loop = [origin + Vector((0, 0.1, zc)) +
                rot @ Vector((a * math.cos(k / 90 * math.pi), b * math.sin(k / 90 * math.pi), 0))
                for k in range(180)]
        # if the ring would cut across another platform, keep only its rear arc
        rear = crosses_lane(loop, p, plats)
        yc, arc = (0.7, math.pi) if rear else (0.1, 2 * math.pi)
        mb.tube((0, yc, zc), a, b, key, 0.055 if i == 0 else 0.04, tilt, segs=44, end=arc)
        for _ in range(2 + i):
            t = rng.uniform(0, arc)
            pos = Vector((0, yc, zc)) + rot @ Vector((a * math.cos(t), b * math.sin(t), 0))
            mb.cylinder(pos - Vector((0, 0, 0.11)), 0.17, 0.17, 0.22, "metal", 8)
            mb.cylinder(pos + Vector((0, 0, 0.11)), 0.10, 0.07, 0.07, "yellow", 8)
        made.append(mb.obj("%s_%02d" % (name, i + 1), col, parent=parent, smooth=False))
    return made


def elevated_supports(mb, p, hd, accent):
    """Type E: long spine with stacked halo rings under the deck."""
    t = PLATFORM_THICKNESS
    mb.cylinder((0, 1.35, -t - 4.4), 0.08, 0.30, 4.4, "metal", 8)
    for i, z in enumerate((-2.2, -3.1, -3.9)):
        r = p["w_abs"] * (0.36 - i * 0.08)
        mb.tube((0, 1.35, -t + z), r, r * 0.55, accent if i != 1 else "purple", 0.055, segs=24)
    mb.crystal((0, 1.35, -t - 4.4), 0.22, -0.8, "cyan")
    for sx in (-1, 1):
        ang = sx * math.radians(38)
        mb.box((sx * p["w_abs"] * 0.19, 1.35, -t - 1.45), (0.10, 0.10, 2.1), "struct",
               Matrix.Rotation(ang, 3, "Y"))


def final_architecture(mats, cols, parent, p, hd, rng):
    """Zone 8 landmark: gateway halo, beacon towers and a crown of asteroids."""
    hw = p["w_abs"] / 2
    mb = MeshBuilder(mats)
    cx = hw * 0.35
    mb.tube((cx, hd + 1.3, 1.2), 4.6, 4.6, "metal", 0.30, math.pi / 2, segs=40, sides=6,
            start=0.0, end=math.pi)
    mb.tube((cx, hd + 1.2, 1.2), 3.9, 3.9, "cyan", 0.08, math.pi / 2, segs=40,
            start=0.0, end=math.pi)
    mb.tube((cx, hd + 1.4, 1.2), 5.5, 5.5, "purple", 0.07, math.pi / 2, segs=44,
            start=0.12, end=math.pi - 0.12)
    for sx in (-4.6, 4.6):
        mb.cylinder((cx + sx, hd + 1.3, -1.0), 0.55, 0.40, 2.3, "struct", 8)
        mb.cylinder((cx + sx, hd + 1.3, 1.25), 0.50, 0.50, 0.22, "yellow", 8)
    for x, h in ((-hw * 0.82, 4.2), (-hw * 0.60, 2.9), (hw * 0.92, 6.0)):
        mb.cylinder((x, hd + 0.7, -0.8), 0.34, 0.14, h + 0.8, "struct", 8)
        for k in (0.45, 0.72):
            mb.tube((x, hd + 0.7, h * k), 0.5, 0.5, "yellow", 0.06, segs=16)
        mb.crystal((x, hd + 0.7, h), 0.28, 1.1, "cyan")
    mb.obj("Final_Gateway_Architecture", cols[C_ORB], parent=parent)

    ring = MeshBuilder(mats)
    ring.tube((0, 1.0, -1.7), hw + 2.6, 6.0, "purple", 0.10, math.radians(15), 0.0, 72)
    ring.tube((0, 1.0, -2.2), hw + 3.7, 7.2, "yellow", 0.06, math.radians(20), 0.0, 72)
    ring.obj("Orbital_Ring_Final_Halo", cols[C_ORB], parent=parent)

    rocks = MeshBuilder(mats)
    for x, z, s in ((-0.75, -4.6, 1.5), (0.05, -6.3, 2.3), (0.72, -4.9, 1.7)):
        rocks.rock((x * hw, 2.2, z), (s * 1.25, s, s * 1.1), rng.choice(ROCK_MATS), rng)
        for _ in range(5):
            k = rng.uniform(0.25, 0.55)
            rocks.rock((x * hw + rng.uniform(-2.8, 2.8), rng.uniform(1.8, 4.0),
                        z + rng.uniform(-2.0, 1.2)), (k, k, k),
                       rng.choice(ROCK_MATS + ("rock_light",)), rng, 0)
    rocks.obj("Asteroid_Cluster_Final", cols[C_ROCK], parent=parent)


def build_platform(p, name, col, mats, cols, rng, plats):
    kind, accent = p["kind"], p["accent"]
    hw = p["w_abs"] / 2
    hd = PLATFORM_DEPTH / 2
    if kind in ("start", "large", "final"):
        hd *= 1.15
    if p.get("hub"):
        hd = CHECKPOINT_HUB_DEPTH / 2
    loc = ((p["x0"] + p["x1"]) / 2, DEPTH_PLANE, p["top"])

    # --- solid deck (visible AND collider) ---
    deck = MeshBuilder(mats)
    if kind == "walkway":
        deck_walkway(deck, p, hd, "deck", "deck_top")
    elif kind == "asteroid":
        deck_slab(deck, hw, hd, "rock_blue", "rock_light", 3.4, 0.07, rng)
    else:
        power = {"small": 2.8, "medium": 3.6, "elevated": 3.0}.get(kind, 4.5)
        deck_slab(deck, hw, hd, "deck", "deck_top", power)
    root = deck.obj(name, col, loc, collision="MESH")
    root["ae_zone"] = p["zone"] + 1
    root["ae_type"] = kind
    tag = name.replace("Platform_", "")

    # --- decorations (all NO_COLLISION children) ---
    trim, under, rocks = MeshBuilder(mats), MeshBuilder(mats), MeshBuilder(mats)
    rings = 0
    if kind == "asteroid":
        rock_underside(under, p, hd, rng, "rock_dark")
        edge_formations(rocks, p, hd, rng, 2 + p["w_abs"] * 0.3)
        if rng.random() < 0.5:
            rings = 1
    else:
        edge_trim(trim, p, hd, accent)
        if kind == "small":
            hub_underside(under, p, hd, accent, rng, 0)
            rings = 1
        elif kind == "medium":
            hub_underside(under, p, hd, accent, rng, 2)
            edge_formations(rocks, p, hd, rng, 1)
            rings = 2
        elif kind == "elevated":
            hub_underside(under, p, hd, accent, rng, 0)
            elevated_supports(under, p, hd, accent)
            rings = 1
        elif kind == "walkway":
            for f in (-0.30, 0.0, 0.30):
                x = f * p["w_abs"]
                under.cylinder((x, 0, -PLATFORM_THICKNESS - 0.9), 0.25, 0.55, 1.1, "struct", 10)
                under.cylinder((x, 0, -PLATFORM_THICKNESS - 0.98), 0.14, 0.2, 0.08, "thruster", 10)
            under.tube((0, 0.5, -0.7), hw * 1.02, 2.4, "purple", 0.08, math.pi / 2,
                       segs=32, start=math.pi + 0.15, end=2 * math.pi - 0.15)
            edge_formations(rocks, p, hd, rng, 3)
        else:                                       # start / large / final
            rock_underside(under, p, hd, rng, "rock_mauve")
            for f in (-0.55, 0.55):
                under.cylinder((f * hw, -hd * 0.62, -PLATFORM_THICKNESS - 1.0),
                               0.38, 0.55, 0.75, "metal", 12)
                under.cylinder((f * hw, -hd * 0.62, -PLATFORM_THICKNESS - 1.08),
                               0.24, 0.32, 0.09, "thruster", 12)
            station_props(trim, p, hd, accent, rng)
            edge_formations(rocks, p, hd, rng, 4)
            rings = 3

    trim.obj("Detail_Trim_" + tag, cols[C_SPACE], parent=root)
    under.obj("Structure_Under_" + tag, cols[C_ORB], parent=root)
    rocks.obj("Asteroid_Formation_" + tag, cols[C_ROCK], parent=root)
    rings = int(round(rings * ORBITAL_DETAIL_DENSITY))
    if rings:
        orbital_rings("Orbital_Ring_" + tag, cols[C_ORB], root, p, hd, accent,
                      mats, rng, rings, plats)
    if kind == "final":
        final_architecture(mats, cols, root, p, hd, rng)
    return root


def build_obstacle(o, name, mats, cols, rng):
    """Solid, visible rock the player jumps over. Fits exactly inside its box."""
    verts, faces = rock_data(rng, 1, 0.22)
    lo = [min(v[i] for v in verts) for i in range(3)]
    hi = [max(v[i] for v in verts) for i in range(3)]
    size = (o["x1"] - o["x0"], 1.6 if o["kind"] == "hurdle" else 1.2, o["z1"] - o["z0"])
    pts = [Vector([((v[i] - lo[i]) / (hi[i] - lo[i]) - 0.5) * size[i] for i in range(3)])
           for v in verts]
    mb = MeshBuilder(mats)
    mb.add(pts, faces, "rock_mauve")
    loc = ((o["x0"] + o["x1"]) / 2, DEPTH_PLANE, (o["z0"] + o["z1"]) / 2)
    obj = mb.obj(name, cols[C_AST], loc, collision="HULL")
    glow = MeshBuilder(mats)      # yellow warning band + crystals so it reads as a hazard
    glow.tube((0, 0, -size[2] * 0.08), size[0] * 0.49, size[1] * 0.49, "yellow", 0.055, segs=20)
    for k in (-1, 1):
        glow.crystal((k * 0.18, 0.62, size[2] * 0.15), 0.08, 0.38, "yellow", k * 0.35)
    glow.obj("Detail_" + name, cols[C_SPACE], parent=obj)


# =====================================================================
# 8. BACKGROUND ASTEROIDS AND SPACE DETAILS
# =====================================================================

def rock_library(mats, rng):
    """A few shared meshes, instanced many times (cheap to render)."""
    lib = []
    for i in range(9):
        mb = MeshBuilder(mats)
        verts, faces = rock_data(rng, 1 if i < 6 else 0, 0.38)
        mb.add(verts, faces, (ROCK_MATS + ("rock_light",))[i % 4])
        lib.append(mb.mesh("AE_RockLib_%02d" % i))
    return lib


def scatter_background(plats, markers, cols, mats, rng):
    lib = rock_library(mats, rng)
    count = [0]

    def blocked(x, z, r):
        return any(math.hypot(x - mx, z - mz) < PLANET_CLEAR_RADIUS + r
                   for mx, mz in markers)

    def place(x, y, z, s):
        if blocked(x, z, s):
            return
        count[0] += 1
        o = add_object("Asteroid_Rock_%02d" % count[0], rng.choice(lib), cols[C_ROCK],
                       (x, DEPTH_PLANE + y, z))
        o.scale = (s * rng.uniform(0.8, 1.45), s * rng.uniform(0.7, 1.1),
                   s * rng.uniform(0.5, 0.95))
        o.rotation_euler = tuple(rng.uniform(-0.7, 0.7) for _ in range(3))

    back = max(7.0, LEVEL_DEPTH)
    for zi in range(len(ZONES)):
        zp = [p for p in plats if p["zone"] == zi]
        x0, x1 = min(p["x0"] for p in zp), max(p["x1"] for p in zp)
        low, high = min(p["top"] for p in zp), max(p["top"] for p in zp)
        rocky = 1.8 if zi in (2, 6, 7) else 1.0

        # large clusters: one hero rock with satellites
        for _ in range(int(round((2 if rocky > 1 else 1) * min(1.0, ROCK_DENSITY)))):
            cx = rng.uniform(x0, x1)
            cz = low - rng.uniform(4.5, 8.0)
            cy = rng.uniform(7.0, back)
            place(cx, cy, cz, rng.uniform(1.7, 2.7))
            for _ in range(6):
                place(cx + rng.uniform(-3.8, 3.8), cy + rng.uniform(-1.5, 1.5),
                      cz + rng.uniform(-2.2, 2.4), rng.uniform(0.3, 0.9))

        # a sweeping debris belt that arcs behind the zone
        n = int((x1 - x0 + 6) * 0.55 * ROCK_DENSITY * rocky)
        phase = rng.uniform(0, 6.28)
        for i in range(n):
            u = i / max(1, n - 1)
            x = x0 - 3 + (x1 - x0 + 6) * u + rng.uniform(-0.7, 0.7)
            z = high + 3.0 + 2.2 * math.sin(u * 4.2 + phase) + rng.uniform(-0.8, 0.8)
            place(x, rng.uniform(back * 0.75, back), z, rng.uniform(0.18, 0.62))

        # small floating fragments just behind and below the route
        for p in zp:
            for _ in range(int(round(2 * ROCK_DENSITY * rocky))):
                place(rng.uniform(p["x0"] - 1.5, p["x1"] + 1.5), rng.uniform(3.6, 6.5),
                      p["top"] - rng.uniform(1.5, 5.5), rng.uniform(0.13, 0.42))


def background_orbits(plats, cols, mats, rng):
    """Large faint orbit lines that tie the zones into one journey."""
    n = 0
    for zi in range(len(ZONES)):
        if ORBITAL_DETAIL_DENSITY <= 0:
            return
        zp = [p for p in plats if p["zone"] == zi]
        cx = (min(p["x0"] for p in zp) + max(p["x1"] for p in zp)) / 2
        cz = sum(p["top"] for p in zp) / len(zp)
        mb = MeshBuilder(mats)
        r = rng.uniform(7.0, 10.0)
        mb.tube((0, 0, 0), r, r * 0.42, "purple_dk", 0.07, math.radians(rng.uniform(62, 76)),
                math.radians(rng.uniform(-18, 18)), 64)
        n += 1
        mb.obj("Orbital_Path_Background_%02d" % n, cols[C_ORB],
               (cx, DEPTH_PLANE + 11.5, cz))


# =====================================================================
# 9. MARKERS, LIGHTS, CAMERA
# =====================================================================

def make_empty(name, col, loc, display, size):
    e = add_object(name, None, col, loc)
    e.empty_display_type = display
    e.empty_display_size = size
    return e


def planet_marker_positions(plats):
    out = []
    for zi in range(len(ZONES)):
        zp = [p for p in plats if p["zone"] == zi]
        if zi == 0:
            p = zp[0]
            x = p["x0"] + p["w_abs"] * 0.72
        elif zi == len(ZONES) - 1:
            p = zp[-1]
            x = p["x0"] + p["w_abs"] * 0.42
        else:
            p = zp[-1]
            x = p["x0"] + min(p["w_abs"] * 0.35, 5.5) if p["w_abs"] > 10.0 else (p["x0"] + p["x1"]) / 2
        z = top_at(p, x) + 3.0
        out.append((x, z))
    return out


def make_markers(plats, positions, cols):
    for i, (x, z) in enumerate(positions):
        e = make_empty("Planet_Position_%02d_%s" % (i + 1, PLANETS[i]), cols[C_PLANET],
                       (x, DEPTH_PLANE + PLANET_DEPTH, z), "PLAIN_AXES", 1.2)
        e["ae_planet"] = PLANETS[i]
        e.show_name = True
    for n, zi in enumerate((1, 3, 5)):           # after planets 2, 4 and 6
        p = [p for p in plats if p["zone"] == zi][-1]
        x = p["x0"] + p["w_abs"] * 0.75
        e = make_empty("Checkpoint_%02d" % (n + 1), cols[C_CHECK],
                       (x, DEPTH_PLANE, top_at(p, x) + 0.05), "SINGLE_ARROW", 2.0)
        e["ae_after_planet"] = zi + 1
        e.show_name = True
    s = plats[0]
    e = make_empty("Player_Start", cols[C_CHECK],
                   (s["x0"] + 2.5, DEPTH_PLANE, s["top"] + PLAYER_HEIGHT / 2 + 0.15),
                   "ARROWS", 0.9)
    e.show_name = True


def make_presentation(plats, cols):
    if CREATE_PREVIEW_LIGHTS:
        for name, color, power, rx, ry in (
                ("Arena_Light_Key", (1.0, 0.95, 0.88), 3.0, 48, -28),
                ("Arena_Light_Fill", (0.50, 0.58, 1.0), 1.3, 72, 48),
                ("Arena_Light_Rim", (0.62, 0.42, 1.0), 1.4, -55, 20)):
            light = bpy.data.lights.new(name, "SUN")
            light.color, light.energy = color, power
            o = add_object(name, light, cols[C_SPACE], (0, -20, 30))
            o.rotation_euler = (math.radians(rx), math.radians(ry), 0)
    if CREATE_PREVIEW_CAMERA:
        x0 = min(p["x0"] for p in plats) - 5
        x1 = max(p["x1"] for p in plats) + 7
        z0 = min(p["top"] for p in plats) - 11
        z1 = max(p["top"] for p in plats) + 11
        cam = bpy.data.cameras.new("Arena_Preview_Camera")
        cam.type = "ORTHO"
        cam.ortho_scale = max(x1 - x0, z1 - z0)
        cam.clip_end = 1000.0
        o = add_object("Arena_Preview_Camera", cam, cols[C_SPACE],
                       ((x0 + x1) / 2, -120.0, (z0 + z1) / 2))
        o.rotation_euler = (math.radians(90), 0, 0)
        if bpy.context.scene.camera is None:     # never replaces your camera
            bpy.context.scene.camera = o


# =====================================================================
# 10. MAIN
# =====================================================================

def generate():
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    rng = random.Random(RANDOM_SEED)

    plats, obstacles, results = plan_level()

    clear_previous_arena()
    cols = make_collections()
    mats = make_materials()

    counters = {}
    for p in plats:
        base, cname = NAME_FOR[p["kind"]]
        if p["kind"] in ("start", "final"):
            name = base
        else:
            counters[base] = counters.get(base, 0) + 1
            name = "%s_%02d" % (base, counters[base])
        build_platform(p, name, cols[cname], mats, cols, random.Random(rng.random()),
                       plats)

    nh = nf = 0
    for o in obstacles:
        if o["kind"] == "hurdle":
            nh += 1
            name = "Obstacle_Rock_%02d" % nh
        else:
            nf += 1
            name = "Obstacle_Floating_Rock_%02d" % nf
        build_obstacle(o, name, mats, cols, rng)

    markers = planet_marker_positions(plats)
    scatter_background(plats, markers, cols, mats, rng)
    background_orbits(plats, cols, mats, rng)
    make_markers(plats, markers, cols)
    make_presentation(plats, cols)

    bad = [r for r in results if r[1] == 0]
    tight = [r for r in results if 0 < r[1] < 12]
    length = max(p["x1"] for p in plats) - min(p["x0"] for p in plats)
    print("\n=== ASTRO EXPLORER ARENA ===")
    print("Platforms: %d | obstacles: %d | length: %.1f | height range: %.1f"
          % (len(plats), len(obstacles), length,
             max(p["top"] for p in plats) - min(p["top"] for p in plats)))
    print("Assumed jump: height %.2f, distance %.2f (NOT measured)"
          % (PLAYER_MAX_JUMP_HEIGHT, PLAYER_MAX_JUMP_DISTANCE))
    print("Jump check: %d jumps, %d impossible, %d tight"
          % (len(results), len(bad), len(tight)))
    for label, n in bad:
        print("  IMPOSSIBLE: " + label)
    for label, n in tight:
        print("  tight: %s (%d solutions)" % (label, n))
    if not hasattr(bpy.types.Object, "game"):
        print("NOTE: not running in UPBGE - collision settings were NOT applied. "
              "Run this script inside UPBGE.")
    return plats, obstacles, results


if __name__ == "__main__":
    generate()