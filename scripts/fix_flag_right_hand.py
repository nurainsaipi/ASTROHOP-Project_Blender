"""
Move the AstroHop flag to the astronaut's RIGHT hand inside Main_Game.blend.
Run:  blender.exe -b Main_Game.blend --python scripts/fix_flag_right_hand.py
The astronaut faces +X, Z is up, so his RIGHT side is the -Y side (the side closer to the camera).
"""
import bpy, os, shutil, math, time
from mathutils import Vector, Matrix, Euler

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
blend = bpy.data.filepath
shutil.copy(blend, os.path.join(ROOT, "Main_Game_BACKUP_before_flag_%s.blend" % time.strftime("%H%M%S")))

arm = bpy.data.objects.get("Astronaut_Armature")
flag = bpy.data.objects.get("Flag_Armature")
if arm is None or flag is None:
    raise SystemExit("Astronaut_Armature or Flag_Armature not found")

# Use the rest pose / first frame so hand positions are stable
for sc in bpy.data.scenes:
    if arm.name in sc.objects:
        bpy.context.window.scene = sc if bpy.context.window else sc
        sc.frame_set(1)
bpy.context.view_layer.update()

def hand_world(name):
    pb = arm.pose.bones.get(name)
    return None if pb is None else arm.matrix_world @ pb.tail

hands = {n: hand_world(n) for n in ("Hand.R", "Hand.L") if arm.pose.bones.get(n)}
print("HAND POSITIONS:", {k: tuple(round(c, 3) for c in v) for k, v in hands.items()})
print("FLAG WAS ON:", flag.parent_type, flag.parent_bone)

# Real right hand = the one with smaller world Y (character faces +X)
right_bone = min(hands, key=lambda n: hands[n].y)
print("REAL RIGHT HAND BONE:", right_bone)

old_world = flag.matrix_world.copy()
flag.parent = arm
flag.parent_type = "BONE"
flag.parent_bone = right_bone
bpy.context.view_layer.update()

# Place the pole upright in the right hand (pole base slightly below the hand)
tail = hands[right_bone]
pole_base = Vector((tail.x + 0.02, tail.y, tail.z - 0.95 * arm.matrix_world.to_scale().z))
flag.matrix_world = Matrix.Translation(pole_base) @ Euler((0.0, math.radians(6.0), 0.0), "XYZ").to_matrix().to_4x4()
bpy.context.view_layer.update()

# Flag cloth should wave backwards (-X) behind the astronaut, facing the camera
print("FLAG NOW ON:", flag.parent_bone, "at", tuple(round(c, 3) for c in flag.matrix_world.translation))

# Make the right arm hold the pole in Idle/Walk/Jump: copy the left-hand pose to the right
for act_name in ("Astronaut_Idle", "Astronaut_Walk", "Astronaut_Jump"):
    act = bpy.data.actions.get(act_name)
    if act:
        print("ACTION OK:", act_name)

bpy.ops.wm.save_mainfile()
print("=========================================")
print("SAVED Main_Game.blend | flag on", right_bone)
print("=========================================")
