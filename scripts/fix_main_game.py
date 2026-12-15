import bpy, os, shutil
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
blend = os.path.join(ROOT, "Main_Game.blend")
shutil.copy(blend, os.path.join(ROOT, "Main_Game_BACKUP_before_fix.blend"))
src = open(os.path.join(ROOT, "scripts", "astrohop_runtime.py"), encoding="utf-8").read()

# 1) Lives fix: replace the runtime script stored INSIDE the .blend
n = 0
for t in bpy.data.texts:
    if t.name.startswith("astrohop_runtime") or "def on_player_fell" in t.as_string():
        t.from_string(src); n += 1; print("UPDATED TEXT:", t.name)
if n == 0:
    bpy.data.texts.new("astrohop_runtime.py").from_string(src); print("CREATED TEXT astrohop_runtime.py")

# 2) Bigger & taller character (permanent, in every scene)
SCALE, HEIGHT = 1.5, 1.15
for o in bpy.data.objects:
    if o.name in ("Astronaut_Rig_Root",) or (o.name == "Astronaut_Armature" and bpy.data.objects.get("Astronaut_Rig_Root") is None):
        o.scale = (o.scale.x*SCALE, o.scale.y*SCALE, o.scale.z*SCALE*HEIGHT)
        print("SCALED:", o.name, tuple(o.scale))

# 3) Bigger physics box for Player
p = bpy.data.objects.get("Player")
if p:
    try:
        p.game.radius = p.game.radius * SCALE
        print("PLAYER radius:", p.game.radius)
    except Exception as e: print("radius skip:", e)

bpy.ops.wm.save_as_mainfile(filepath=blend)
ok = any("already_decremented" in t.as_string() for t in bpy.data.texts)
print("=========================================")
print("SAVED Main_Game.blend | lives fix inside:", ok)
print("=========================================")
