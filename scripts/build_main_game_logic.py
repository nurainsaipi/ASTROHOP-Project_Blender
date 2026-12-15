"""
Build Main_Game.blend cleanly from FileKu/arenadraft2.blend (arena, world,
Player cube + movement, Camera, kill zone) combined with Astronaut_Ready.blend,
planet/quiz/checkpoint/win triggers, Logic Node trees, and Menu/Win/Game_Over scenes.

Run inside UPBGE 0.50:
    blender.exe -b FileKu/arenadraft2.blend --python scripts/build_main_game_logic.py
"""

import math
import os
import bpy
import bmesh
from mathutils import Vector
import bge_netlogic
from bge_netlogic.utilities import add_tree_to_active_objects

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILEKU_BLEND = os.path.join(ROOT_DIR, "FileKu", "arenadraft2.blend")
MAIN_GAME_BLEND = os.path.join(ROOT_DIR, "Main_Game.blend")
ASTRO_BLEND = os.path.join(ROOT_DIR, "assets", "characters", "Astronaut_Ready.blend")
RUNTIME_PY = os.path.join(ROOT_DIR, "scripts", "astrohop_runtime.py")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def ensure_prop(obj, name, ptype, value):
    prop = obj.game.properties.get(name)
    if prop is None:
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.game_property_new(type=ptype, name=name)
        prop = obj.game.properties.get(name)
    if prop is not None:
        prop.type = ptype
        prop.value = value
    return prop


def platform_top_z(plat_name):
    obj = bpy.data.objects[plat_name]
    return max((obj.matrix_world @ Vector(c)).z for c in obj.bound_box)


def make_trigger_box(name, loc, size, col, visible_mat=None):
    old = bpy.data.objects.get(name)
    if old is not None:
        bpy.data.objects.remove(old, do_unlink=True)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= size[0]
        v.co.y *= size[1]
        v.co.z *= size[2]
    me = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(me)
    bm.free()
    if visible_mat is not None:
        me.materials.append(visible_mat)
    obj = bpy.data.objects.new(name, me)
    col.objects.link(obj)
    obj.location = loc
    obj.hide_render = visible_mat is None
    obj.display_type = "WIRE" if visible_mat is None else "TEXTURED"
    obj.game.physics_type = "SENSOR"
    obj.game.use_collision_bounds = True
    obj.game.collision_bounds_type = "BOX"
    return obj


def make_glow_mat(name, rgba):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = rgba
    em.inputs["Strength"].default_value = 3.2
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    mat.diffuse_color = rgba
    return mat


def make_ring_beacon(name, loc, mat, col, major=1.2, minor=0.09):
    old = bpy.data.objects.get(name)
    if old is not None:
        bpy.data.objects.remove(old, do_unlink=True)
    bpy.ops.mesh.primitive_torus_add(
        major_radius=major, minor_radius=minor,
        major_segments=32, minor_segments=8,
        location=loc, rotation=(math.radians(90), 0, 0)
    )
    obj = bpy.context.active_object
    obj.name = name
    obj.data.name = name + "_mesh"
    obj.data.materials.append(mat)
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)
    obj.game.physics_type = "NO_COLLISION"
    return obj


def make_pad_disc(name, loc, mat, col, radius=1.8):
    old = bpy.data.objects.get(name)
    if old is not None:
        bpy.data.objects.remove(old, do_unlink=True)
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=24, radius=radius, depth=0.12, location=loc
    )
    obj = bpy.context.active_object
    obj.name = name
    obj.data.name = name + "_mesh"
    obj.data.materials.append(mat)
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)
    obj.game.physics_type = "NO_COLLISION"
    return obj


def bind_tree(obj, tree):
    from bge_netlogic.utilities import make_valid_name, check_uplogic_module
    check_uplogic_module()
    mod_file = f"nl_{make_valid_name(tree.name).lower()}.py"
    if bpy.data.texts.get(mod_file) is None:
        bpy.data.texts.new(mod_file)
    for o in bpy.context.scene.objects:
        o.select_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    add_tree_to_active_objects(tree)


def reset_tree(name):
    nt = bpy.data.node_groups.get(name)
    if nt is None or nt.bl_idname != "BGELogicTree":
        if nt is not None:
            bpy.data.node_groups.remove(nt)
        nt = bpy.data.node_groups.new(name, "BGELogicTree")
    nt.nodes.clear()
    return nt


def link(nt, out_socket, in_socket):
    return nt.links.new(out_socket, in_socket)


def new_node(nt, bl_idname, loc=(0, 0)):
    n = nt.nodes.new(bl_idname)
    n.location = loc
    return n


def add_run_py(nt, cond_out, text_block, func_name, args_list=None, loc=(0, 0)):
    n = new_node(nt, "NLParameterPythonModuleFunction", loc)
    n.mode = "1"
    if cond_out is not None:
        link(nt, cond_out, n.inputs[0])
    n.inputs[1].default_value = text_block
    n.inputs[2].default_value = func_name
    if args_list:
        for idx, arg_val in enumerate(args_list):
            sock = n.inputs.new("NodeSocketLogicArgumentItem", "Argument")
            if isinstance(arg_val, int):
                iv = new_node(nt, "LogicNodeSimpleValue", (loc[0] - 200, loc[1] - 60 * (idx + 1)))
                iv.value_type = "1"
                iv.inputs[1].default_value = arg_val
                link(nt, iv.outputs[1], sock)
            else:
                link(nt, arg_val, sock)
    return n


def remove_stray_component(obj, module_name, tree_name):
    while True:
        removed = False
        for i, c in enumerate(list(obj.game.components)):
            if c.module == module_name:
                for o in bpy.context.scene.objects:
                    o.select_set(False)
                obj.select_set(True)
                bpy.context.view_layer.objects.active = obj
                bpy.ops.logic.python_component_remove(index=i)
                removed = True
                break
        if not removed:
            break
    while True:
        removed_t = False
        for i, t in enumerate(list(obj.logic_trees)):
            if t.tree_name == tree_name:
                obj.logic_trees.remove(i)
                removed_t = True
                break
        if not removed_t:
            break
    prop_key = f"NL__{tree_name}"
    if prop_key in obj.game.properties:
        for o in bpy.context.scene.objects:
            o.select_set(False)
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        idx = list(obj.game.properties.keys()).index(prop_key)
        bpy.ops.object.game_property_remove(index=idx)


# ---------------------------------------------------------------------------
# Step 1: Setup Game Scene from FileKu/arenadraft2.blend + Append Astronaut
# ---------------------------------------------------------------------------

def setup_game_scene():
    # Ensure we always start cleanly from FileKu/arenadraft2.blend
    if os.path.abspath(bpy.data.filepath or "") != os.path.abspath(FILEKU_BLEND):
        bpy.ops.wm.open_mainfile(filepath=FILEKU_BLEND)

    # Rename primary scene to "Game"
    game_scene = bpy.data.scenes.get("Game") or bpy.data.scenes[0]
    game_scene.name = "Game"
    bpy.context.window.scene = game_scene

    # Embed astrohop_runtime.py into bpy.data.texts
    with open(RUNTIME_PY, "r", encoding="utf-8") as f:
        code = f.read()
    txt_runtime = bpy.data.texts.get("astrohop_runtime.py") or bpy.data.texts.new("astrohop_runtime.py")
    txt_runtime.from_string(code)

    # Remove previous Astronaut objects & actions if re-running
    old_astro_col = bpy.data.collections.get("Astronaut")
    if old_astro_col is not None:
        for o in list(old_astro_col.objects):
            bpy.data.objects.remove(o, do_unlink=True)
        bpy.data.collections.remove(old_astro_col)
    for act in list(bpy.data.actions):
        if act.name.startswith(("Astronaut_", "Flag_")):
            bpy.data.actions.remove(act)

    # Append Astronaut collection AND all its Actions from Astronaut_Ready.blend
    with bpy.data.libraries.load(ASTRO_BLEND, link=False) as (data_from, data_to):
        data_to.collections = ["Astronaut"]
        data_to.actions = list(data_from.actions)
    for act in data_to.actions:
        if act is not None:
            act.use_fake_user = True
    for col in data_to.collections:
        if col is not None and col.name not in game_scene.collection.children:
            game_scene.collection.children.link(col)

    # Preserve Player cube from FileKu right on Platform_Start, enlarged to ~2.4 x 2.4 x 3.6
    # (keep object scale = 1.0, resize mesh vertices so CHARACTER BOX bounds match cleanly)
    player = bpy.data.objects["Player"]
    player.scale = (1.0, 1.0, 1.0)
    if player.type == "MESH" and player.data and len(player.data.vertices) > 0:
        xs = [v.co.x for v in player.data.vertices]
        ys = [v.co.y for v in player.data.vertices]
        zs = [v.co.z for v in player.data.vertices]
        cx = 0.5 * (min(xs) + max(xs))
        cy = 0.5 * (min(ys) + max(ys))
        cz = 0.5 * (min(zs) + max(zs))
        cur_w = max(max(xs) - min(xs), 0.001)
        cur_d = max(max(ys) - min(ys), 0.001)
        cur_h = max(max(zs) - min(zs), 0.001)
        sx = 2.4 / cur_w
        sy = 2.4 / cur_d
        sz = 3.6 / cur_h
        for v in player.data.vertices:
            v.co.x = (v.co.x - cx) * sx
            v.co.y = (v.co.y - cy) * sy
            v.co.z = (v.co.z - cz) * sz
        player.data.update()

    bpy.context.view_layer.update()
    start_top_z = platform_top_z("Platform_Start")
    player.location.z = start_top_z + 1.82
    player.hide_viewport = False
    player.hide_render = False
    player.display_type = "WIRE"  # Cube remains clearly visible in viewport around Astronaut
    player.game.physics_type = "CHARACTER"
    player.game.use_collision_bounds = True
    player.game.collision_bounds_type = "BOX"
    player.game.jump_max = 3
    player.game.jump_speed = 16.0
    player.game.fall_speed = 10.0
    player.game.step_height = 0.35

    # Align Player_Start to Player's exact starting location on Platform_Start
    pstart = bpy.data.objects["Player_Start"]
    pstart.location = player.location.copy()

    # Parent Astronaut_Rig_Root inside the 2.4x2.4x3.6 Player cube (bigger & taller character)
    rig_root = bpy.data.objects["Astronaut_Rig_Root"]
    rig_root.parent = player
    rig_root.location = (0.0, 0.0, -1.78)
    rig_root.rotation_euler = (0.0, 0.0, 0.0)
    rig_root.scale = (1.85, 1.85, 2.05)

    lane_y = float(player.location.y)

    # Player game properties
    ensure_prop(player, "is_player", "BOOL", True)
    ensure_prop(player, "score", "INT", 0)
    ensure_prop(player, "Score", "INT", 0)
    ensure_prop(player, "lives", "INT", 3)
    ensure_prop(player, "planets_done", "INT", 0)
    ensure_prop(player, "lane_y", "FLOAT", lane_y)
    ensure_prop(player, "checkpoint_x", "FLOAT", float(player.location.x))
    ensure_prop(player, "checkpoint_y", "FLOAT", lane_y)
    ensure_prop(player, "checkpoint_z", "FLOAT", float(player.location.z + 0.15))
    ensure_prop(player, "ui_lock", "BOOL", False)
    ensure_prop(player, "game_won", "BOOL", False)
    ensure_prop(player, "facing", "INT", 1)

    # Create / clean Game_Triggers collection
    old_trig = bpy.data.collections.get("Game_Triggers")
    if old_trig is not None:
        for o in list(old_trig.objects):
            bpy.data.objects.remove(o, do_unlink=True)
        bpy.data.collections.remove(old_trig)
    trig_col = bpy.data.collections.new("Game_Triggers")
    game_scene.collection.children.link(trig_col)

    mat_beacon = make_glow_mat("Mat_Beacon_Yellow", (1.0, 0.78, 0.25, 1.0))
    mat_cp = make_glow_mat("Mat_Checkpoint_Green", (0.11, 0.62, 0.46, 1.0))
    mat_win = make_glow_mat("Mat_Win_Gold", (1.0, 0.85, 0.20, 1.0))

    # Arena centerline Y (all platforms in FileKu sit at Y = -17.72)
    plat_y = bpy.data.objects["Platform_Start"].location.y

    # 8 Planet Triggers & Visual Beacons placed on actual FileKu platforms
    p_start = bpy.data.objects["Platform_Start"]
    p_s04 = bpy.data.objects["Platform_Small_04"]
    p_l01 = bpy.data.objects["Platform_Large_01"]
    p_a04 = bpy.data.objects["Platform_Asteroid_04"]
    p_e01 = bpy.data.objects["Platform_Elevated_01"]
    p_s07 = bpy.data.objects["Platform_Small_07"]
    p_l02 = bpy.data.objects["Platform_Large_02"]
    p_l03 = bpy.data.objects["Platform_Large_03"]
    p_w01 = bpy.data.objects["Platform_Walkway_01"]
    p_l04 = bpy.data.objects["Platform_Large_04"]
    p_s15 = bpy.data.objects["Platform_Small_15"]
    p_l05 = bpy.data.objects["Platform_Large_05"]
    p_final = bpy.data.objects["Platform_Final"]

    planet_spots = [
        (1, -454.0, platform_top_z("Platform_Start")),
        (2, p_s04.location.x, platform_top_z("Platform_Small_04")),
        (3, p_a04.location.x - 8.0, platform_top_z("Platform_Asteroid_04")),
        (4, p_s07.location.x, platform_top_z("Platform_Small_07")),
        (5, p_l03.location.x - 4.0, platform_top_z("Platform_Large_03")),
        (6, p_l04.location.x - 16.0, platform_top_z("Platform_Large_04")),
        (7, p_s15.location.x, platform_top_z("Platform_Small_15")),
        (8, p_final.location.x - 20.0, platform_top_z("Platform_Final")),
    ]
    planet_triggers = []
    for idx, px, top_z in planet_spots:
        tz = top_z + 1.8
        t_obj = make_trigger_box(f"Trigger_Planet_{idx:02d}", (px, plat_y, tz), (3.0, 12.0, 3.8), trig_col)
        make_ring_beacon(f"Planet_Beacon_{idx:02d}", (px, lane_y, tz), mat_beacon, trig_col)
        planet_triggers.append((idx, t_obj))

    # Quiz Triggers (2..8) on walkable platforms ahead of each planet
    quiz_spots = [
        (2, p_l01.location.x - 14.0, platform_top_z("Platform_Large_01")),
        (3, p_e01.location.x, platform_top_z("Platform_Elevated_01")),
        (4, p_l02.location.x - 14.0, platform_top_z("Platform_Large_02")),
        (5, p_w01.location.x, platform_top_z("Platform_Walkway_01")),
        (6, p_l04.location.x + 15.0, platform_top_z("Platform_Large_04")),
        (7, p_l05.location.x, platform_top_z("Platform_Large_05")),
        (8, p_final.location.x - 2.0, platform_top_z("Platform_Final")),
    ]
    quiz_triggers = []
    for q_idx, qx, top_z in quiz_spots:
        q_obj = make_trigger_box(f"Trigger_Quiz_{q_idx:02d}", (qx, plat_y, top_z + 1.8), (3.0, 12.0, 3.8), trig_col)
        quiz_triggers.append((q_idx, q_obj))

    # Checkpoint Triggers (1..3) aligned to Checkpoint_01..03
    cp_plats = {1: "Platform_Large_01", 2: "Platform_Large_02", 3: "Platform_Large_04"}
    cp_triggers = []
    for c_idx in (1, 2, 3):
        cp = bpy.data.objects[f"Checkpoint_{c_idx:02d}"]
        top_z = platform_top_z(cp_plats[c_idx])
        c_obj = make_trigger_box(f"Trigger_Checkpoint_{c_idx:02d}", (cp.location.x, plat_y, top_z + 1.8), (3.2, 12.0, 3.8), trig_col)
        make_pad_disc(f"Checkpoint_Pad_{c_idx:02d}", (cp.location.x, lane_y, top_z + 0.06), mat_cp, trig_col)
        cp_triggers.append((c_idx, c_obj))

    # Final Win Flag Trigger on Platform_Final
    final_top_z = platform_top_z("Platform_Final")
    win_x = p_final.location.x + 16.0
    win_trigger = make_trigger_box("Trigger_Win_Flag", (win_x, plat_y, final_top_z + 1.8), (3.6, 12.0, 3.8), trig_col)
    make_pad_disc("Win_Flag_Pad", (win_x, lane_y, final_top_z + 0.08), mat_win, trig_col, radius=2.2)

    # Preserve FileKu's Camera framing, unparent cleanly & remove Mouse Look
    cam = bpy.data.objects["Camera"]
    cam_world_loc = cam.matrix_world.translation.copy()
    cam.parent = None
    cam.location = cam_world_loc
    cam.scale = (1.0, 1.0, 1.0)
    cam.rotation_euler = (math.radians(88.6), 0.0, 0.0)
    cam.data.lens = 50.0
    cam.data.clip_end = 6000.0
    cam.game.physics_type = "NO_COLLISION"
    game_scene.camera = cam

    # Ensure kill zone has positive scale and detects Player collisions cleanly
    kz = bpy.data.objects["kill zone"]
    kz.scale = (abs(kz.scale.x), abs(kz.scale.y), max(abs(kz.scale.z), 2.0))
    kz.game.physics_type = "SENSOR"
    kz.game.use_collision_bounds = True
    kz.game.collision_bounds_type = "BOX"
    kz.game.use_ghost = True
    kz.hide_render = True

    cam_target = bpy.data.objects.new("Camera_Target", None)
    trig_col.objects.link(cam_target)
    cam_target.location = (player.location.x + 5.0, player.location.y - 98.9, player.location.z + 4.2)

    gm = bpy.data.objects.new("Game_Manager", None)
    trig_col.objects.link(gm)

    return game_scene, txt_runtime, player, cam, cam_target, gm, planet_triggers, quiz_triggers, cp_triggers, win_trigger


# ---------------------------------------------------------------------------
# Step 2: Build / Upgrade Logic Node Trees in Game Scene
# ---------------------------------------------------------------------------

def new_gate(nt, gate_type, loc=(0, 0)):
    n = new_node(nt, "LogicNodeLogicGate", loc)
    n.gate = gate_type  # '0'=AND, '1'=OR, '3'=NOT
    return n


def new_key(nt, key_code, input_type="1", loc=(0, 0)):
    n = new_node(nt, "NLKeyPressedCondition", loc)
    n.input_type = input_type
    n.inputs[0].default_value = key_code
    return n


def build_player_tree(player):
    nt = reset_tree("Player")

    on_upd = new_node(nt, "NLOnUpdateConditionNode", (-800, 300))
    get_player = new_node(nt, "NLActionFindObjectNode", (-800, 140))
    get_player.inputs[0].default_value = player

    get_arm = new_node(nt, "NLActionFindObjectNode", (-800, -40))
    get_arm.inputs[0].default_value = bpy.data.objects["Astronaut_Armature"]

    # Check ui_lock == False
    get_lock = new_node(nt, "NLGameObjectPropertyParameterNode", (-600, 420))
    get_lock.inputs[0].default_value = player
    get_lock.inputs[1].default_value = "ui_lock"

    not_locked = new_gate(nt, "3", (-400, 420))
    link(nt, get_lock.outputs[0], not_locked.inputs[0])

    # Walk keys: D / Right vs A / Left (matches FileKu speed 0.15)
    k_d = new_key(nt, "D", "1", (-600, 220))
    k_r = new_key(nt, "RIGHT_ARROW", "1", (-600, 120))

    or_r = new_gate(nt, "1", (-400, 170))
    link(nt, k_d.outputs[0], or_r.inputs[0])
    link(nt, k_r.outputs[0], or_r.inputs[1])

    k_a = new_key(nt, "A", "1", (-600, 0))
    k_l = new_key(nt, "LEFT_ARROW", "1", (-600, -100))

    or_l = new_gate(nt, "1", (-400, -50))
    link(nt, k_a.outputs[0], or_l.inputs[0])
    link(nt, k_l.outputs[0], or_l.inputs[1])

    # dir_raw = right - left
    math_sub = new_node(nt, "LogicNodeMath", (-200, 80))
    math_sub.operator = "1"  # SUBTRACT
    link(nt, or_r.outputs[0], math_sub.inputs[0])
    link(nt, or_l.outputs[0], math_sub.inputs[1])

    # speed = dir_raw * 0.15 (FileKu walk speed)
    math_spd = new_node(nt, "LogicNodeMath", (0, 80))
    math_spd.operator = "2"  # MULTIPLY
    link(nt, math_sub.outputs[0], math_spd.inputs[0])
    math_spd.inputs[1].default_value = 0.15

    # gate by not_locked
    math_gate = new_node(nt, "LogicNodeMath", (180, 120))
    math_gate.operator = "2"  # MULTIPLY
    link(nt, math_spd.outputs[0], math_gate.inputs[0])
    link(nt, not_locked.outputs[0], math_gate.inputs[1])

    vec_walk = new_node(nt, "NLParameterVector3SimpleNode", (360, 120))
    link(nt, math_gate.outputs[0], vec_walk.inputs[0])

    walk_node = new_node(nt, "NLActionSetCharacterWalkDir", (560, 180))
    walk_node.local = False
    link(nt, on_upd.outputs[0], walk_node.inputs[0])
    link(nt, get_player.outputs[0], walk_node.inputs[1])
    link(nt, vec_walk.outputs[0], walk_node.inputs[2])

    # Jump: W (from FileKu) or SPACE + not_locked
    k_w = new_key(nt, "W", "0", (-600, -240))
    k_sp = new_key(nt, "SPACE", "0", (-600, -340))

    or_jmp = new_gate(nt, "1", (-380, -290))
    link(nt, k_w.outputs[0], or_jmp.inputs[0])
    link(nt, k_sp.outputs[0], or_jmp.inputs[1])

    and_jmp = new_gate(nt, "0", (-180, -240))
    link(nt, or_jmp.outputs[0], and_jmp.inputs[0])
    link(nt, not_locked.outputs[0], and_jmp.inputs[1])

    jump_node = new_node(nt, "NLActionCharacterJump", (100, -240))
    link(nt, and_jmp.outputs[0], jump_node.inputs[0])
    link(nt, get_player.outputs[0], jump_node.inputs[1])

    # Animation State Machine using Get Physics Info + Play Animation
    phys_info = new_node(nt, "NLActionGetCharacterInfo", (-400, -480))
    link(nt, get_player.outputs[0], phys_info.inputs[0])

    on_ground = phys_info.outputs[4]  # ON_GROUND
    in_air = new_gate(nt, "3", (-180, -480))
    link(nt, on_ground, in_air.inputs[0])

    is_moving_dir = new_gate(nt, "1", (-180, -380))
    link(nt, or_r.outputs[0], is_moving_dir.inputs[0])
    link(nt, or_l.outputs[0], is_moving_dir.inputs[1])

    is_moving = new_gate(nt, "0", (20, -380))
    link(nt, is_moving_dir.outputs[0], is_moving.inputs[0])
    link(nt, not_locked.outputs[0], is_moving.inputs[1])

    cond_walk = new_gate(nt, "0", (220, -380))
    link(nt, on_ground, cond_walk.inputs[0])
    link(nt, is_moving.outputs[0], cond_walk.inputs[1])

    not_moving = new_gate(nt, "3", (20, -520))
    link(nt, is_moving.outputs[0], not_moving.inputs[0])

    cond_idle = new_gate(nt, "0", (220, -520))
    link(nt, on_ground, cond_idle.inputs[0])
    link(nt, not_moving.outputs[0], cond_idle.inputs[1])

    # Play Jump
    anim_jump = new_node(nt, "NLActionPlayActionNode", (500, -240))
    link(nt, in_air.outputs[0], anim_jump.inputs[0])
    link(nt, get_arm.outputs[0], anim_jump.inputs[1])
    anim_jump.inputs[2].default_value = bpy.data.actions["Astronaut_Jump"]
    anim_jump.inputs[3].default_value = 1.0
    anim_jump.inputs[4].default_value = 20.0
    anim_jump.inputs[7].default_value = "bge.logic.KX_ACTION_MODE_PLAY"
    anim_jump.inputs[11].default_value = 3.0

    # Play Walk
    anim_walk = new_node(nt, "NLActionPlayActionNode", (500, -440))
    link(nt, cond_walk.outputs[0], anim_walk.inputs[0])
    link(nt, get_arm.outputs[0], anim_walk.inputs[1])
    anim_walk.inputs[2].default_value = bpy.data.actions["Astronaut_Walk"]
    anim_walk.inputs[3].default_value = 1.0
    anim_walk.inputs[4].default_value = 24.0
    anim_walk.inputs[7].default_value = "bge.logic.KX_ACTION_MODE_LOOP"
    anim_walk.inputs[11].default_value = 3.0

    # Play Idle
    anim_idle = new_node(nt, "NLActionPlayActionNode", (500, -640))
    link(nt, cond_idle.outputs[0], anim_idle.inputs[0])
    link(nt, get_arm.outputs[0], anim_idle.inputs[1])
    anim_idle.inputs[2].default_value = bpy.data.actions["Astronaut_Idle"]
    anim_idle.inputs[3].default_value = 1.0
    anim_idle.inputs[4].default_value = 60.0
    anim_idle.inputs[7].default_value = "bge.logic.KX_ACTION_MODE_LOOP"
    anim_idle.inputs[11].default_value = 4.0

    bind_tree(player, nt)


def build_respawn_chain(nt, trigger_out, player, txt_runtime, gameover_scene, y_offset=0):
    # lives = lives - 1
    mod_lives = new_node(nt, "NLAddToGameObjectGamePropertyActionNode", (-150, y_offset))
    mod_lives.operator = "SUB"
    link(nt, trigger_out, mod_lives.inputs[0])
    mod_lives.inputs[1].default_value = player
    mod_lives.inputs[2].default_value = "lives"
    mod_lives.inputs[3].default_value = 1.0

    # Read updated lives
    get_lives = new_node(nt, "NLGameObjectPropertyParameterNode", (60, y_offset - 120))
    get_lives.inputs[0].default_value = player
    get_lives.inputs[1].default_value = "lives"

    cmp_alive = new_node(nt, "NLConditionLogicOperation", (260, y_offset))
    cmp_alive.operator = "2"  # >
    link(nt, get_lives.outputs[0], cmp_alive.inputs[0])
    cmp_alive.inputs[1].default_value = "0.0"

    and_alive = new_gate(nt, "0", (460, y_offset + 80))
    link(nt, mod_lives.outputs[0], and_alive.inputs[0])
    link(nt, cmp_alive.outputs[0], and_alive.inputs[1])

    not_alive = new_gate(nt, "3", (460, y_offset - 120))
    link(nt, cmp_alive.outputs[0], not_alive.inputs[0])

    and_dead = new_gate(nt, "0", (640, y_offset - 120))
    link(nt, mod_lives.outputs[0], and_dead.inputs[0])
    link(nt, not_alive.outputs[0], and_dead.inputs[1])

    # Alive -> teleport to (checkpoint_x, checkpoint_y, checkpoint_z)
    gx = new_node(nt, "NLGameObjectPropertyParameterNode", (260, y_offset + 220))
    gx.inputs[0].default_value = player
    gx.inputs[1].default_value = "checkpoint_x"

    gy = new_node(nt, "NLGameObjectPropertyParameterNode", (260, y_offset + 150))
    gy.inputs[0].default_value = player
    gy.inputs[1].default_value = "checkpoint_y"

    gz = new_node(nt, "NLGameObjectPropertyParameterNode", (260, y_offset + 80))
    gz.inputs[0].default_value = player
    gz.inputs[1].default_value = "checkpoint_z"

    comb = new_node(nt, "NLParameterVector3SimpleNode", (480, y_offset + 220))
    link(nt, gx.outputs[0], comb.inputs[0])
    link(nt, gy.outputs[0], comb.inputs[1])
    link(nt, gz.outputs[0], comb.inputs[2])

    tp = new_node(nt, "NLSetObjectAttributeActionNode", (700, y_offset + 120))
    tp.value_type = "worldPosition"
    link(nt, and_alive.outputs[0], tp.inputs[0])
    tp.inputs[2].default_value = player
    link(nt, comb.outputs[0], tp.inputs[3])

    # Dead -> save score & switch to Game_Over scene
    save_py = add_run_py(nt, and_dead.outputs[0], txt_runtime, "save_score_on_gameover", loc=(820, y_offset - 120))
    set_go = new_node(nt, "NLSetScene", (1060, y_offset - 120))
    link(nt, save_py.outputs[0], set_go.inputs[0])
    set_go.inputs[1].default_value = gameover_scene


def build_kill_zone_tree(kz, player, txt_runtime, gameover_scene):
    nt = reset_tree("kill_zone")
    col_node = new_node(nt, "NLConditionCollisionNode", (-400, 0))
    col_node.pulse = False
    col_node.inputs[0].default_value = kz
    col_node.inputs[2].default_value = "is_player"

    add_run_py(nt, col_node.outputs[0], txt_runtime, "on_player_fell", loc=(-100, 0))
    bind_tree(kz, nt)


def build_fall_system_tree(player, txt_runtime, gameover_scene):
    nt = reset_tree("Fall_System")
    on_upd = new_node(nt, "NLOnUpdateConditionNode", (-750, 0))
    get_pos = new_node(nt, "NLObjectAttributeParameterNode", (-560, 0))
    get_pos.attr_name = "worldPosition"
    get_pos.inputs[0].default_value = player

    sep = new_node(nt, "NLParameterVector3SplitNode", (-360, 0))
    link(nt, get_pos.outputs[1], sep.inputs[0])

    cmp_z = new_node(nt, "NLConditionLogicOperation", (-180, 120))
    cmp_z.operator = "3"  # <
    link(nt, sep.outputs[2], cmp_z.inputs[0])
    cmp_z.inputs[1].default_value = "2.0"

    and_fall = new_gate(nt, "0", (-180, -40))
    link(nt, on_upd.outputs[0], and_fall.inputs[0])
    link(nt, cmp_z.outputs[0], and_fall.inputs[1])

    add_run_py(nt, and_fall.outputs[0], txt_runtime, "on_player_fell", loc=(80, -40))
    bind_tree(player, nt)


def build_camera_follow_tree(cam, player, cam_target):
    # Camera follow is handled smoothly every frame in astrohop_runtime.update_game().
    # Clean any old/duplicate Logic Node components from Camera so nothing conflicts.
    remove_stray_component(player, "nl_camera_follow", "Camera_Follow")
    remove_stray_component(cam, "nl_camera_follow", "Camera_Follow")
    remove_stray_component(cam, "nl_game_logic", "Game_Logic")
    remove_stray_component(cam, "nl_logic_node_editor001", "Logic Node Editor.001")

    for old_name in ("Logic Node Editor.001", "Camera_Follow"):
        old_nt = bpy.data.node_groups.get(old_name)
        if old_nt is not None:
            bpy.data.node_groups.remove(old_nt)


def build_game_logic_tree(gm, player, txt_runtime, menu_scene, planet_triggers, quiz_triggers, cp_triggers, win_trigger):
    nt = reset_tree("Game_Logic")

    on_init = new_node(nt, "NLOnInitConditionNode", (-600, 320))
    add_run_py(nt, on_init.outputs[0], txt_runtime, "init_game", loc=(-360, 320))

    on_upd = new_node(nt, "NLOnUpdateConditionNode", (-600, 180))
    add_run_py(nt, on_upd.outputs[0], txt_runtime, "update_game", loc=(-360, 180))

    # Esc -> Menu
    k_esc = new_key(nt, "ESC", "0", (-600, 40))
    set_menu = new_node(nt, "NLSetScene", (-360, 40))
    link(nt, k_esc.outputs[0], set_menu.inputs[0])
    set_menu.inputs[1].default_value = menu_scene

    # Planet Triggers 1..8
    for idx, t_obj in planet_triggers:
        y = -120 * idx
        col_n = new_node(nt, "NLConditionCollisionNode", (-600, y))
        col_n.pulse = False
        col_n.inputs[0].default_value = t_obj
        col_n.inputs[2].default_value = "is_player"
        add_run_py(nt, col_n.outputs[0], txt_runtime, "on_planet_touched", args_list=[idx], loc=(-320, y))

    # Quiz Triggers 2..8
    for q_idx, q_obj in quiz_triggers:
        y = -120 * (q_idx - 1)
        col_n = new_node(nt, "NLConditionCollisionNode", (120, y))
        col_n.pulse = False
        col_n.inputs[0].default_value = q_obj
        col_n.inputs[2].default_value = "is_player"
        add_run_py(nt, col_n.outputs[0], txt_runtime, "on_quiz_triggered", args_list=[q_idx], loc=(400, y))

    # Checkpoint Triggers 1..3
    for c_idx, c_obj in cp_triggers:
        y = 320 - 140 * c_idx
        col_n = new_node(nt, "NLConditionCollisionNode", (120, y))
        col_n.pulse = False
        col_n.inputs[0].default_value = c_obj
        col_n.inputs[2].default_value = "is_player"
        add_run_py(nt, col_n.outputs[0], txt_runtime, "on_checkpoint_reached", args_list=[c_idx], loc=(400, y))

    # Win Flag Trigger
    col_win = new_node(nt, "NLConditionCollisionNode", (800, 260))
    col_win.pulse = False
    col_win.inputs[0].default_value = win_trigger
    col_win.inputs[2].default_value = "is_player"
    add_run_py(nt, col_win.outputs[0], txt_runtime, "on_win_flag", loc=(1060, 260))

    bind_tree(gm, nt)


# ---------------------------------------------------------------------------
# Step 3: Build Clean Menu, Win, and Game_Over Scenes (No Arena Duplicates!)
# ---------------------------------------------------------------------------

def make_ui_scene(scene_name, tree_name, py_func, txt_runtime):
    sc = bpy.data.scenes.get(scene_name)
    if sc is not None:
        bpy.data.scenes.remove(sc)
    sc = bpy.data.scenes.new(scene_name)
    bpy.context.window.scene = sc

    w = bpy.data.worlds.get("AstroHop_UI_World") or bpy.data.worlds.new("AstroHop_UI_World")
    w.use_nodes = True
    nt_w = w.node_tree
    bg = nt_w.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.008, 0.014, 0.055, 1.0)
    sc.world = w

    cam_name = f"Camera_{scene_name}"
    old_cam = bpy.data.objects.get(cam_name)
    if old_cam is not None:
        bpy.data.objects.remove(old_cam, do_unlink=True)
    cam_data = bpy.data.cameras.new(cam_name)
    cam_obj = bpy.data.objects.new(cam_name, cam_data)
    sc.collection.objects.link(cam_obj)
    cam_obj.location = (0, -10, 0)
    cam_obj.rotation_euler = (math.radians(90), 0, 0)
    sc.camera = cam_obj

    ctrl_name = f"{scene_name}_Controller"
    old_ctrl = bpy.data.objects.get(ctrl_name)
    if old_ctrl is not None:
        bpy.data.objects.remove(old_ctrl, do_unlink=True)
    ctrl = bpy.data.objects.new(ctrl_name, None)
    sc.collection.objects.link(ctrl)

    nt = reset_tree(tree_name)
    on_init = new_node(nt, "NLOnInitConditionNode", (-300, 0))
    add_run_py(nt, on_init.outputs[0], txt_runtime, py_func, loc=(0, 0))
    bind_tree(ctrl, nt)
    return sc


def main():
    print("1. setup_game_scene (from FileKu/arenadraft2.blend)", flush=True)
    (
        game_scene, txt_runtime, player, cam, cam_target, gm,
        planet_triggers, quiz_triggers, cp_triggers, win_trigger
    ) = setup_game_scene()

    print("2. make_ui_scene (Menu, Win, Game_Over)", flush=True)
    menu_scene = make_ui_scene("Menu", "Menu_UI", "init_menu_ui", txt_runtime)
    win_scene = make_ui_scene("Win", "Win_UI", "init_win_ui", txt_runtime)
    gameover_scene = make_ui_scene("Game_Over", "GameOver_UI", "init_gameover_ui", txt_runtime)

    # Switch back to Game scene to bind Game Logic Node trees
    print("3. build_player_tree", flush=True)
    bpy.context.window.scene = game_scene
    kz = bpy.data.objects["kill zone"]
    build_player_tree(player)
    print("4. build_kill_zone_tree", flush=True)
    build_kill_zone_tree(kz, player, txt_runtime, gameover_scene)
    print("5. build_fall_system_tree", flush=True)
    build_fall_system_tree(player, txt_runtime, gameover_scene)
    print("6. build_camera_follow_tree", flush=True)
    build_camera_follow_tree(cam, player, cam_target)
    print("7. build_game_logic_tree", flush=True)
    build_game_logic_tree(
        gm, player, txt_runtime, menu_scene,
        planet_triggers, quiz_triggers, cp_triggers, win_trigger
    )

    print("8. generate_logic_node_code", flush=True)
    bge_netlogic.generate_logic_node_code()

    # Ensure zero duplicate Python components on any object across all scenes
    for sc in bpy.data.scenes:
        bpy.context.window.scene = sc
        for obj in list(sc.objects):
            seen = set()
            for i in range(len(obj.game.components) - 1, -1, -1):
                mod = obj.game.components[i].module
                if mod in seen:
                    for o in sc.objects:
                        o.select_set(False)
                    obj.select_set(True)
                    bpy.context.view_layer.objects.active = obj
                    bpy.ops.logic.python_component_remove(index=i)
                else:
                    seen.add(mod)

    # Start on Menu scene for PLAY_GAME.bat / P-key play
    print("9. switch to Menu & save Main_Game.blend", flush=True)
    bpy.context.window.scene = menu_scene

    try:
        bpy.ops.file.pack_all()
    except Exception as e:
        print("Pack warning:", e)

    bpy.ops.wm.save_as_mainfile(filepath=MAIN_GAME_BLEND)
    print("BUILD MAIN_GAME LOGIC COMPLETE!", flush=True)
    print("SCENES:", [(s.name, len(s.objects), s.camera.name if s.camera else None) for s in bpy.data.scenes], flush=True)
    print("LOGIC TREES:", [nt.name for nt in bpy.data.node_groups if nt.bl_idname == "BGELogicTree"], flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        traceback.print_exc()
    finally:
        if "--auto-quit" in os.sys.argv:
            bpy.ops.wm.quit_blender()
