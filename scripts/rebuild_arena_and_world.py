"""
Rebuild arena and outer-space world inside Main_Game.blend using UPBGE 0.50,
while preserving Player, kill zone, and existing Logic Node trees.
"""

import os
import sys
import bpy
import bmesh
from mathutils import Vector

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS_DIR = os.path.join(ROOT_DIR, "scripts")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

import arena_generator
import world_generator


def sync_embedded_text(name, filepath):
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()
    txt = bpy.data.texts.get(name) or bpy.data.texts.new(name)
    txt.from_string(content)


def fit_player_and_killzone():
    scene = bpy.context.scene

    # Remove stale preview/old draft Camera/Light in Collection.001 if Camera_Gameplay_SideView exists
    gameplay_cam = bpy.data.objects.get("Camera_Gameplay_SideView")
    if gameplay_cam is not None:
        scene.camera = gameplay_cam
        for old_name in ("Camera", "Light"):
            old_obj = bpy.data.objects.get(old_name)
            if old_obj is not None and not old_obj.get("astro_arena") and not old_obj.get("astro_world"):
                bpy.data.objects.remove(old_obj, do_unlink=True)

    # Align Player placeholder cube to Player_Start and 1.8m astronaut dimensions
    player = bpy.data.objects.get("Player")
    pstart = bpy.data.objects.get("Player_Start")
    if player is not None and pstart is not None:
        player.location = pstart.location.copy()
        player.rotation_euler = (0.0, 0.0, 0.0)
        player.scale = (1.0, 1.0, 1.0)
        if player.type == "MESH" and player.data is not None:
            bm = bmesh.new()
            bmesh.ops.create_cube(bm, size=1.0)
            for v in bm.verts:
                v.co.x *= 0.75
                v.co.y *= 0.75
                v.co.z *= 1.8
            bm.to_mesh(player.data)
            bm.free()
            player.data.update()
        game = getattr(player, "game", None)
        if game is not None:
            game.physics_type = "CHARACTER"
            game.use_collision_bounds = True
            game.collision_bounds_type = "CAPSULE"
            game.jump_max = 1
            game.jump_speed = 10.5
            game.fall_speed = 35.0
            game.step_height = 0.35

    # Compute arena bounds for Kill Zone
    plats = [o for o in bpy.data.objects if o.name.startswith("Platform_")]
    bpy.context.view_layer.update()
    if plats:
        x0 = min(p.location.x - p.dimensions.x / 2 for p in plats) - 45.0
        x1 = max(p.location.x + p.dimensions.x / 2 for p in plats) + 45.0
        zmin = min(p.location.z for p in plats)
    else:
        x0, x1, zmin = -50.0, 350.0, -5.0

    kz = bpy.data.objects.get("kill zone")
    if kz is not None and kz.type == "MESH":
        cx = (x0 + x1) * 0.5
        width = x1 - x0
        kz.location = Vector((cx, 0.0, zmin - 12.0))
        kz.rotation_euler = (0.0, 0.0, 0.0)
        kz.scale = (1.0, 1.0, 1.0)
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        for v in bm.verts:
            v.co.x *= width
            v.co.y *= 30.0
            v.co.z *= 2.0
        bm.to_mesh(kz.data)
        bm.free()
        kz.data.update()
        kz.hide_render = True
        game = getattr(kz, "game", None)
        if game is not None:
            game.physics_type = "STATIC"
            game.use_collision_bounds = True
            game.collision_bounds_type = "BOX"
            game.use_ghost = True


def main():
    plats, obstacles, results = arena_generator.generate()
    world_generator.generate()
    fit_player_and_killzone()
    sync_embedded_text("Arena1", os.path.join(SCRIPTS_DIR, "arena_generator.py"))
    sync_embedded_text("world", os.path.join(SCRIPTS_DIR, "world_generator.py"))
    bpy.ops.wm.save_mainfile()
    print("REBUILD COMPLETE AND SAVED:", bpy.data.filepath)


if __name__ == "__main__":
    main()
