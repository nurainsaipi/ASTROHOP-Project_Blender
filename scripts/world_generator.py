"""
ASTRO EXPLORER - OUTER SPACE WORLD  (companion to the arena generator)
Target: Blender 5.0.1 / UPBGE 0.50

CARA PAKAI
  1. Buka Blender / UPBGE.
  2. Jalankan skrip arena kamu dulu (Scripting > Run Script).
  3. Buka file ini, Run Script (Alt+P).
  4. File > Save As > Astro_Explorer_Complete_World.blend
     (File > External Data > Pack Resources, kalau kamu menambah tekstur sendiri)

Aman dijalankan berulang: hanya objek bertanda "astro_world" yang diganti.
Arena TIDAK diubah, hanya dipindah ke collection ASTRO_EXPLORER_ARENA.

Sumbu: X = maju, Z = tinggi, Y = kedalaman (kamera melihat ke +Y).
Semua objek dunia = NO_COLLISION (dekorasi saja).
"""

import math
import random

import bpy
import bmesh
from mathutils import Matrix, Vector, noise

# =====================================================================
# CONFIG
# =====================================================================
SEED = 11
TAG = "astro_world"
ARENA_ROOT = "Arena_Orbital"

SUN_RADIUS = 34.0
SUN_DEPTH = 200.0            # Y of the sun (far behind the lane)
BELT_DENSITY = 0.4
DEBRIS_DENSITY = 0.45
STAR_COUNT = 1200
MARKER_CLEAR = 7.0           # decoration keeps this far (X-Z) from planet markers

PLANETS = ("Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune")
PLANET_LOOK = {   # hex, radius (diameter 3.0 - 4.6 units per GDD)
    "Mercury": ("#A8A29A", 1.5), "Venus": ("#E3B778", 1.7), "Earth": ("#3E7BD1", 1.8),
    "Mars": ("#C1573A", 1.6), "Jupiter": ("#D2A679", 2.3), "Saturn": ("#E6CE96", 2.1),
    "Uranus": ("#8AD6DB", 1.85), "Neptune": ("#3F5FD8", 1.85),
}


# =====================================================================
# SMALL HELPERS
# =====================================================================
def s2l(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def rgb(h, k=1.0):
    h = h.lstrip("#")
    r, g, b = (s2l(int(h[i:i + 2], 16) / 255.0) * k for i in (0, 2, 4))
    return (r, g, b, 1.0)


def link_only(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


def reg(obj, col, parent=None, loc=None):
    """Tag, put in exactly one collection, optional parent, no collision."""
    obj[TAG] = True
    link_only(obj, col)
    if parent is not None:
        obj.parent = parent
    if loc is not None:
        obj.location = loc
    obj["ae_collision"] = "NONE"
    game = getattr(obj, "game", None)
    if game is not None:
        game.physics_type = "NO_COLLISION"
    return obj


def make_col(name, parent):
    c = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    if c.name not in parent.children:
        parent.children.link(c)
    return c


def smooth(o):
    if hasattr(o.data, "shade_smooth"):
        o.data.shade_smooth()


def orient(theta, phi=0.0):
    return Matrix.Rotation(phi, 3, "Z") @ Matrix.Rotation(theta, 3, "X")


# ---------- primitives made with the REAL Blender operators ----------
def add_cube(name, loc, scale, mat, col, parent=None, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
    o = bpy.context.active_object
    o.name = name
    o.data.name = name + "_mesh"
    o.data.materials.append(mat)
    reg(o, col, parent, loc)
    o.scale = scale
    o.rotation_euler = rot
    return o


def add_sphere(name, loc, radius, mat, col, parent=None, seg=24, rings=12):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, segments=seg, ring_count=rings,
                                         location=(0, 0, 0))
    o = bpy.context.active_object
    o.name = name
    o.data.name = name + "_mesh"
    o.data.materials.append(mat)
    smooth(o)
    return reg(o, col, parent, loc)


def add_torus(name, loc, major, minor, mat, col, parent=None, rot=(0, 0, 0),
              segs=128, minseg=6):
    bpy.ops.mesh.primitive_torus_add(major_radius=major, minor_radius=minor,
                                     major_segments=segs, minor_segments=minseg,
                                     location=(0, 0, 0))
    o = bpy.context.active_object
    o.name = name
    o.data.name = name + "_mesh"
    o.data.materials.append(mat)
    reg(o, col, parent, loc)
    o.rotation_euler = rot
    return o


def add_plane(name, loc, size_x, size_z, mat, col, parent=None, roll=0.0):
    """Plane that faces the side camera (normal = -Y)."""
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0, 0, 0))
    o = bpy.context.active_object
    o.name = name
    o.data.name = name + "_mesh"
    o.data.materials.append(mat)
    reg(o, col, parent, loc)
    o.rotation_euler = (math.radians(90), roll, 0)
    o.scale = (size_x, size_z, 1.0)
    return o


def add_empty(name, loc, kind, size, col, parent=None):
    e = bpy.data.objects.new(name, None)
    e.empty_display_type = kind
    e.empty_display_size = size
    return reg(e, col, parent, loc)


# =====================================================================
# MATERIAL / NODE HELPERS  (Blender 5.0 safe)
# =====================================================================
def new_tree(datablock):
    try:
        datablock.use_nodes = True      # deprecated in 5.0 but harmless
    except Exception:
        pass
    nt = datablock.node_tree
    nt.nodes.clear()
    return nt


def node(nt, kind, **props):
    n = nt.nodes.new(kind)
    for k, v in props.items():
        setattr(n, k, v)
    return n


def put(nt, src, dst_socket):
    """src: output socket (link) or number/tuple (default value)."""
    if isinstance(src, bpy.types.NodeSocket):
        nt.links.new(src, dst_socket)
    else:
        dst_socket.default_value = src


def ramp(nt, stops):
    n = node(nt, "ShaderNodeValToRGB")
    els = n.color_ramp.elements
    first, last = els[0], els[1]
    first.position, first.color = stops[0]
    last.position, last.color = stops[-1]
    for pos, col in stops[1:-1]:
        e = els.new(pos)
        e.color = col
    return n


def math_node(nt, op, a, b=0.0, clamp=False):
    n = node(nt, "ShaderNodeMath", operation=op, use_clamp=clamp)
    put(nt, a, n.inputs[0])
    put(nt, b, n.inputs[1])
    return n.outputs[0]


def mix_color(nt, a, b, fac=1.0, blend="MIX"):
    n = node(nt, "ShaderNodeMix", data_type="RGBA", blend_type=blend)
    put(nt, fac, n.inputs[0])
    put(nt, a, n.inputs[6])
    put(nt, b, n.inputs[7])
    return n.outputs[2]


def finish_material(m, color, blended=False):
    m.diffuse_color = color
    if blended:
        for attr, val in (("surface_render_method", "BLENDED"),
                          ("use_backface_culling", False),
                          ("show_transparent_back", False)):
            try:
                setattr(m, attr, val)
            except Exception:
                pass
    return m


def get_mat(name):
    return bpy.data.materials.get(name) or bpy.data.materials.new(name)


def pbr(name, hexc, metal=0.0, rough=0.5, emit=0.0):
    m = get_mat(name)
    nt = new_tree(m)
    b = node(nt, "ShaderNodeBsdfPrincipled")
    o = node(nt, "ShaderNodeOutputMaterial")
    col = rgb(hexc)
    b.inputs["Base Color"].default_value = col
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    if emit > 0:
        b.inputs["Emission Color"].default_value = col
        b.inputs["Emission Strength"].default_value = emit
    nt.links.new(b.outputs["BSDF"], o.inputs["Surface"])
    return finish_material(m, col)


def glow(name, hexc, strength):
    m = get_mat(name)
    nt = new_tree(m)
    e = node(nt, "ShaderNodeEmission")
    o = node(nt, "ShaderNodeOutputMaterial")
    col = rgb(hexc)
    e.inputs["Color"].default_value = col
    e.inputs["Strength"].default_value = strength
    nt.links.new(e.outputs["Emission"], o.inputs["Surface"])
    return finish_material(m, col)


def radial_alpha(nt, tc, power):
    """1 in the middle of a plane, 0 at its border."""
    mp = node(nt, "ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (2, 2, 2)
    mp.inputs["Location"].default_value = (-1, -1, 0)
    nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
    gr = node(nt, "ShaderNodeTexGradient", gradient_type="SPHERICAL")
    nt.links.new(mp.outputs["Vector"], gr.inputs["Vector"])
    return math_node(nt, "POWER", gr.outputs["Fac"], power, True)


def cloud_material(name, hex_a, hex_b, strength, noise_scale, seed, power=1.6,
                   lo=0.38, hi=0.78):
    """Soft glowing cloud on a plane: noise x radial fade, emission + transparency."""
    m = get_mat(name)
    nt = new_tree(m)
    tc = node(nt, "ShaderNodeTexCoord")
    radial = radial_alpha(nt, tc, power)
    mp = node(nt, "ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (noise_scale, noise_scale, noise_scale)
    mp.inputs["Location"].default_value = (seed, seed * 0.7, seed * 1.3)
    nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
    nz = node(nt, "ShaderNodeTexNoise", noise_dimensions="3D")
    nz.inputs["Detail"].default_value = 8.0
    nz.inputs["Roughness"].default_value = 0.6
    nt.links.new(mp.outputs["Vector"], nz.inputs["Vector"])
    rp = ramp(nt, [(lo, (0, 0, 0, 1)), (hi, (1, 1, 1, 1))])
    nt.links.new(nz.outputs["Fac"], rp.inputs["Fac"])
    alpha = math_node(nt, "MULTIPLY", radial, rp.outputs["Color"], True)
    col = mix_color(nt, rgb(hex_a), rgb(hex_b), nz.outputs["Fac"])
    em = node(nt, "ShaderNodeEmission")
    nt.links.new(col, em.inputs["Color"])
    em.inputs["Strength"].default_value = strength
    tr = node(nt, "ShaderNodeBsdfTransparent")
    mx = node(nt, "ShaderNodeMixShader")
    nt.links.new(alpha, mx.inputs[0])
    nt.links.new(tr.outputs["BSDF"], mx.inputs[1])
    nt.links.new(em.outputs["Emission"], mx.inputs[2])
    out = node(nt, "ShaderNodeOutputMaterial")
    nt.links.new(mx.outputs["Shader"], out.inputs["Surface"])
    return finish_material(m, rgb(hex_a), True)


def glow_material(name, hexc, strength, power=2.2):
    """Radial halo (sun corona / glow)."""
    m = get_mat(name)
    nt = new_tree(m)
    tc = node(nt, "ShaderNodeTexCoord")
    alpha = radial_alpha(nt, tc, power)
    em = node(nt, "ShaderNodeEmission")
    em.inputs["Color"].default_value = rgb(hexc)
    em.inputs["Strength"].default_value = strength
    tr = node(nt, "ShaderNodeBsdfTransparent")
    mx = node(nt, "ShaderNodeMixShader")
    nt.links.new(alpha, mx.inputs[0])
    nt.links.new(tr.outputs["BSDF"], mx.inputs[1])
    nt.links.new(em.outputs["Emission"], mx.inputs[2])
    out = node(nt, "ShaderNodeOutputMaterial")
    nt.links.new(mx.outputs["Shader"], out.inputs["Surface"])
    return finish_material(m, rgb(hexc), True)


def sun_material():
    m = get_mat("AW_sun_surface")
    nt = new_tree(m)
    tc = node(nt, "ShaderNodeTexCoord")
    big = node(nt, "ShaderNodeTexNoise", noise_dimensions="3D")
    big.inputs["Scale"].default_value = 2.4
    big.inputs["Detail"].default_value = 10.0
    big.inputs["Roughness"].default_value = 0.62
    big.inputs["Distortion"].default_value = 0.9
    small = node(nt, "ShaderNodeTexNoise", noise_dimensions="3D")
    small.inputs["Scale"].default_value = 14.0
    small.inputs["Detail"].default_value = 6.0
    nt.links.new(tc.outputs["Object"], big.inputs["Vector"])
    nt.links.new(tc.outputs["Object"], small.inputs["Vector"])
    a = math_node(nt, "MULTIPLY", big.outputs["Fac"], 0.75)
    b = math_node(nt, "MULTIPLY", small.outputs["Fac"], 0.25)
    t = math_node(nt, "ADD", a, b, True)
    rp = ramp(nt, [(0.30, rgb("#B8350A")), (0.46, rgb("#FF6A13")),
                   (0.60, rgb("#FFB02E")), (0.78, rgb("#FFE27A")),
                   (0.95, rgb("#FFFFFF"))])
    nt.links.new(t, rp.inputs["Fac"])
    em = node(nt, "ShaderNodeEmission")
    nt.links.new(rp.outputs["Color"], em.inputs["Color"])
    em.inputs["Strength"].default_value = 7.0
    out = node(nt, "ShaderNodeOutputMaterial")
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return finish_material(m, rgb("#FFB02E"))


# =====================================================================
# WORLD SHADER (nebula + stars)
# =====================================================================
def make_world(scene):
    w = bpy.data.worlds.get("AW_DeepSpace") or bpy.data.worlds.new("AW_DeepSpace")
    nt = new_tree(w)
    tc = node(nt, "ShaderNodeTexCoord")

    def layer(offset, scale, stops):
        mp = node(nt, "ShaderNodeMapping")
        mp.inputs["Location"].default_value = offset
        mp.inputs["Scale"].default_value = (scale, scale, scale)
        nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
        nz = node(nt, "ShaderNodeTexNoise", noise_dimensions="3D")
        nz.inputs["Detail"].default_value = 7.0
        nz.inputs["Roughness"].default_value = 0.55
        nz.inputs["Distortion"].default_value = 0.6
        nt.links.new(mp.outputs["Vector"], nz.inputs["Vector"])
        rp = ramp(nt, stops)
        nt.links.new(nz.outputs["Fac"], rp.inputs["Fac"])
        return rp.outputs["Color"]

    black = (0, 0, 0, 1)
    purple = layer((3, 1, 5), 1.4, [(0.40, black), (0.60, rgb("#4A1E8C", 0.9)),
                                    (0.80, rgb("#B02FB8", 1.2))])
    blue = layer((-6, 4, 2), 1.9, [(0.42, black), (0.62, rgb("#12408F", 0.9)),
                                   (0.85, rgb("#27D3E8", 1.1))])
    orange = layer((8, -3, 1), 3.2, [(0.55, black), (0.72, rgb("#7A3010", 0.7)),
                                     (0.92, rgb("#FF8A3D", 0.8))])
    acc = mix_color(nt, rgb("#0B1030"), purple, 0.85, "ADD")
    acc = mix_color(nt, acc, blue, 1.0, "ADD")
    acc = mix_color(nt, acc, orange, 1.0, "ADD")

    def stars(scale, cut, power, tint):
        v = node(nt, "ShaderNodeTexVoronoi", voronoi_dimensions="3D", feature="F1")
        v.inputs["Scale"].default_value = scale
        v.inputs["Randomness"].default_value = 1.0
        nt.links.new(tc.outputs["Generated"], v.inputs["Vector"])
        rp = ramp(nt, [(0.0, rgb(tint, power)), (cut, (0, 0, 0, 1))])
        nt.links.new(v.outputs["Distance"], rp.inputs["Fac"])
        return rp.outputs["Color"]

    acc = mix_color(nt, acc, stars(260, 0.06, 4.0, "#FFFFFF"), 1.0, "ADD")
    acc = mix_color(nt, acc, stars(90, 0.05, 8.0, "#BFD6FF"), 1.0, "ADD")
    bg = node(nt, "ShaderNodeBackground")
    nt.links.new(acc, bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 1.0
    out = node(nt, "ShaderNodeOutputWorld")
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    scene.world = w
    return w


# =====================================================================
# MESH DATA (rocks, stars)
# =====================================================================
def rock_mesh(name, rng, mat, detail=2, rough=0.4):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=detail, radius=1.0)
    off = Vector((rng.uniform(-40, 40), rng.uniform(-40, 40), rng.uniform(-40, 40)))
    for v in bm.verts:
        n = noise.noise(v.co * 1.5 + off)
        v.co *= 1.0 + n * rough * 1.4 + rng.uniform(-rough, rough) * 0.3
        v.co.z *= 0.8
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    return me


def star_object(name, rng, count, mat, col, cx, cz, whole_sphere):
    bm = bmesh.new()
    for _ in range(count):
        if whole_sphere:
            d = Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1))).normalized()
            p = d * rng.uniform(1300, 1700) + Vector((cx, 0, cz))
        else:
            p = Vector((cx + rng.uniform(-750, 750), rng.uniform(700, 1500),
                        cz + rng.uniform(-480, 480)))
        s = (0.45 + rng.random() ** 3 * 3.0) * (max(p.y, 400) / 1000.0)
        v = [bm.verts.new(p + Vector(o) * s) for o in
             ((0, 0, 1), (0.94, 0, -0.33), (-0.47, 0.82, -0.33), (-0.47, -0.82, -0.33))]
        for f in ((0, 1, 2), (0, 2, 3), (0, 3, 1), (1, 3, 2)):
            bm.faces.new([v[i] for i in f])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    return reg(bpy.data.objects.new(name, me), col)


# =====================================================================
# SCENE PIECES
# =====================================================================
def build_station(idx, loc, scale, mats, col, rng):
    """Observation station assembled ONLY from real Cube primitives."""
    root = add_empty("Station_%02d_Observation" % idx, loc, "PLAIN_AXES", 4 * scale, col)
    root.scale = (scale, scale, scale)
    M, D, SOL, CY, YE, TH = (mats[k] for k in ("metal", "dark", "solar", "cyan", "yellow", "thruster"))
    n = "Station%02d_" % idx
    add_cube(n + "Deck", (0, 0, -3.0), (18, 10, 0.8), M, col, root)
    add_cube(n + "Deck_Trim", (0, -5.05, -2.8), (18.2, 0.2, 0.25), CY, col, root)
    for sx in (-9, 9):
        add_cube(n + "Rail_Side", (sx, 0, -2.2), (0.3, 10, 1.2), D, col, root)
    add_cube(n + "Rail_Back", (0, 5, -2.2), (18, 0.3, 1.2), D, col, root)
    add_cube(n + "Cabin", (0, 0, -0.4), (7, 6, 3.6), D, col, root)
    add_cube(n + "Window", (0, -3.05, -0.2), (6.2, 0.12, 1.4), CY, col, root)
    add_cube(n + "Roof", (0, 0, 1.6), (8, 7, 0.5), M, col, root)
    for sx in (-1, 1):
        add_cube(n + "Arm", (sx * 12.5, 0, -3.0), (7, 0.7, 0.7), M, col, root)
        add_cube(n + "Solar_Panel", (sx * 21.5, 0, -2.0), (14, 0.15, 6.5), SOL, col, root)
        add_cube(n + "Solar_Frame", (sx * 21.5, -0.1, -2.0), (14.4, 0.1, 0.25), CY, col, root)
    add_cube(n + "Antenna", (0, 0, 5.5), (0.3, 0.3, 8), M, col, root)
    add_cube(n + "Antenna_Light", (0, 0, 9.7), (0.8, 0.8, 0.8), YE, col, root,
             (0.6, 0.6, 0.0))
    add_cube(n + "Thruster", (0, 0, -4.9), (3.4, 3.4, 1.4), D, col, root)
    add_cube(n + "Thruster_Glow", (0, 0, -5.7), (2.4, 2.4, 0.25), TH, col, root)
    return root


def build_beacon(name, loc, mats, col, rng):
    root = add_empty(name, loc, "PLAIN_AXES", 1.5, col)
    add_cube(name + "_Base", (0, 0, -1.5), (1.0, 1.0, 3.0), mats["dark"], col, root)
    add_cube(name + "_Collar", (0, 0, 0.1), (1.6, 1.6, 0.35), mats["metal"], col, root)
    add_cube(name + "_Crystal", (0, 0, 1.5), (1.3, 1.3, 1.3), mats["cyan"], col, root,
             (math.radians(45), math.radians(45), 0))
    return root


def energy_bridge(name, a, b, mat, col):
    d = Vector(b) - Vector(a)
    ln = math.hypot(d.x, d.z)
    mid = (Vector(a) + Vector(b)) * 0.5
    return add_cube(name, mid, (ln, 0.22, 0.22), mat, col, None,
                    (0, -math.atan2(d.z, d.x), 0))


def aim(obj, target):
    d = Vector(target) - obj.location
    obj.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def add_light(name, kind, color, energy, loc, col, target=None, parent=None):
    ld = bpy.data.lights.get(name) or bpy.data.lights.new(name, kind)
    ld.color, ld.energy = color, energy
    o = reg(bpy.data.objects.new(name, ld), col, parent, loc)
    if target is not None:
        aim(o, target)
    return o


def add_camera(name, loc, target, col, lens=35.0, ortho=None, rot=None):
    cd = bpy.data.cameras.get(name) or bpy.data.cameras.new(name)
    cd.clip_start, cd.clip_end = 0.5, 6000.0
    if ortho:
        cd.type, cd.ortho_scale = "ORTHO", ortho
    else:
        cd.type, cd.lens = "PERSP", lens
    o = reg(bpy.data.objects.new(name, cd), col, None, loc)
    if rot is not None:
        o.rotation_euler = rot
    else:
        aim(o, target)
    return o


# =====================================================================
# MAIN
# =====================================================================
def generate():
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    scene = bpy.context.scene
    rng = random.Random(SEED)

    root = bpy.data.collections.get(ARENA_ROOT)
    if root is None:
        raise RuntimeError("Collection '%s' not found. Run the arena script first." % ARENA_ROOT)

    # ---- remove only our own previous objects ----
    for o in [o for o in bpy.data.objects if o.get(TAG)]:
        bpy.data.objects.remove(o, do_unlink=True)
    for me in [m for m in bpy.data.meshes if m.users == 0 and m.name.startswith("AW_")]:
        bpy.data.meshes.remove(me)

    # ---- collections ----
    top = scene.collection
    W = make_col("ASTRO_EXPLORER_WORLD", top)
    A = make_col("ASTRO_EXPLORER_ARENA", top)
    cLIGHT, cCAM, cPRES = (make_col(n, top) for n in ("LIGHTING", "CAMERAS", "PRESENTATION"))
    wc = {n: make_col(n, W) for n in (
        "Space_Background", "Nebula_Environment", "Star_Field", "Distant_Galaxies",
        "Main_Sun", "Orbital_Structures", "Asteroid_Belts", "Planet_Placeholders",
        "Planet_Position_Markers")}
    ac = {n: make_col(n, A) for n in (
        "Original_Arena_Geometry", "Arena_Details", "Obstacles", "Checkpoints",
        "Player_Start", "Planet_Markers")}

    # ---- move arena root inside ASTRO_EXPLORER_ARENA (nothing is changed or deleted) ----
    if root.name not in A.children:
        A.children.link(root)
    if root.name in top.children:
        top.children.unlink(root)

    # ---- also list arena objects in the requested sub-collections (links, not copies) ----
    def also(o, c):
        if o.name not in c.objects:
            c.objects.link(o)

    markers = {}
    platforms = []
    for o in root.all_objects:
        n = o.name
        if n.startswith("Platform_"):
            also(o, ac["Original_Arena_Geometry"])
            platforms.append(o)
        elif n.startswith("Obstacle_"):
            also(o, ac["Obstacles"])
        elif n.startswith("Checkpoint_"):
            also(o, ac["Checkpoints"])
        elif n == "Player_Start":
            also(o, ac["Player_Start"])
        elif n.startswith("Planet_Position_"):
            also(o, ac["Planet_Markers"])
            also(o, wc["Planet_Position_Markers"])
            markers[n.split("_")[3]] = o
        elif not n.startswith("Asteroid_Rock_"):
            also(o, ac["Arena_Details"])

    bpy.context.view_layer.update()
    if not platforms:
        raise RuntimeError("No Platform_* objects found in the arena.")
    plat = [p for p in platforms if p.parent is None]
    x0 = min(p.location.x - p.dimensions.x / 2 for p in plat)
    x1 = max(p.location.x + p.dimensions.x / 2 for p in plat)
    zmin = min(p.location.z for p in plat)
    zmax = max(p.location.z for p in plat)
    L = x1 - x0
    cx, zc = (x0 + x1) / 2, (zmin + zmax) / 2

    # markers: reuse the arena's; create only if missing
    for i, pl in enumerate(PLANETS):
        if pl not in markers:
            x = x0 + L * (i + 0.5) / 8
            e = add_empty("Planet_Position_%02d_%s" % (i + 1, pl), (x, 9.0, zmax + 6.5),
                          "PLAIN_AXES", 1.5, wc["Planet_Position_Markers"])
            e.show_name = True
            markers[pl] = e
    mxz = [(m.matrix_world.translation.x, m.matrix_world.translation.z) for m in markers.values()]

    def free(x, z, r=0.0):
        return all(math.hypot(x - a, z - b) > MARKER_CLEAR + r for a, b in mxz)

    # ---- materials ----
    mats = {
        "metal": pbr("AW_station_metal", "#9AA3B5", 0.7, 0.35),
        "dark": pbr("AW_station_dark", "#2C3656", 0.45, 0.45),
        "solar": pbr("AW_solar_panel", "#16286E", 0.6, 0.25, 0.25),
        "cyan": glow("AW_glow_cyan", "#5FE3F2", 3.0),
        "yellow": glow("AW_glow_yellow", "#FFC857", 3.0),
        "thruster": glow("AW_glow_thruster", "#FF9D45", 4.0),
        "orbit": glow("AW_orbit_line", "#6FB9FF", 1.6),
        "orbit2": glow("AW_orbit_line_purple", "#B07CFF", 1.4),
        "bridge": glow("AW_energy_bridge", "#3EE6FF", 4.0),
    }
    rock_mats = [pbr("AW_rock_%d" % i, h, 0.0, 0.92) for i, h in
                 enumerate(("#586786", "#3A4154", "#6A5F83", "#7B7468"))]

    make_world(scene)

    # =============== SUN ===============
    sun_x = x0 + 0.17 * L
    sun_z = zmax + 8.0 + SUN_RADIUS
    pivot = add_empty("Main_Sun_Pivot", (sun_x, SUN_DEPTH, sun_z), "SPHERE", SUN_RADIUS * 1.2,
                      wc["Main_Sun"])
    sun = add_sphere("Main_Sun", (0, 0, 0), SUN_RADIUS, sun_material(), wc["Main_Sun"],
                     pivot, 64, 32)
    for i, (hx, mult, st, pw) in enumerate((("#FFE9A8", 3.4, 5.0, 2.4),
                                            ("#FF9A2E", 5.6, 2.6, 2.0),
                                            ("#FF5A1F", 9.0, 1.2, 1.8))):
        add_plane("Main_Sun_Corona_%02d" % (i + 1), (0, 12 + i * 3, 0),
                  SUN_RADIUS * mult, SUN_RADIUS * mult,
                  glow_material("AW_corona_%d" % i, hx, st, pw), wc["Main_Sun"], pivot)
    add_light("Light_Sun_Point", "POINT", (1.0, 0.72, 0.42), 1.5e6, (0, 0, 0), cLIGHT,
              None, pivot)
    add_light("Light_Sun_Rim", "SUN", (1.0, 0.78, 0.5), 2.5, (sun_x, SUN_DEPTH, sun_z),
              cLIGHT, (cx, 0, zc))

    # =============== ORBIT LINES, BUOYS, BELTS (all around the sun) ===============
    for i, R in enumerate((80, 115, 150, 205, 265, 335)):
        th = math.radians(rng.uniform(77, 83))
        ph = math.radians(rng.uniform(-9, 9))
        mat = mats["orbit"] if i % 2 == 0 else mats["orbit2"]
        minor = 0.35 + R * 0.0017
        add_torus("Orbital_Path_%02d" % (i + 1), (0, 0, 0), R, minor, mat,
                  wc["Orbital_Structures"], pivot, (th, 0, ph), 160, 6)
        if i in (1, 3, 5):
            t = rng.uniform(0, 6.28)
            p = orient(th, ph) @ Vector((R * math.cos(t), R * math.sin(t), 0))
            add_sphere("Orbit_Buoy_%02d" % (i + 1), p, 1.6, mats["cyan"],
                       wc["Orbital_Structures"], pivot, 12, 8)

    lib = [rock_mesh("AW_RockLib_%02d" % i, rng, rock_mats[i % 4], 2 if i < 4 else 1)
           for i in range(7)]
    n_rock = [0]

    def rock(col, loc, s, parent=None):
        n_rock[0] += 1
        o = bpy.data.objects.new("Asteroid_%03d" % n_rock[0], rng.choice(lib))
        reg(o, col, parent, loc)
        o.scale = (s * rng.uniform(0.8, 1.4), s * rng.uniform(0.7, 1.1), s * rng.uniform(0.6, 1.0))
        o.rotation_euler = (rng.uniform(0, 6), rng.uniform(0, 6), rng.uniform(0, 6))

    for R, cnt, spread, smax in ((175, 420, 12, 4.5), (300, 260, 16, 5.5)):
        th, ph = math.radians(80), math.radians(-4)
        M = orient(th, ph)
        for _ in range(int(cnt * BELT_DENSITY)):
            t = rng.uniform(0, 6.2832)
            r = R + rng.uniform(-spread, spread)
            p = M @ Vector((r * math.cos(t), r * math.sin(t), rng.uniform(-7, 7)))
            rock(wc["Asteroid_Belts"], p, rng.uniform(0.6, smax), pivot)

    # floating debris behind the lane (kept off the lane and planet markers)
    for _ in range(int(90 * DEBRIS_DENSITY)):
        x = rng.uniform(x0 - 30, x1 + 30)
        z = rng.uniform(zmin - 40, zmax + 40)
        s = rng.uniform(0.7, 3.0)
        if free(x, z, s):
            rock(wc["Asteroid_Belts"], (x, rng.uniform(22, 75), z), s)

    # =============== STATIONS + BEACONS + BRIDGES ===============
    for i, (f, dz, y, sc) in enumerate(((0.36, 58, 85, 1.5), (0.63, -52, 110, 2.0),
                                        (0.88, 72, 130, 1.7)), 1):
        build_station(i, (x0 + f * L, y, zc + dz), sc, mats, wc["Orbital_Structures"], rng)

    chain = []
    for k in range(9):
        x = x0 + L * (k + 0.5) / 9
        z = zmin - 16 + 5 * math.sin(k * 1.3)
        if free(x, z):
            chain.append((x, 24.0, z))
            build_beacon("Nav_Beacon_%02d" % (k + 1), (x, 24.0, z), mats,
                         wc["Orbital_Structures"], rng)
    for k in range(len(chain) - 1):
        a = (chain[k][0], 24.0, chain[k][2] + 1.5)
        b = (chain[k + 1][0], 24.0, chain[k + 1][2] + 1.5)
        energy_bridge("Energy_Bridge_%02d" % (k + 1), a, b, mats["bridge"],
                      wc["Orbital_Structures"])

    # =============== PLANET PLACEHOLDERS (easy to hide / replace) ===============
    for i, pl in enumerate(PLANETS):
        hx, r = PLANET_LOOK[pl]
        loc = markers[pl].matrix_world.translation
        o = add_sphere("Planet_Placeholder_%02d_%s" % (i + 1, pl), loc, r,
                       pbr("AW_planet_" + pl, hx, 0.0, 0.8), wc["Planet_Placeholders"])
        o["ae_placeholder"] = True
        if pl == "Saturn":
            add_torus("Planet_Placeholder_06_Saturn_Ring", (0, 0, 0), r * 1.65, 0.12,
                      pbr("AW_saturn_ring", "#CDBB92", 0.0, 0.7), wc["Planet_Placeholders"],
                      o, (math.radians(72), 0, math.radians(-12)), 48, 6)

    # =============== NEBULA, GALAXIES, DUST, STARS ===============
    clouds = (("#7B2CBF", "#E040FB", 520, (-0.30, 0, 0.18), 560, 1.6),
              ("#1B4FD6", "#27D3E8", 560, (0.25, 0, -0.10), 600, 2.1),
              ("#C2185B", "#FF8A3D", 650, (0.55, 0, 0.30), 420, 2.6),
              ("#2A2F9E", "#8A6CD1", 700, (-0.60, 0, -0.22), 520, 1.9),
              ("#0E7C9B", "#5FE3F2", 760, (0.05, 0, 0.40), 460, 2.3),
              ("#6A1B9A", "#FF4FA8", 830, (-0.10, 0, -0.38), 500, 2.0),
              ("#1565C0", "#B388FF", 900, (0.70, 0, -0.30), 560, 1.7))
    for i, (ha, hb, y, (fx, _, fz), size, sc) in enumerate(clouds):
        add_plane("Nebula_Cloud_%02d" % (i + 1), (cx + fx * L, y, zc + fz * L),
                  size, size * 0.8, cloud_material("AW_nebula_%d" % i, ha, hb, 1.7, sc,
                                                   i * 3.7 + 1.0), wc["Nebula_Environment"],
                  None, rng.uniform(-0.5, 0.5))
    for i, (ha, hb, y, fx, fz) in enumerate((("#0B1B4A", "#33257A", 1500, 0.0, 0.0),
                                             ("#0A2E5C", "#4B2A8F", 1650, 0.4, 0.2))):
        add_plane("Background_Dust_%02d" % (i + 1), (cx + fx * L, y, zc + fz * L), 3200, 2200,
                  cloud_material("AW_dust_%d" % i, ha, hb, 0.9, 1.4, 20 + i, 0.8, 0.30, 0.75),
                  wc["Space_Background"])
    for i, (hx, hy, fx, fz, size, roll) in enumerate((
            ("#BFD6FF", "#6A8CFF", -0.55, 0.28, 110, 0.4),
            ("#FFE1A8", "#C77DFF", 0.62, -0.25, 90, -0.5),
            ("#FFB3E6", "#7C4DFF", 0.05, 0.42, 75, 0.9),
            ("#A8F0FF", "#3F7BFF", 0.40, 0.30, 65, -0.2))):
        gm = cloud_material("AW_galaxy_%d" % i, hx, hy, 3.2, 3.5, 40 + i * 5, 3.0, 0.30, 0.70)
        g = add_plane("Galaxy_%02d" % (i + 1), (cx + fx * L, 1100, zc + fz * L),
                      size, size * 0.38, gm, wc["Distant_Galaxies"], None, roll)

    star_mats = (glow("AW_star_white", "#FFFFFF", 6.0), glow("AW_star_blue", "#9CC4FF", 6.0),
                 glow("AW_star_warm", "#FFD9A0", 6.0))
    for nm, cnt, m in (("Stars_White", int(STAR_COUNT * 0.6), star_mats[0]),
                       ("Stars_Blue", int(STAR_COUNT * 0.25), star_mats[1]),
                       ("Stars_Warm", int(STAR_COUNT * 0.15), star_mats[2])):
        star_object(nm + "_Slab", rng, cnt, m, wc["Star_Field"], cx, zc, False)
        star_object(nm + "_Dome", rng, cnt // 6, m, wc["Star_Field"], cx, zc, True)

    # =============== LIGHTS ===============
    add_light("Light_Fill_Blue", "SUN", (0.45, 0.6, 1.0), 1.0, (cx, -60, zc + 60), cLIGHT,
              (cx, 0, zc))
    add_light("Light_Rim_Purple", "SUN", (0.7, 0.4, 1.0), 1.0, (cx, 60, zc + 60), cLIGHT,
              (cx, 0, zc))

    # =============== CAMERAS ===============
    add_camera("Camera_World_Composition", (cx, -400, zc + 12), None, cPRES,
               ortho=L * 1.12, rot=(math.radians(90), 0, 0))
    start = min(plat, key=lambda p: p.location.x)
    gameplay_cam = add_camera("Camera_Gameplay_SideView",
                              (start.location.x - 2.0, -15.5, start.location.z + 2.8), None, cCAM, 30.0,
                              None, (math.radians(84), 0, 0))
    add_camera("Camera_Presentation_Overview", (cx - 0.25 * L, -230, zc + 85), (cx, 0, zc + 15),
               cPRES, 22.0)
    scene.camera = gameplay_cam
    scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
    for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try:
            scene.render.engine = eng
            break
        except TypeError:
            continue

    print("\n=== ASTRO EXPLORER WORLD ===")
    print("Arena x: %.1f .. %.1f | z: %.1f .. %.1f" % (x0, x1, zmin, zmax))
    print("Sun at (%.1f, %.1f, %.1f), radius %.1f" % (sun_x, SUN_DEPTH, sun_z, SUN_RADIUS))
    print("Asteroids: %d | markers: %d" % (n_rock[0], len(markers)))
    print("Done. Press Numpad 0 to view Camera_World_Composition.")
    print("Tips: di viewport, View > Sidebar > View > Clip End = 5000 supaya bintang terlihat.")


if __name__ == "__main__":
    generate()
