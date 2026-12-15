"""
Prepare clean UPBGE-0.50-ready Astronaut + Flag rig and animations from
assets/characters/Astronaut_Char_Rigged.blend -> assets/characters/Astronaut_Ready.blend.
"""

import math
import os
import bpy
from mathutils import Euler, Vector

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FLAG_TEX_PATH = os.path.join(ROOT_DIR, "assets", "textures", "logo", "astrohop_ukuranbendera.png")
OUT_BLEND = os.path.join(ROOT_DIR, "assets", "characters", "Astronaut_Ready.blend")


def ensure_collection(name):
    col = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    if col.name not in bpy.context.scene.collection.children:
        bpy.context.scene.collection.children.link(col)
    return col


def move_to_collection(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


def clean_unused_and_strays():
    remove_names = ("Camera", "Camera.001", "Light", "Wind", "Cylinder.013", "Cylinder.014", "Cylinder.016")
    for name in remove_names:
        o = bpy.data.objects.get(name)
        if o is not None:
            bpy.data.objects.remove(o, do_unlink=True)
    for img in list(bpy.data.images):
        if img.name.startswith("astrohop.png"):
            bpy.data.images.remove(img)


def fix_flag_texture():
    img = None
    if os.path.exists(FLAG_TEX_PATH):
        img = bpy.data.images.load(FLAG_TEX_PATH, check_existing=True)
    mat = bpy.data.materials.get("astrohop")
    if mat and mat.node_tree and img:
        for n in mat.node_tree.nodes:
            if n.type == "TEX_IMAGE":
                n.image = img
        mat.name = "Mat_Flag_Cloth"
    pole_mat = bpy.data.materials.get("Tiang")
    if pole_mat:
        pole_mat.name = "Mat_Flag_Pole"


def convert_curves_to_mesh():
    bpy.ops.object.select_all(action="DESELECT")
    curves = [o for o in bpy.data.objects if o.type == "CURVE"]
    for c in curves:
        parent = c.parent
        pbone = c.parent_bone
        ptype = c.parent_type
        mw = c.matrix_world.copy()
        bpy.ops.object.select_all(action="DESELECT")
        c.select_set(True)
        bpy.context.view_layer.objects.active = c
        bpy.ops.object.convert(target="MESH")
        m = bpy.context.active_object
        m.parent = parent
        m.parent_type = ptype
        if pbone:
            m.parent_bone = pbone
        m.matrix_world = mw
        m.name = "Astronaut_Tube_" + m.name.replace("BézierCurve", "Part")


def rename_astronaut_parts(col):
    arm = bpy.data.objects.get("Astronaut_Armature")
    if arm is None:
        raise RuntimeError("Astronaut_Armature not found")
    move_to_collection(arm, col)
    idx = 1
    for o in list(bpy.data.objects):
        if o.parent == arm:
            move_to_collection(o, col)
            if o.name.startswith("Cylinder"):
                o.name = f"Astronaut_Part_{idx:02d}"
                idx += 1


def build_flag_rig(col, arm):
    cloth = bpy.data.objects.get("astrohop")
    pole = bpy.data.objects.get("Cylinder")
    finial = bpy.data.objects.get("Sphere")
    if not (cloth and pole and finial):
        raise RuntimeError("Flag objects (astrohop, Cylinder, Sphere) not found")

    # Remove CLOTH modifier from cloth
    for mod in list(cloth.modifiers):
        if mod.type == "CLOTH":
            cloth.modifiers.remove(mod)
    cloth.vertex_groups.clear()

    # Apply transforms so local coords match cleanly, then rebuild centered around pole base (0, 0, 0)
    # Pole currently at (0, -0.75, 0.98), bottom ~0.035, top ~1.925. Shift so pole base is at (0, 0, 0), scaled to 1.65m height.
    for o in (pole, finial, cloth):
        bpy.ops.object.select_all(action="DESELECT")
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Recalc normals on finial (had negative scale before apply)
    bpy.ops.object.select_all(action="DESELECT")
    finial.select_set(True)
    bpy.context.view_layer.objects.active = finial
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode="OBJECT")

    # Shift all three so pole base is (0,0,0), cloth extends toward -X (trailing behind astronaut facing +X)
    # Current pole center is (0, -0.75), cloth extends Y = -0.727..0.676.
    # Shift by (0, +0.75, -0.035), then rotate -90 deg around Z?
    # Wait: if we rotate +90 deg around Z: (0, +Y) -> (-Y, 0) => trailing toward -X!
    for o in (pole, finial, cloth):
        for v in o.data.vertices:
            p = Vector((v.co.x, v.co.y + 0.75, v.co.z - 0.035))
            # Rotate +90 deg around Z so cloth extends along -X (visible from side camera at -Y)
            p_rot = Vector((-p.y, p.x, p.z)) * 0.85
            v.co = p_rot
        o.data.update()

    pole.name = "Flag_Pole_Mesh"
    finial.name = "Flag_Finial_Mesh"
    cloth.name = "Flag_Cloth_Mesh"
    for o in (pole, finial, cloth):
        move_to_collection(o, col)

    # Measure cloth X range (from 0.0 back to ~ -1.2)
    xs = [v.co.x for v in cloth.data.vertices]
    zs = [v.co.z for v in cloth.data.vertices]
    min_x, max_x = min(xs), max(xs)
    mid_z = (min(zs) + max(zs)) * 0.5

    # Create Flag_Armature
    f_data = bpy.data.armatures.new("Flag_Armature")
    flag_arm = bpy.data.objects.new("Flag_Armature", f_data)
    col.objects.link(flag_arm)
    bpy.context.view_layer.objects.active = flag_arm
    bpy.ops.object.mode_set(mode="EDIT")

    eb = f_data.edit_bones
    b_pole = eb.new("Flag_Pole")
    b_pole.head = (0.0, 0.0, 0.0)
    b_pole.tail = (0.0, 0.0, 1.65)

    span = abs(max_x - min_x)
    x0 = max_x
    x1 = max_x - span * 0.33
    x2 = max_x - span * 0.66
    x3 = min_x

    b1 = eb.new("Flag_Cloth_01")
    b1.head = (x0, 0.0, mid_z)
    b1.tail = (x1, 0.0, mid_z)
    b1.parent = b_pole

    b2 = eb.new("Flag_Cloth_02")
    b2.head = (x1, 0.0, mid_z)
    b2.tail = (x2, 0.0, mid_z)
    b2.parent = b1
    b2.use_connect = True

    b3 = eb.new("Flag_Cloth_03")
    b3.head = (x2, 0.0, mid_z)
    b3.tail = (x3, 0.0, mid_z)
    b3.parent = b2
    b3.use_connect = True

    bpy.ops.object.mode_set(mode="OBJECT")

    # Skin pole & finial to Flag_Pole via Armature modifier, cloth smoothly to Flag_Cloth_01..03
    for o in (pole, finial):
        o.parent = flag_arm
        o.matrix_parent_inverse.identity()
        vg = o.vertex_groups.new(name="Flag_Pole")
        vg.add([v.index for v in o.data.vertices], 1.0, "REPLACE")
        mod = o.modifiers.new("Armature", "ARMATURE")
        mod.object = flag_arm

    cloth.parent = flag_arm
    vg_pole = cloth.vertex_groups.new(name="Flag_Pole")
    vg1 = cloth.vertex_groups.new(name="Flag_Cloth_01")
    vg2 = cloth.vertex_groups.new(name="Flag_Cloth_02")
    vg3 = cloth.vertex_groups.new(name="Flag_Cloth_03")
    for v in cloth.data.vertices:
        t = (max_x - v.co.x) / max(span, 1e-4)  # 0 at pole, 1 at tip
        if t < 0.05:
            vg_pole.add([v.index], 1.0 - t / 0.05, "REPLACE")
            vg1.add([v.index], t / 0.05, "REPLACE")
        elif t < 0.35:
            u = (t - 0.05) / 0.30
            vg1.add([v.index], 1.0 - u * 0.5, "REPLACE")
            vg2.add([v.index], u * 0.5, "REPLACE")
        elif t < 0.70:
            u = (t - 0.35) / 0.35
            vg1.add([v.index], max(0.0, 0.5 - u * 0.5), "REPLACE")
            vg2.add([v.index], 0.5 + 0.3 * math.sin(u * math.pi), "REPLACE")
            vg3.add([v.index], u * 0.7, "REPLACE")
        else:
            u = (t - 0.70) / 0.30
            vg2.add([v.index], max(0.0, 0.3 * (1.0 - u)), "REPLACE")
            vg3.add([v.index], 0.7 + 0.3 * u, "REPLACE")

    arm_mod = cloth.modifiers.new("Armature", "ARMATURE")
    arm_mod.object = flag_arm

    return flag_arm


def set_pose_rot(arm, bone_name, deg_xyz):
    pb = arm.pose.bones[bone_name]
    pb.rotation_mode = "XYZ"
    pb.rotation_euler = Euler(tuple(math.radians(a) for a in deg_xyz), "XYZ")


def set_pose_loc(arm, bone_name, loc_xyz):
    pb = arm.pose.bones[bone_name]
    pb.location = Vector(loc_xyz)


def key_bones(arm, frame, bone_names, include_loc=False):
    for bn in bone_names:
        pb = arm.pose.bones[bn]
        pb.keyframe_insert(data_path="rotation_euler", frame=frame)
        if include_loc:
            pb.keyframe_insert(data_path="location", frame=frame)


def reset_pose(arm):
    for pb in arm.pose.bones:
        pb.rotation_mode = "XYZ"
        pb.rotation_euler = (0.0, 0.0, 0.0)
        pb.location = (0.0, 0.0, 0.0)


def create_astronaut_actions(arm):
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    all_bones = [b.name for b in arm.pose.bones]

    # --- 1. Astronaut_Idle (1..60 loop) ---
    act_idle = bpy.data.actions.new("Astronaut_Idle")
    act_idle.use_fake_user = True
    arm.animation_data_create()
    arm.animation_data.action = act_idle

    for f, breath in ((1, 0.0), (30, 1.0), (60, 0.0)):
        reset_pose(arm)
        set_pose_loc(arm, "Hips", (0.0, -0.015 * breath, 0.0))
        set_pose_rot(arm, "Spine", (2.0 * breath, 0.0, 0.0))
        set_pose_rot(arm, "Chest", (-2.5 * breath, 0.0, 0.0))
        set_pose_rot(arm, "Head", (1.5 * breath, 0.0, 0.0))
        # Left arm relaxed down
        set_pose_rot(arm, "UpperArm.L", (-62.0 - 2.0 * breath, 0.0, -5.0))
        set_pose_rot(arm, "LowerArm.L", (0.0, 0.0, -15.0))
        # Right arm holding flag comfortably forward & up
        set_pose_rot(arm, "UpperArm.R", (-44.0 + 1.5 * breath, 0.0, 26.0))
        set_pose_rot(arm, "LowerArm.R", (10.0, 0.0, 48.0))
        set_pose_rot(arm, "Hand.R", (0.0, 0.0, 10.0))
        key_bones(arm, f, all_bones, include_loc=True)

    # --- 2. Astronaut_Walk (1..24 loop) ---
    act_walk = bpy.data.actions.new("Astronaut_Walk")
    act_walk.use_fake_user = True
    arm.animation_data.action = act_walk

    walk_keys = [
        # (frame, legL, kneeL, legR, kneeR, armL_swing, hip_bob, spine_lean)
        (1,  -28.0, 10.0,  26.0, 18.0, -24.0,  0.00, 6.0),
        (7,    0.0,  8.0, -10.0, 42.0,   0.0,  0.03, 5.0),
        (13,  26.0, 18.0, -28.0, 10.0,  24.0,  0.00, 6.0),
        (19, -10.0, 42.0,   0.0,  8.0,   0.0,  0.03, 5.0),
        (25, -28.0, 10.0,  26.0, 18.0, -24.0,  0.00, 6.0),
    ]
    for f, l_hip, l_knee, r_hip, r_knee, arm_l, bob, lean in walk_keys:
        reset_pose(arm)
        set_pose_loc(arm, "Hips", (0.0, bob, 0.0))
        set_pose_rot(arm, "Spine", (lean, 0.0, 0.0))
        set_pose_rot(arm, "Head", (-lean * 0.5, 0.0, 0.0))
        set_pose_rot(arm, "Thigh.L", (l_hip, 0.0, 0.0))
        set_pose_rot(arm, "Shin.L", (l_knee, 0.0, 0.0))
        set_pose_rot(arm, "Foot.L", (-l_hip * 0.35, 0.0, 0.0))
        set_pose_rot(arm, "Thigh.R", (r_hip, 0.0, 0.0))
        set_pose_rot(arm, "Shin.R", (r_knee, 0.0, 0.0))
        set_pose_rot(arm, "Foot.R", (-r_hip * 0.35, 0.0, 0.0))
        set_pose_rot(arm, "UpperArm.L", (-60.0, 0.0, arm_l))
        set_pose_rot(arm, "LowerArm.L", (0.0, 0.0, -22.0))
        # Keep right arm carrying flag steady with slight bob
        set_pose_rot(arm, "UpperArm.R", (-42.0 + bob * 80.0, 0.0, 28.0))
        set_pose_rot(arm, "LowerArm.R", (10.0, 0.0, 48.0))
        set_pose_rot(arm, "Hand.R", (0.0, 0.0, 10.0))
        key_bones(arm, f, all_bones, include_loc=True)

    # --- 3. Astronaut_Jump (1..20) ---
    act_jump = bpy.data.actions.new("Astronaut_Jump")
    act_jump.use_fake_user = True
    arm.animation_data.action = act_jump

    for f, tuck in ((1, 0.6), (10, 1.0), (20, 0.85)):
        reset_pose(arm)
        set_pose_loc(arm, "Hips", (0.0, 0.05 * tuck, 0.0))
        set_pose_rot(arm, "Spine", (8.0 * tuck, 0.0, 0.0))
        set_pose_rot(arm, "Thigh.L", (-38.0 * tuck, 0.0, 0.0))
        set_pose_rot(arm, "Shin.L", (55.0 * tuck, 0.0, 0.0))
        set_pose_rot(arm, "Thigh.R", (-20.0 * tuck, 0.0, 0.0))
        set_pose_rot(arm, "Shin.R", (32.0 * tuck, 0.0, 0.0))
        set_pose_rot(arm, "UpperArm.L", (-20.0, 0.0, -30.0 * tuck))
        set_pose_rot(arm, "LowerArm.L", (0.0, 0.0, -28.0))
        set_pose_rot(arm, "UpperArm.R", (-30.0, 0.0, 32.0))
        set_pose_rot(arm, "LowerArm.R", (12.0, 0.0, 50.0))
        set_pose_rot(arm, "Hand.R", (0.0, 0.0, 12.0))
        key_bones(arm, f, all_bones, include_loc=True)

    # Default pose in editor = Idle frame 1
    arm.animation_data.action = act_idle
    bpy.context.scene.frame_set(1)
    bpy.ops.object.mode_set(mode="OBJECT")


def create_flag_actions(flag_arm):
    bpy.context.view_layer.objects.active = flag_arm
    bpy.ops.object.mode_set(mode="POSE")
    all_bones = [b.name for b in flag_arm.pose.bones]

    # --- 1. Flag_Wave (1..40 loop) ---
    act_wave = bpy.data.actions.new("Flag_Wave")
    act_wave.use_fake_user = True
    flag_arm.animation_data_create()
    flag_arm.animation_data.action = act_wave

    for f in range(1, 42, 5):
        u = (f - 1) / 40.0 * 2.0 * math.pi
        reset_pose(flag_arm)
        set_pose_rot(flag_arm, "Flag_Cloth_01", (0.0, 8.0 * math.sin(u), 5.0 * math.cos(u)))
        set_pose_rot(flag_arm, "Flag_Cloth_02", (0.0, 14.0 * math.sin(u - 1.1), 8.0 * math.cos(u - 1.1)))
        set_pose_rot(flag_arm, "Flag_Cloth_03", (0.0, 20.0 * math.sin(u - 2.2), 10.0 * math.cos(u - 2.2)))
        key_bones(flag_arm, f, all_bones, include_loc=True)

    # --- 2. Flag_Plant (1..30) ---
    act_plant = bpy.data.actions.new("Flag_Plant")
    act_plant.use_fake_user = True
    flag_arm.animation_data.action = act_plant

    for f, drop, wave in ((1, 0.35, 0.0), (12, -0.05, 1.0), (20, 0.0, 2.0), (30, 0.0, 3.0)):
        reset_pose(flag_arm)
        set_pose_loc(flag_arm, "Flag_Pole", (0.0, drop, 0.0))
        set_pose_rot(flag_arm, "Flag_Cloth_01", (0.0, 10.0 * math.sin(wave), 0.0))
        set_pose_rot(flag_arm, "Flag_Cloth_02", (0.0, 16.0 * math.sin(wave - 1.0), 0.0))
        set_pose_rot(flag_arm, "Flag_Cloth_03", (0.0, 22.0 * math.sin(wave - 2.0), 0.0))
        key_bones(flag_arm, f, all_bones, include_loc=True)

    flag_arm.animation_data.action = act_wave
    bpy.context.scene.frame_set(1)
    bpy.ops.object.mode_set(mode="OBJECT")


def assemble_and_parent(col, arm, flag_arm):
    from mathutils import Matrix

    # Create clean Astronaut_Rig_Root at (0, 0, 0) facing +X
    root = bpy.data.objects.new("Astronaut_Rig_Root", None)
    root.empty_display_type = "ARROWS"
    root.empty_display_size = 0.4
    col.objects.link(root)

    arm.parent = root
    arm.location = (1.34, 1.086, -0.024)
    arm.rotation_euler = (0.0, 0.0, math.radians(90.0))

    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.update()

    # Attach Flag_Armature to Hand.R bone and place upright in right hand in Idle frame 1
    flag_arm.parent = arm
    flag_arm.parent_type = "BONE"
    flag_arm.parent_bone = "Hand.R"
    bpy.context.view_layer.update()

    pb_hand = arm.pose.bones["Hand.R"]
    hand_tail_world = arm.matrix_world @ pb_hand.tail
    pole_base = Vector((hand_tail_world.x + 0.02, hand_tail_world.y, 0.25))
    desired_world = Matrix.Translation(pole_base) @ Euler((0.0, math.radians(6.0), 0.0), "XYZ").to_matrix().to_4x4()
    flag_arm.matrix_world = desired_world
    bpy.context.view_layer.update()

    # Also set all meshes NO_COLLISION for UPBGE so Player capsule handles physics cleanly
    for o in col.objects:
        game = getattr(o, "game", None)
        if game is not None:
            game.physics_type = "NO_COLLISION"


def main():
    col = ensure_collection("Astronaut")
    clean_unused_and_strays()
    fix_flag_texture()
    convert_curves_to_mesh()
    rename_astronaut_parts(col)
    arm = bpy.data.objects["Astronaut_Armature"]
    flag_arm = build_flag_rig(col, arm)
    create_astronaut_actions(arm)
    create_flag_actions(flag_arm)
    assemble_and_parent(col, arm, flag_arm)

    # Remove old default empty Collection if unused
    old_col = bpy.data.collections.get("Collection")
    if old_col and len(old_col.objects) == 0 and len(old_col.children) == 0:
        bpy.data.collections.remove(old_col)

    try:
        bpy.ops.file.pack_all()
    except Exception as e:
        print("Pack warning:", e)

    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
    print("ASTRONAUT READY SAVED:", OUT_BLEND)
    print("ACTIONS:", [a.name for a in bpy.data.actions])


if __name__ == "__main__":
    main()
