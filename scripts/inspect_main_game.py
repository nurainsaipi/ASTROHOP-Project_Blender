import bpy, os, json
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
out = {"scenes": {}, "texts": {}, "objects": {}}
for sc in bpy.data.scenes:
    out["scenes"][sc.name] = [o.name for o in sc.objects]
for t in bpy.data.texts:
    s = t.as_string()
    out["texts"][t.name] = {"lines": len(s.splitlines()),
        "has_lives_fix": "already_decremented" in s,
        "has_english_hud": "LIVES:" in s,
        "has_character_scale": "CHARACTER_SCALE" in s}
for o in bpy.data.objects:
    g = o.game
    d = {"type": o.type, "loc": [round(v,3) for v in o.location],
         "scale": [round(v,3) for v in o.scale],
         "dims": [round(v,3) for v in o.dimensions],
         "parent": o.parent.name if o.parent else None,
         "physics": g.physics_type,
         "props": {p.name: str(p.value) for p in g.properties},
         "controllers": [], "components": [], "logic_trees": []}
    try: d["radius"] = round(g.radius, 3)
    except Exception: pass
    for c in g.controllers:
        d["controllers"].append({"type": c.type, "mode": getattr(c,"mode",""),
            "module": getattr(c,"module",""), "text": c.text.name if getattr(c,"text",None) else ""})
    for c in getattr(g, "components", []):
        d["components"].append(c.module + "." + c.name)
    for t in getattr(o, "logic_trees", []) if hasattr(o, "logic_trees") else []:
        d["logic_trees"].append(getattr(t, "tree_name", str(t)))
    if d["controllers"] or d["components"] or d["props"] or o.type in ("ARMATURE","FONT") or "Player" in o.name or "Astronaut" in o.name or "kill" in o.name.lower():
        if o.type == "FONT": d["body"] = o.data.body
        out["objects"][o.name] = d
path = os.path.join(ROOT, "testing", "main_game_inspect.json")
json.dump(out, open(path, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print("WROTE", path)
