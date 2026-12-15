"""
AstroHop Runtime Helper (UPBGE 0.50)
Invoked from UPBGE Logic Nodes (Run Python Code) for:
- Loading planet facts & quiz questions from data/*.json (with embedded fallback)
- Persisting & reading score history and high score in saves/score_history.json
- Rendering interactive HUD, Planet Info Panel, and Quiz Panel via uplogic.ui
- Coordinating Flag_Plant victory transition & end-screen score summaries
"""

import json
import math
import os
import random
import time
import bge
import mathutils
import bpy
from mathutils import Euler
from uplogic.ui import Canvas, Label, LabelButton, RelativeLayout, Image

# ---------------------------------------------------------------------------
# Main font: put a bold rounded font in assets/fonts/ (e.g. LilitaOne-Regular.ttf
# for titles/numbers, Baloo2-Bold.ttf for body). Falls back to the default font.
# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# ROUNDED "PILL" BUTTONS
# Every LabelButton added to a layout gets an oval image behind it
# (assets/ui/pills/pill_<style>_<aspect>.png) and the flat button becomes
# transparent. Use _set_btn_color(btn, rgba) / _set_btn_show(btn, v) to restyle.
# ---------------------------------------------------------------------------
PLANET_IMG_FILES = {"MERCURY": "mercury.png", "VENUS": "venus.png", "EARTH": "earth.png", "MARS": "mars.png",
                    "JUPITER": "jupiter.png", "SATURN": "saturn.png", "URANUS": "uranus.png",
                    "NEPTUNE": "neptune.png", "MOON": "moon.png"}
PILL_PALETTE = {"gold": [[0.969, 0.871, 0.624, 1], [1, 0.93, 0.74, 1]], "glass": [[1, 1, 1, 0.06], [1, 1, 1, 0.12]], "glass2": [[1, 1, 1, 0.05], [1, 1, 1, 0.25]], "active": [[0.86, 0.73, 0.47, 0.26], [0.79, 0.64, 0.36, 1]], "dark": [[0.09, 0.11, 0.17, 0.95], [0.25, 0.27, 0.35, 1]], "teal": [[0.1, 0.36, 0.48, 0.6], [0.36, 0.78, 0.91, 1]], "correct": [[0.06, 0.3, 0.36, 0.95], [0.4, 0.85, 1.0, 0.9]], "wrong": [[0.45, 0.0, 0.04, 0.75], [1.0, 0.33, 0.29, 1]], "red": [[0.85, 0.2, 0.13, 1], [1, 0.55, 0.45, 0.8]]}
PILL_ASPECTS = [1.5, 2, 3, 4, 5, 6, 8, 10, 14]
SCREEN_ASPECT = 16.0 / 9.0
_LAYOUT_ASPECT = {}
_BTN_PILL = {}
_BTN_GOLD = {}


def _pill_style_for(rgba):
    vals = (list(rgba) + [1.0])[:4]
    best, bd = "glass", 9e9
    for name, pair in PILL_PALETTE.items():
        dist = sum((x - y) ** 2 for x, y in zip(vals, pair[0]))
        if dist < bd:
            best, bd = name, dist
    return best


def _pill_path(style, aspect):
    a = min(PILL_ASPECTS, key=lambda v: abs(v - aspect))
    name = "pill_" + style + "_" + str(a).replace(".", "p") + ".png"
    path = os.path.join(_base_dir(), "assets", "ui", "pills", name)
    return path if os.path.isfile(path) else None


def _set_btn_color(btn, rgba):
    img = getattr(btn, "_astro_pill_img", None)
    aspect = getattr(btn, "_astro_aspect", None)
    if img is None:
        info = _BTN_PILL.get(id(btn))
        if info is not None:
            img, aspect = info
    if img is None:
        try:
            btn.bg_color = rgba
        except Exception:
            pass
        return
    path = _pill_path(_pill_style_for(rgba), aspect or 4.0)
    if path:
        try:
            img.texture = path
        except Exception as e:
            print("AstroHop pill texture error:", e)


def _set_btn_show(btn, value):
    try:
        btn.show = value
    except Exception:
        pass
    pill_img = getattr(btn, "_astro_pill_img", None)
    gold_img = getattr(btn, "_astro_gold_img", None)
    if pill_img is not None:
        try:
            pill_img.show = value
        except Exception:
            pass
    elif id(btn) in _BTN_PILL:
        try:
            _BTN_PILL[id(btn)][0].show = value
        except Exception:
            pass
    if gold_img is not None and not value:
        try:
            gold_img.show = False
        except Exception:
            pass


# ---------------------------------------------------------------------------
# ROUNDED CARDS: every coloured box (RelativeLayout) gets a rounded-corner
# image behind it, generated once with numpy+bpy and cached in
# assets/ui/rounded/. If bpy is not available, boxes simply stay square.
# ---------------------------------------------------------------------------
CARD_RADIUS_PX = 24          # crisp modern corner radius (on a 384 px short side)
CARD_BORDER_PX = 3
_ROUNDED = []                # [widget, image, aspect, last_bg]


def _q(c):
    c = (list(c) + [1.0])[:4]
    return tuple(int(round(max(0.0, min(1.0, float(v))) * 255)) for v in c)


def _rounded_tex(fill, border, aspect):
    f, b = _q(fill), _q(border or fill)
    a = max(0.15, min(12.0, aspect))
    ab = round(a * 4) / 4.0
    folder = os.path.join(_base_dir(), "assets", "ui", "rounded")
    name = "r3_%02x%02x%02x%02x_%02x%02x%02x%02x_%s.png" % (f + b + (str(ab).replace(".", "p"),))
    path = os.path.join(folder, name)
    if os.path.isfile(path):
        return path
    try:
        import numpy as np
        import bpy
        os.makedirs(folder, exist_ok=True)
        if ab >= 1:
            H = 384; W = int(384 * ab)
        else:
            W = 384; H = int(384 / ab)
        pad = 10.0
        r = float(CARD_RADIUS_PX)
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32) + 0.5
        dx = np.maximum(np.abs(xx - W / 2.0) - (W / 2.0 - r - pad), 0.0)
        dy = np.maximum(np.abs(yy - H / 2.0) - (H / 2.0 - r - pad), 0.0)
        d = np.sqrt(dx * dx + dy * dy) - r          # <0 inside
        outer = np.clip(0.5 - d, 0.0, 1.0)
        inner = np.clip(0.5 - (d + CARD_BORDER_PX), 0.0, 1.0)
        fc = np.array(f, np.float32) / 255.0
        bc = np.array(b, np.float32) / 255.0

        # Vibrant vertical + subtle top-sheen gradient inside card (never flat/butek)
        ty = np.clip((H - yy) / max(H, 1.0), 0.0, 1.0)[..., None]   # 0 at top, 1 at bottom
        tx = np.clip(xx / max(W, 1.0), 0.0, 1.0)[..., None]
        fc_top = np.clip(fc[:3] * 1.48 + np.array([0.045, 0.065, 0.155], np.float32), 0.0, 1.0)
        fc_bot = np.clip(fc[:3] * 0.72, 0.0, 1.0)
        grad_rgb = fc_top * (1.0 - ty * 0.78 - tx * 0.14) + fc_bot * (ty * 0.78 + tx * 0.14)
        sheen = np.exp(-ty * 5.5) * 0.06
        grad_rgb = np.clip(grad_rgb + sheen, 0.0, 1.0)

        # Crisp glowing border + soft outer neon/gold halo
        bc_glow = np.clip(bc[:3] * 1.28, 0.0, 1.0)
        halo_a = np.where(d > 0.0, np.exp(-d * 0.28) * 0.46 * bc[3], 0.0)
        card_a = outer * (bc[3] * (1.0 - inner) + fc[3] * inner)
        al = np.clip(np.maximum(card_a, halo_a), 0.0, 1.0)
        card_rgb = bc_glow * (1.0 - inner[..., None]) + grad_rgb * inner[..., None]
        rgb = np.where(outer[..., None] > 0.05, card_rgb, bc_glow)

        px = np.dstack([rgb, al]).astype(np.float32)
        img = bpy.data.images.new("astro_round_tmp", W, H, alpha=True)
        img.pixels.foreach_set(px.ravel())
        img.filepath_raw = path
        img.file_format = "PNG"
        img.save()
        bpy.data.images.remove(img)
        return path
    except Exception as e:
        print("AstroHop rounded card error:", e)
        return None


CARD_MIN_ALPHA_BIG = 0.99     # big panels (fact / quiz / pause)
CARD_MIN_ALPHA = 0.97         # small cards


def _solidify(bg, sz):
    r, g, b, a = (list(bg) + [1.0])[:4]
    big = sz[0] * sz[1] > 0.05
    if r > 0.8 and g > 0.8 and b > 0.8 and a < 0.3:   # white glass -> navy glass
        r, g, b = 0.13, 0.17, 0.30
    return (r, g, b, max(a, CARD_MIN_ALPHA_BIG if big else CARD_MIN_ALPHA))


def _round_layout(parent, widget, aspect, orig_add):
    try:
        bg = tuple(widget.bg_color)
    except Exception:
        return
    if len(bg) < 4 or bg[3] <= 0.01:
        return
    sz = list(widget.size)
    if sz[0] < 0.012 or sz[1] < 0.025 or (sz[0] >= 0.97 and sz[1] >= 0.97):
        return                                     # bars, lines, full-screen dims stay as they are
    bg = _solidify(bg, sz)
    bw = getattr(widget, "border_width", 0) or 0
    border = tuple(widget.border_color) if bw else None
    path = _rounded_tex(bg, border, aspect)
    if not path:
        return
    try:
        img = Image(pos=list(widget.pos), size=sz, relative=widget.relative, texture=path,
                    halign=getattr(widget, "halign", "center"), valign=getattr(widget, "valign", "center"),
                    use_aspect_ratio=False)
        orig_add(parent, img)
        img.show = widget.show
        extras = []
        widget.bg_color = (0, 0, 0, 0)
        widget.border_width = 0
        try:
            widget.border_color = (0, 0, 0, 0)
        except Exception:
            pass
        _ROUNDED.append([widget, img, aspect, bg, extras])
    except Exception as e:
        print("AstroHop rounded layout error:", e)


def _sync_rounded():
    """Keep rounded images in sync with their box (show/hide and colour changes)."""
    for item in _ROUNDED:
        w, img, aspect, _last, extras = item
        try:
            if img.show != w.show:
                img.show = w.show
                for e in extras:
                    e.show = w.show
            bg = tuple(w.bg_color)
            if len(bg) >= 4 and bg[3] > 0.01:          # script changed the colour
                try:
                    border = tuple(w.border_color)
                except Exception:
                    border = None
                path = _rounded_tex(_solidify(bg, w.size), border, aspect)
                if path:
                    img.texture = path
                w.bg_color = (0, 0, 0, 0)
                w.border_width = 0
                item[3] = bg
        except Exception:
            pass


def _patch_add_widget():
    for cls in (RelativeLayout, Canvas):
        orig = getattr(cls, "_astro_orig_add", None)
        if orig is None:
            orig = cls.add_widget
            cls._astro_orig_add = orig

        def add_widget(self, widget, _orig=orig):
            parent_aspect = _LAYOUT_ASPECT.get(id(self), SCREEN_ASPECT)
            try:
                rel = getattr(widget, "relative", {}) or {}
                sz = list(getattr(widget, "size", [0, 0]))
            except Exception:
                rel, sz = {}, [0, 0]
            if isinstance(widget, RelativeLayout) and rel.get("size") and sz[1] > 0:
                _LAYOUT_ASPECT[id(widget)] = (sz[0] / sz[1]) * parent_aspect
                if not isinstance(widget, _UL_LabelButton):
                    _round_layout(self, widget, (sz[0] / sz[1]) * parent_aspect, _orig)
            if isinstance(widget, _UL_LabelButton) and rel.get("size") and sz[1] > 0 and getattr(widget, "_astro_pill_img", None) is None:
                aspect = max(1.0, (sz[0] / sz[1]) * parent_aspect)
                try:
                    bg = tuple(widget.bg_color)
                except Exception:
                    bg = (1, 1, 1, 0.06)
                style0 = _pill_style_for(bg) if bg[3] > 0.01 else None
                base_style = "dark" if style0 == "gold" else style0
                path = _pill_path(base_style, aspect) if base_style else None
                if path:
                    try:
                        img = Image(pos=list(widget.pos), size=sz, relative=rel, texture=path,
                                    halign=getattr(widget, "halign", "center"), valign=getattr(widget, "valign", "center"),
                                    use_aspect_ratio=False)
                        _orig(self, img)
                        gold = None
                        gpath = _pill_path("gold", aspect)
                        if gpath:
                            gold = Image(pos=list(widget.pos), size=sz, relative=rel, texture=gpath,
                                         halign=getattr(widget, "halign", "center"),
                                         valign=getattr(widget, "valign", "center"), use_aspect_ratio=False)
                            _orig(self, gold)
                        starts_gold = (style0 == "gold") and (gold is not None)
                        try:
                            img.show = bool(widget.show) and not starts_gold
                            if gold is not None:
                                gold.show = bool(widget.show) and starts_gold
                        except Exception:
                            pass
                        widget._astro_pill_img = img
                        widget._astro_gold_img = gold
                        widget._astro_aspect = aspect
                        widget._astro_base_style = style0
                        _BTN_PILL[id(widget)] = (img, aspect)
                        _BTN_GOLD[id(widget)] = (img, gold)
                        widget.bg_color = (0, 0, 0, 0)
                        widget.hover_color = (0, 0, 0, 0)
                        widget.click_color = (0, 0, 0, 0)
                        widget.border_width = 0
                        try:
                            widget.border_color = (0, 0, 0, 0)
                        except Exception:
                            pass
                    except Exception as e:
                        print("AstroHop pill error:", e)
            return _orig(self, widget)

        cls.add_widget = add_widget
        cls._astro_patched = True


def _find_font(names, sub_dirs=None):
    roots = [
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    ]
    try:
        p = bge.logic.expandPath("//")
        if p and os.path.isdir(p):
            roots.append(os.path.abspath(p))
    except Exception:
        pass
    if sub_dirs is None:
        sub_dirs = (os.path.join("assets", "fonts", "FONTLABEL_UTAMA"), os.path.join("assets", "fonts"))
    for root in roots:
        for sub in sub_dirs:
            base = os.path.join(root, sub)
            try:
                files = os.listdir(base)
            except Exception:
                continue
            for n in names:
                for f in files:
                    if f.lower() == n.lower():
                        return os.path.join(base, f)
            for f in files:
                if f.lower().endswith((".ttf", ".otf")):
                    return os.path.join(base, f)
    return None


FONT_GAME = _find_font(
    ["BigDeal-nRDJg.ttf", "BigDeal-lgVJd.otf"],
    sub_dirs=(os.path.join("assets", "fonts", "a-big-deal-font"), os.path.join("assets", "fonts")),
)
FONT_TITLE = FONT_GAME or _find_font(["SuperShiny-0v0rG.ttf", "AstroHop_Bold.ttf"])
FONT_BODY = FONT_TITLE

_UL_Label = Label
_UL_LabelButton = LabelButton


def _with_font(cls, args, kwargs):
    if "font" not in kwargs:
        f = FONT_GAME or FONT_TITLE
        if f and os.path.isfile(f):
            kwargs["font"] = f
    try:
        return cls(*args, **kwargs)
    except TypeError:
        kwargs.pop("font", None)
        return cls(*args, **kwargs)


def Label(*args, **kwargs):
    return _with_font(_UL_Label, args, kwargs)


def LabelButton(*args, **kwargs):
    cb = kwargs.get("on_press")
    if callable(cb):
        def _wrapped_press(w, _cb=cb):
            try:
                play_sfx("clickbuttom")
            except Exception:
                pass
            return _cb(w)
        kwargs["on_press"] = _wrapped_press
    return _with_font(_UL_LabelButton, args, kwargs)


try:
    _patch_add_widget()
except Exception as _e:
    print("AstroHop pill patch error:", _e)

# ---------------------------------------------------------------------------
# Paths & Embedded Fallback Data (works inside standalone .exe too)
# ---------------------------------------------------------------------------

# Character size settings (~3.6m tall so character is clearly visible from side camera)
CHARACTER_SCALE = 1.85
CHARACTER_HEIGHT_BOOST = 2.05 / 1.85
MAX_LIVES = 5
FALL_DISTANCE = 35.0          # units below last checkpoint = fall
CAMERA_DISTANCE = 135.0       # camera distance from the lane (bigger arena -> wider framing)
CAMERA_HEIGHT = 7.0
RESPAWN_GRACE = 2.5           # seconds of safety after a respawn
INFO_DURATION = 15.0
QUIZ_DURATION = 10.0
AUTO_STEP_DURATION = 0.45
JUMPS_BEFORE_QUIZ = 4
QUIZ_DELAY_AFTER_JUMPS = 0.25


def _base_dir():
    try:
        p = bge.logic.expandPath("//")
        if p and os.path.isdir(p):
            return os.path.abspath(p)
    except Exception:
        pass
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


FALLBACK_PLANETS = [
    {
        "order": 1,
        "id": "mercury",
        "name_id": "Mercury",
        "name_en": "Mercury",
        "object_name": "Planet_Mercury",
        "trigger_name": "Trigger_Planet_Mercury",
        "has_quiz_after": True,
        "checkpoint_after": False,
        "facts": [
            "Mercury is the closest planet to the Sun and also the smallest planet in our Solar System! Because it is so close to the Sun, one year on Mercury lasts only 88 Earth days. That's a really short year!"
        ],
        "nickname": "THE SWIFT PLANET",
        "image": "imgFactsPlanet/mercury.png",
        "quiz_about_planet": 1
    },
    {
        "order": 2,
        "id": "venus",
        "name_id": "Venus",
        "name_en": "Venus",
        "object_name": "Planet_Venus",
        "trigger_name": "Trigger_Planet_Venus",
        "has_quiz_after": True,
        "quiz_about_planet": 2,
        "checkpoint_after": True,
        "checkpoint_name": "Checkpoint_01",
        "facts": [
            "Venus is actually the hottest planet in our Solar System, even hotter than Mercury, which is closer to the Sun! This happens because Venus has a thick atmosphere that traps heat like a giant greenhouse. The heat cannot easily escape, making its temperature extremely high!"
        ],
        "nickname": "THE HOTTEST PLANET",
        "image": "imgFactsPlanet/venus.png"
    },
    {
        "order": 3,
        "id": "earth",
        "name_id": "Earth",
        "name_en": "Earth",
        "object_name": "Planet_Earth",
        "trigger_name": "Trigger_Planet_Earth",
        "has_quiz_after": True,
        "quiz_about_planet": 3,
        "checkpoint_after": False,
        "facts": [
            "Earth is the only planet currently known to support life! About 71% of its surface is covered by water, from enormous oceans to deep seas. Earth also has one natural satellite, the Moon. You could say Earth is a very special home for all of us!"
        ],
        "nickname": "OUR HOME PLANET",
        "image": "imgFactsPlanet/earth.png"
    },
    {
        "order": 4,
        "id": "mars",
        "name_id": "Mars",
        "name_en": "Mars",
        "object_name": "Planet_Mars",
        "trigger_name": "Trigger_Planet_Mars",
        "has_quiz_after": True,
        "quiz_about_planet": 4,
        "checkpoint_after": True,
        "checkpoint_name": "Checkpoint_02",
        "facts": [
            "Mars is called the Red Planet because its surface contains iron oxide, which is similar to rust! This reddish material makes Mars look like it is covered in red dust. Even more interesting, Mars has two small moons named Phobos and Deimos!"
        ],
        "nickname": "THE RED PLANET",
        "image": "imgFactsPlanet/mars.png"
    },
    {
        "order": 5,
        "id": "jupiter",
        "name_id": "Jupiter",
        "name_en": "Jupiter",
        "object_name": "Planet_Jupiter",
        "trigger_name": "Trigger_Planet_Jupiter",
        "has_quiz_after": True,
        "quiz_about_planet": 5,
        "checkpoint_after": False,
        "facts": [
            "Jupiter is the largest planet in our Solar System! It is so enormous that more than 1,300 Earths could fit inside it. Jupiter also has a giant storm called the Great Red Spot, which has lasted for hundreds of years. Imagine a storm that keeps going for that long!"
        ],
        "nickname": "THE GAS GIANT",
        "image": "imgFactsPlanet/jupiter.png"
    },
    {
        "order": 6,
        "id": "saturn",
        "name_id": "Saturn",
        "name_en": "Saturn",
        "object_name": "Planet_Saturn",
        "trigger_name": "Trigger_Planet_Saturn",
        "has_quiz_after": True,
        "quiz_about_planet": 6,
        "checkpoint_after": True,
        "checkpoint_name": "Checkpoint_03",
        "facts": [
            "Saturn is famous for its beautiful rings! But did you know that these rings are not made of one giant solid object? They are made of billions of pieces of ice, rock, and dust orbiting the planet. What an amazing sight in space!"
        ],
        "nickname": "THE RINGED PLANET",
        "image": "imgFactsPlanet/saturn.png"
    },
    {
        "order": 7,
        "id": "uranus",
        "name_id": "Uranus",
        "name_en": "Uranus",
        "object_name": "Planet_Uranus",
        "trigger_name": "Trigger_Planet_Uranus",
        "has_quiz_after": True,
        "quiz_about_planet": 7,
        "checkpoint_after": False,
        "facts": [
            "Uranus is unique because it rotates almost like a ball rolling along its orbit! Its axis is tilted by about 98 degrees, making it appear to spin on its side. Its beautiful blue-green color comes from methane gas in its atmosphere. Pretty unusual, right?"
        ],
        "nickname": "THE SIDEWAYS PLANET",
        "image": "imgFactsPlanet/uranus.png"
    },
    {
        "order": 8,
        "id": "neptune",
        "name_id": "Neptune",
        "name_en": "Neptune",
        "object_name": "Planet_Neptune",
        "trigger_name": "Trigger_Planet_Neptune",
        "has_quiz_after": True,
        "quiz_about_planet": 8,
        "checkpoint_after": False,
        "is_final_planet": True,
        "facts": [
            "Neptune is the farthest planet from the Sun among the eight major planets! Even though it is so far away, it has incredibly powerful winds, some of the fastest in our Solar System. Here's another cool fact: scientists predicted Neptune's existence through mathematical calculations before it was finally discovered using a telescope!"
        ],
        "nickname": "THE WINDY PLANET",
        "image": "imgFactsPlanet/neptune.png"
    }
]

FALLBACK_QUESTIONS = [
    {
        "id": 1,
        "about_planet_order": 1,
        "about_planet_name": "Mercury",
        "triggered_after_planet": 1,
        "question": "Which planet is closest to the Sun?",
        "options": [
            "Venus",
            "Mercury",
            "Mars",
            "Earth"
        ],
        "correct_index": 1
    },
    {
        "id": 2,
        "about_planet_order": 1,
        "about_planet_name": "Mercury",
        "triggered_after_planet": 1,
        "question": "Which of the following best describes Mercury?",
        "options": [
            "The largest planet in the Solar System",
            "The smallest planet in the Solar System",
            "The hottest planet in the Solar System",
            "The planet with the most moons"
        ],
        "correct_index": 1
    },
    {
        "id": 3,
        "about_planet_order": 2,
        "about_planet_name": "Venus",
        "triggered_after_planet": 2,
        "question": "Which is the hottest planet in our Solar System?",
        "options": [
            "Mercury",
            "Venus",
            "Mars",
            "Jupiter"
        ],
        "correct_index": 1
    },
    {
        "id": 4,
        "about_planet_order": 2,
        "about_planet_name": "Venus",
        "triggered_after_planet": 2,
        "question": "Why is Venus the hottest planet in our Solar System?",
        "options": [
            "It is the closest planet to the Sun",
            "Its thick atmosphere traps heat",
            "It has many active volcanoes",
            "It receives the most sunlight"
        ],
        "correct_index": 1
    },
    {
        "id": 5,
        "about_planet_order": 3,
        "about_planet_name": "Earth",
        "triggered_after_planet": 3,
        "question": "Which planet is known to have liquid water oceans on its surface and support life?",
        "options": [
            "Mars",
            "Venus",
            "Earth",
            "Neptune"
        ],
        "correct_index": 2
    },
    {
        "id": 6,
        "about_planet_order": 3,
        "about_planet_name": "Earth",
        "triggered_after_planet": 3,
        "question": "Approximately how much of Earth's surface is covered by water?",
        "options": [
            "30%",
            "50%",
            "71%",
            "90%"
        ],
        "correct_index": 2
    },
    {
        "id": 7,
        "about_planet_order": 4,
        "about_planet_name": "Mars",
        "triggered_after_planet": 4,
        "question": "Which planet is known as the \"Red Planet\" because of iron oxide on its surface?",
        "options": [
            "Mars",
            "Venus",
            "Mercury",
            "Jupiter"
        ],
        "correct_index": 0
    },
    {
        "id": 8,
        "about_planet_order": 4,
        "about_planet_name": "Mars",
        "triggered_after_planet": 4,
        "question": "How many natural moons does Mars have?",
        "options": [
            "One",
            "Two",
            "Three",
            "Four"
        ],
        "correct_index": 1
    },
    {
        "id": 9,
        "about_planet_order": 5,
        "about_planet_name": "Jupiter",
        "triggered_after_planet": 5,
        "question": "Which is the largest planet in our Solar System?",
        "options": [
            "Saturn",
            "Neptune",
            "Jupiter",
            "Uranus"
        ],
        "correct_index": 2
    },
    {
        "id": 10,
        "about_planet_order": 5,
        "about_planet_name": "Jupiter",
        "triggered_after_planet": 5,
        "question": "What is the famous Great Red Spot on Jupiter?",
        "options": [
            "A massive active volcano",
            "A giant, long-lasting storm",
            "A deep impact crater",
            "A frozen ocean of methane"
        ],
        "correct_index": 1
    },
    {
        "id": 11,
        "about_planet_order": 6,
        "about_planet_name": "Saturn",
        "triggered_after_planet": 6,
        "question": "Which planet is best known for its bright, extensive system of icy rings?",
        "options": [
            "Uranus",
            "Neptune",
            "Jupiter",
            "Saturn"
        ],
        "correct_index": 3
    },
    {
        "id": 12,
        "about_planet_order": 6,
        "about_planet_name": "Saturn",
        "triggered_after_planet": 6,
        "question": "What are Saturn's rings mainly made of?",
        "options": [
            "Fire and dust",
            "Ice and rocky particles",
            "Liquid water",
            "Gas and clouds"
        ],
        "correct_index": 1
    },
    {
        "id": 13,
        "about_planet_order": 7,
        "about_planet_name": "Uranus",
        "triggered_after_planet": 7,
        "question": "Which planet rotates on its side, with an axial tilt of nearly 98 degrees?",
        "options": [
            "Neptune",
            "Uranus",
            "Saturn",
            "Venus"
        ],
        "correct_index": 1
    },
    {
        "id": 14,
        "about_planet_order": 7,
        "about_planet_name": "Uranus",
        "triggered_after_planet": 7,
        "question": "Which statement about Uranus is correct?",
        "options": [
            "It is the closest planet to the Sun",
            "It has an axial tilt of approximately 98 degrees",
            "It is the largest planet in the Solar System",
            "It is known as the Red Planet"
        ],
        "correct_index": 1
    },
    {
        "id": 15,
        "about_planet_order": 8,
        "about_planet_name": "Neptune",
        "triggered_after_planet": 8,
        "question": "Which planet is the farthest major planet from the Sun?",
        "options": [
            "Uranus",
            "Saturn",
            "Neptune",
            "Mercury"
        ],
        "correct_index": 2
    },
    {
        "id": 16,
        "about_planet_order": 8,
        "about_planet_name": "Neptune",
        "triggered_after_planet": 8,
        "question": "What is Neptune particularly known for?",
        "options": [
            "Having the strongest winds in the Solar System",
            "Having the largest rings",
            "Being the hottest planet",
            "Having liquid water oceans on its surface"
        ],
        "correct_index": 0
    }
]


def _load_json(rel_path, fallback):
    full = os.path.join(_base_dir(), rel_path)
    if os.path.isfile(full):
        try:
            with open(full, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return fallback


# ---------------------------------------------------------------------------
# Score History Persistence (saves/score_history.json)
# ---------------------------------------------------------------------------

def _save_path():
    saves_dir = os.path.join(_base_dir(), "saves")
    os.makedirs(saves_dir, exist_ok=True)
    return os.path.join(saves_dir, "score_history.json")


def load_history():
    path = _save_path()
    if os.path.isfile(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict) and "history" in data:
                    return data
        except Exception:
            pass
    return {"high_score": None, "history": []}


def save_score_entry(score, won, planets_done):
    data = load_history()
    history = data.get("history", [])
    game_no = len(history) + 1
    entry = {
        "game_number": game_no,
        "score": int(score),
        "won": bool(won),
        "planets_done": int(planets_done),
        "quiz_correct": int(_STATE.get("quiz_correct_n", 0)) if _STATE else 0,
        "quiz_total": int(_STATE.get("quiz_total_n", 0)) if _STATE else 0,
        "timestamp": time.strftime("%Y-%m-%d %H:%M")
    }
    history.append(entry)
    scores = [e["score"] for e in history]
    high = max(scores) if scores else int(score)
    out = {"high_score": high, "last_score": int(score), "last_won": bool(won), "history": history}
    try:
        with open(_save_path(), "w", encoding="utf-8") as f:
            json.dump(out, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print("AstroHop save error:", e)
    bge.logic.globalDict["last_score"] = int(score)
    bge.logic.globalDict["last_won"] = bool(won)
    bge.logic.globalDict["last_planets"] = int(planets_done)
    bge.logic.globalDict["high_score"] = high
    return out


def get_history_summary():
    data = load_history()
    history = data.get("history", [])
    high = data.get("high_score")
    if not history:
        return "No game history yet.\nHIGH SCORE: -"
    recent = history[-6:]
    lines = []
    for e in recent:
        status = "WON" if e.get("won") else "LOST"
        star = " [BEST]" if e.get("score") == high else ""
        lines.append(
            f"Game #{e['game_number']}: {e['score']} pts ({status}, {e.get('planets_done', 0)}/8){star}"
        )
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Color Palette (GDD Section 9)
# ---------------------------------------------------------------------------
COL_BG_NAVY = (0.043, 0.063, 0.188, 0.94)     # #0B1030
COL_PANEL = (0.078, 0.129, 0.290, 0.95)       # #14214A
COL_YELLOW = (1.000, 0.784, 0.341, 1.0)       # #FFC857
COL_GREEN = (0.114, 0.620, 0.459, 1.0)        # #1D9E75
COL_GREEN_HOVER = (0.160, 0.750, 0.560, 1.0)
COL_RED = (0.850, 0.280, 0.280, 1.0)
COL_WHITE = (1.000, 1.000, 1.000, 1.0)        # pure white
COL_BTN = (0.130, 0.200, 0.420, 1.0)
COL_BTN_HOVER = (0.200, 0.310, 0.620, 1.0)


# ---------------------------------------------------------------------------
# Runtime State (per Game scene)
# ---------------------------------------------------------------------------
_STATE = {}


# ---------------------------------------------------------------------------
# Background music (aud module, built into UPBGE)
# Put files in assets/audio/:  music_menu.(mp3|ogg|wav)  music_game.(...)
# Falls back to any audio file in that folder. Keeps playing across scenes.
# ---------------------------------------------------------------------------
MUSIC_VOLUME = 0.5            # menu / win / game over screens
MUSIC_VOLUME_GAME = 0.25      # quieter while playing so sound effects are heard
try:
    import aud as _aud
except Exception:
    _aud = None


def _music_file(kind):
    folder = os.path.join(_base_dir(), "assets", "audio")
    try:
        files = os.listdir(folder)
    except Exception:
        return None
    exts = (".ogg", ".mp3", ".wav", ".flac")
    for f in files:
        if f.lower().startswith("music_" + kind) and f.lower().endswith(exts):
            return os.path.join(folder, f)
    for f in sorted(files):
        if f.lower().endswith(exts) and not f.lower().startswith("sfx"):
            return os.path.join(folder, f)
    return None


def play_music(kind="game"):
    if _aud is None:
        print("AstroHop: aud module not available, no music")
        return
    path = _music_file(kind)
    if not path:
        print("AstroHop: no music file in assets/audio/")
        return
    gd = bge.logic.globalDict
    h = gd.get("_music_handle")
    if gd.get("_music_path") == path and h is not None:
        try:
            if h.status:
                h.resume()
                h.volume = MUSIC_VOLUME_GAME if kind == "game" else MUSIC_VOLUME
                return  # same song already active (ensure resumed & right volume)
        except Exception:
            pass
    stop_music()
    try:
        dev = gd.get("_music_device") or _aud.Device()
        gd["_music_device"] = dev
        snd = _aud.Sound(path).loop(-1)
        h = dev.play(snd)
        h.volume = MUSIC_VOLUME_GAME if kind == "game" else MUSIC_VOLUME
        gd["_music_handle"] = h
        gd["_music_path"] = path
    except Exception as e:
        print("AstroHop music error:", e)


SFX_VOLUME = 1.0


def _set_game_music_vol(vol):
    try:
        h = bge.logic.globalDict.get("_music_handle")
        if h is not None and h.status:
            h.volume = float(vol)
    except Exception:
        pass


def play_sfx_handle(name, volume=None):
    """Play assets/audio/sfx_<name>.* or <name>.* once and return the aud handle (or None)."""
    if _aud is None:
        return None
    gd = bge.logic.globalDict
    cache = gd.setdefault("_sfx_cache", {})
    if name not in cache:
        cache[name] = None
        folder = os.path.join(_base_dir(), "assets", "audio")
        nl = name.lower()
        exts = (".ogg", ".mp3", ".wav", ".flac", ".mpeg")
        try:
            for f in os.listdir(folder):
                fl = f.lower()
                if (fl.startswith("sfx_" + nl + ".") or fl.startswith(nl + ".")) and fl.endswith(exts):
                    snd = _aud.Sound(os.path.join(folder, f))
                    try:
                        snd = snd.cache()
                    except Exception:
                        pass
                    cache[name] = snd
                    break
        except Exception as e:
            print("AstroHop sfx error:", name, e)
        if cache[name] is None:
            print("AstroHop: no sound file %s in assets/audio/" % name)
    snd = cache.get(name)
    if snd is None:
        return None
    try:
        dev = gd.get("_music_device") or _aud.Device()
        gd["_music_device"] = dev
        h = dev.play(snd)
        h.volume = SFX_VOLUME if volume is None else float(volume)
        return h
    except Exception as e:
        print("AstroHop sfx error:", name, e)
        return None


def play_sfx(name, volume=None):
    """Play assets/audio/sfx_<name>.* or <name>.* once. Silent if missing."""
    play_sfx_handle(name, volume=volume)


def _play_quiz_tick(urgent=False):
    """Play a tense countdown clock tick for the active quiz timer."""
    if _aud is None:
        return
    gd = bge.logic.globalDict
    key = "_tick_urgent" if urgent else "_tick_normal"
    snd = gd.get(key)
    if snd is None:
        # Prefer custom assets/audio/sfx_tick*.wav|mp3|ogg if provided, else synthesize crisp clock tick
        folder = os.path.join(_base_dir(), "assets", "audio")
        prefixes = ("sfx_tick_urgent.", "sfx_tick.") if urgent else ("sfx_tick.",)
        try:
            if os.path.isdir(folder):
                for pfx in prefixes:
                    for f in os.listdir(folder):
                        fl = f.lower()
                        if fl.startswith(pfx) and fl.endswith((".ogg", ".mp3", ".wav", ".flac")):
                            snd = _aud.Sound(os.path.join(folder, f)).cache()
                            break
                    if snd is not None:
                        break
        except Exception:
            pass
        if snd is None:
            try:
                if urgent:
                    hi = _aud.Sound.sine(1480).limit(0.0, 0.065).fadeout(0.01, 0.055)
                    lo = _aud.Sound.triangle(740).limit(0.0, 0.05).fadeout(0.008, 0.042).volume(0.45)
                    snd = hi.mix(lo).volume(0.55)
                else:
                    hi = _aud.Sound.sine(1120).limit(0.0, 0.042).fadeout(0.006, 0.036)
                    lo = _aud.Sound.triangle(560).limit(0.0, 0.032).fadeout(0.005, 0.027).volume(0.40)
                    snd = hi.mix(lo).volume(0.38)
            except Exception as e:
                print("AstroHop quiz tick synth error:", e)
                return
        gd[key] = snd
    try:
        dev = gd.get("_music_device") or _aud.Device()
        gd["_music_device"] = dev
        dev.play(snd)
    except Exception as e:
        print("AstroHop quiz tick play error:", e)


def stop_music():
    h = bge.logic.globalDict.get("_music_handle")
    if h is not None:
        try:
            h.stop()
        except Exception:
            pass
    bge.logic.globalDict["_music_handle"] = None
    bge.logic.globalDict["_music_path"] = None


def set_music_paused(paused):
    h = bge.logic.globalDict.get("_music_handle")
    if h is None:
        return
    try:
        h.pause() if paused else h.resume()
    except Exception:
        pass


def _get_player():
    scene = bge.logic.getCurrentScene()
    return scene.objects.get("Player")


# ---------------------------------------------------------------------------
# ARENA EXTENSION (runtime, no .blend edit)
# Pushes everything ahead of the start (planets, triggers, platforms, flag...)
# forward along +X and fills the new space with EXTRA_OBSTACLES copies of the
# start platform, so the first planet only appears after a few jumps.
# Tweak these numbers freely:
# ---------------------------------------------------------------------------
EXTEND_ARENA = True
EXTRA_OBSTACLES = 3          # how many extra platforms before the first planet
OBSTACLE_GAP = 7.0           # empty space between platforms (lower = easier jumps)
OBSTACLE_LENGTH = 14.0       # length of each new platform (0 = same as start platform)
OBSTACLE_HEIGHTS = [0.0, 1.5, 0.5, 2.0, 1.0]   # small up/down variation per platform
_SKIP_MOVE = ("player", "camera", "kill", "light", "sun", "world", "background", "bg_", "sky",
              "astronaut", "flag_armature", "astronaut_rig")


def _mesh_len_x(obj):
    try:
        xs = []
        m = obj.meshes[0]
        for mat in range(m.numMaterials):
            for v in range(m.getVertexArrayLength(mat)):
                xs.append(m.getVertex(mat, v).x)
        if xs:
            return (max(xs) - min(xs)) * abs(obj.worldScale.x)
    except Exception:
        pass
    return 10.0


def _extend_arena(scene, player, start_pos):
    if not EXTEND_ARENA or EXTRA_OBSTACLES <= 0:
        return 0.0
    hit = player.rayCast([start_pos.x, start_pos.y, start_pos.z - 80.0], start_pos, 0)[0]
    if hit is None:
        print("AstroHop extend: no platform under Player_Start, skipped")
        return 0.0
    plat_len = _mesh_len_x(hit)
    new_len = OBSTACLE_LENGTH if OBSTACLE_LENGTH > 0 else plat_len
    plat_end = float(hit.worldPosition.x) + plat_len / 2.0
    shift = EXTRA_OBSTACLES * (new_len + OBSTACLE_GAP)
    moved = 0
    for o in list(scene.objects):
        if o is hit or o.parent is not None:
            continue
        n = o.name.lower()
        if any(k in n for k in _SKIP_MOVE):
            continue
        if float(o.worldPosition.x) > plat_end + 0.5:
            p = o.worldPosition.copy(); p.x += shift
            o.worldPosition = p
            moved += 1
    base_scale_x = hit.localScale.x * (new_len / max(plat_len, 0.01))
    x = plat_end + OBSTACLE_GAP + new_len / 2.0
    for i in range(EXTRA_OBSTACLES):
        try:
            c = scene.addObject(hit, None, 0)
            pos = hit.worldPosition.copy()
            pos.x = x
            pos.z = float(hit.worldPosition.z) + OBSTACLE_HEIGHTS[i % len(OBSTACLE_HEIGHTS)]
            c.worldPosition = pos
            c.worldOrientation = hit.worldOrientation.copy()
            sc = hit.localScale.copy(); sc.x = base_scale_x
            c.localScale = sc
            try:
                c.reinstancePhysicsMesh()
            except Exception:
                pass
        except Exception as e:
            print("AstroHop extend: copy failed", e)
        x += new_len + OBSTACLE_GAP
    print("AstroHop extend: start platform", hit.name, "len", round(plat_len, 1),
          "| moved", moved, "objects by", round(shift, 1))
    return shift


PANEL_SOLID = (0.055, 0.075, 0.165, 1.0)   # fully opaque navy behind big panels


def _solid_backing(panel):
    """Opaque filler as FIRST child of a big panel so nothing shows through."""
    try:
        r = RelativeLayout(pos=[0.5, 0.5], size=[1.0, 1.0], relative={"pos": True, "size": True},
                           bg_color=PANEL_SOLID, border_width=0, halign="center", valign="center")
        panel.add_widget(r)
        # modern colour accents: cyan frame + gold top strip
        for pos, size, col in (([0.5, 0.995], [1.0, 0.010], (0.97, 0.82, 0.50, 1.0)),
                               ([0.5, 0.0025], [1.0, 0.005], (0.36, 0.78, 0.91, 0.9)),
                               ([0.0015, 0.5], [0.003, 1.0], (0.36, 0.78, 0.91, 0.9)),
                               ([0.9985, 0.5], [0.003, 1.0], (0.36, 0.78, 0.91, 0.9))):
            panel.add_widget(RelativeLayout(pos=pos, size=size, relative={"pos": True, "size": True},
                                            bg_color=col, border_width=0, halign="center", valign="center"))
    except Exception as e:
        print("AstroHop backing error:", e)


def _cleanup_game_ui():
    _close_pause_canvas()
    _clear_menu()
    _MENU_NAV["btns"] = []
    del _SCREEN_BTNS[:]
    old_c = _STATE.get("canvas")
    if old_c is not None:
        try:
            old_c.show = False
            old_c.unregister()
        except Exception:
            pass
    try:
        h = _STATE.get("obs", {}).get("alien_chase_sfx_h")
        if h is not None and h.status:
            h.stop()
    except Exception:
        pass


def init_game():
    _cleanup_game_ui()
    play_music("game")
    bge.render.showMouse(True)
    scene = bge.logic.getCurrentScene()
    player = scene.objects.get("Player")
    pstart = scene.objects.get("Player_Start")
    if player is None:
        return

    _ANIM.clear()
    # Hide physics cube visually during gameplay when Astronaut mesh is attached
    rig = scene.objects.get("Astronaut_Rig_Root")
    if rig is not None:
        player.setVisible(False, False)
        rig.setVisible(True, True)
        # Make the astronaut bigger / taller (edit CHARACTER_SCALE to tweak)
        try:
            rig.localScale = (CHARACTER_SCALE, CHARACTER_SCALE, CHARACTER_SCALE * CHARACTER_HEIGHT_BOOST)
        except Exception as e:
            print("AstroHop scale error:", e)

    start_pos = pstart.worldPosition.copy() if pstart else player.worldPosition.copy()
    lane_y = float(start_pos.y)
    player.worldPosition = start_pos
    player["lane_y"] = lane_y
    player["score"] = 0
    player["Score"] = 0
    player["lives"] = MAX_LIVES
    player["planets_done"] = 0
    player["checkpoint_x"] = float(start_pos.x)
    player["checkpoint_y"] = lane_y
    player["checkpoint_z"] = float(start_pos.z + 0.1)
    player["ui_lock"] = False
    _CAM["mode"] = 0; _CAM["orig_ori"] = None
    player["game_won"] = False
    player["facing"] = 1

    try:
        _ext = _extend_arena(scene, player, start_pos)
    except Exception as e:
        print("AstroHop extend error:", e); _ext = 0.0
    kz_init = scene.objects.get("kill zone") or scene.objects.get("kill_zone") or scene.objects.get("Kill_Zone")
    if kz_init is not None:
        kz_init.visible = False
        if _ext > 0:   # stretch the kill zone so it still covers the longer arena
            try:
                sc = kz_init.localScale.copy()
                old_len = _mesh_len_x(kz_init)
                sc.x *= (old_len + _ext) / max(old_len, 0.01)
                kz_init.localScale = sc
                p = kz_init.worldPosition.copy(); p.x += _ext / 2.0
                kz_init.worldPosition = p
            except Exception:
                pass

    cam = scene.objects.get("Camera")
    if cam is not None:
        scene.active_camera = cam
    cp = scene.objects.get("Camera_Pivot")
    if cp is not None:
        try:
            cp.localOrientation = Euler((0.0, 0.0, 0.0), "XYZ").to_matrix()
        except Exception:
            pass

    planets_json = _load_json(os.path.join("data", "planets_data.json"), {"planets": FALLBACK_PLANETS})
    quiz_json = _load_json(os.path.join("data", "quiz_questions.json"), {"questions": FALLBACK_QUESTIONS})

    canvas = Canvas()

    # --- Premium HUD (glowing gold-rimmed dark cards) ---
    H_GOLD = UI_GOLD_TEXT
    H_GLOW = (1.00, 0.78, 0.28, 0.90)
    H_CARD = (0.085, 0.120, 0.245, 0.96)
    H_CYAN = (0.40, 0.85, 1.00, 1.0)
    H_DIM = (1, 1, 1, 0.12)

    def _card(x, y, w, h, glow=False):
        if glow:  # soft outer glow
            g = RelativeLayout(pos=[x, y], size=[w + 0.006, h + 0.012], relative={"pos": True, "size": True},
                               bg_color=(1.0, 0.72, 0.22, 0.12), border_width=2, border_color=H_GLOW,
                               halign="center", valign="center")
            canvas.add_widget(g)
        c = RelativeLayout(pos=[x, y], size=[w, h], relative={"pos": True, "size": True},
                           bg_color=H_CARD, border_width=2, border_color=H_GLOW,
                           halign="center", valign="center")
        canvas.add_widget(c)
        return c

    def _t(parent, x, y, text, col, size, align="left"):
        w = Label(pos=[x, y], relative={"pos": True}, text=text, font_color=col,
                  font_size=size, halign=align, valign="center", shadow=True)
        parent.add_widget(w)
        return w

    # Planet progress (top-left)
    c1 = _card(0.155, 0.90, 0.258, 0.117)
    _t(c1, 0.06, 0.74, "EXPEDITION PROGRESS", H_GOLD, 14)
    lbl_planets = _t(c1, 0.06, 0.38, "PLANET 0 / 8", COL_WHITE, 26)
    prog_bg = RelativeLayout(pos=[0.06, 0.14], size=[0.88, 0.10], relative={"pos": True, "size": True},
                             bg_color=H_DIM, halign="left", valign="center")
    c1.add_widget(prog_bg)
    prog_bar = RelativeLayout(pos=[0.06, 0.14], size=[0.001, 0.10], relative={"pos": True, "size": True},
                              bg_color=UI_GOLD_LIGHT, halign="left", valign="center")
    c1.add_widget(prog_bar)

    # Score (top-center) - big number
    c2 = _card(0.475, 0.90, 0.345, 0.117)
    _t(c2, 0.5, 0.74, "SCORE", H_GOLD, 14, "center")
    lbl_score = _t(c2, 0.5, 0.36, "0", COL_WHITE, 38, "center")

    # Lives (top-right) - 5 star badges matching reference UI
    c3 = _card(0.762, 0.90, 0.203, 0.117)
    _t(c3, 0.08, 0.74, "LIVES", H_GOLD, 14)
    lbl_lives = _t(c3, 0.92, 0.74, f"{MAX_LIVES} / {MAX_LIVES}", COL_WHITE, 14, "right")
    life_pips = []
    for i in range(MAX_LIVES):
        star = _t(c3, 0.14 + i * 0.18, 0.34, "\u2605", (0.98, 0.72, 0.22, 1.0), 28, "center")
        life_pips.append(star)

    # Shortcut list (far right) - small table instead of the PAUSE button
    keys = RelativeLayout(pos=[0.930, 0.80], size=[0.128, 0.34], relative={"pos": True, "size": True},
                          bg_color=UI_CARD, border_width=1, border_color=UI_CARD_BORDER,
                          halign="center", valign="center")
    canvas.add_widget(keys)
    _t(keys, 0.5, 0.94, "SHORTCUTS", H_GOLD, 11, "center")
    rows = (("TAB", "Orbit Cam"), ("S", "Pause"), ("D", "Walk"), ("SPACE", "Run"), ("A", "Back"), ("W", "Jump"),
            ("E", "Wave"), ("F", "Plant flag"), ("Q", "Breathe"), ("ENTER", "Continue"))
    yy = 0.84
    for k, v in rows:
        _t(keys, 0.08, yy, k, UI_CYAN, 10)
        _t(keys, 0.92, yy, v, UI_SOFT, 10, "right")
        yy -= 0.085
    btn_menu = keys

    # --- Toast banner: gold pill like a game announcement ---
    toast_box = RelativeLayout(pos=[0.5, 0.80], size=[0.54, 0.075], relative={"pos": True, "size": True},
                               bg_color=H_GOLD, border_width=3, border_color=(0.85, 0.42, 0.05, 1.0),
                               halign="center", valign="center", show=False)
    canvas.add_widget(toast_box)
    toast_lbl = Label(pos=[0.5, 0.5], relative={"pos": True}, text="", font_color=(0.0, 0.0, 0.0, 1.0),
                      font_size=24, halign="center", valign="center", shadow=False)
    toast_box.add_widget(toast_lbl)

    # --- Planet Information Panel (07) - right side card ---
    COL_CARD = UI_CARD
    COL_GOLD_ = UI_TITLE
    COL_CYAN_ = UI_CYAN
    COL_TEAL = (0.06, 0.30, 0.36, 1.0)
    COL_TEAL_HOVER = (0.09, 0.42, 0.48, 1.0)
    COL_OPT = (0.09, 0.11, 0.17, 1.0)
    COL_OPT_HOVER = (1.0, 1.0, 1.0, 0.10)
    COL_IMGBOX = (0.03, 0.04, 0.08, 1.0)

    # Colors from the HTML design tokens
    P_PANEL = UI_CARD
    P_NAVY = (1.0, 1.0, 1.0, 0.05)
    P_DEEP = (0.043, 0.063, 0.125, 0.92)    # #0B1020
    P_GOLD = UI_GOLD_TEXT
    P_LGOLD = UI_TITLE
    P_CYAN = UI_CYAN
    P_OUT = UI_CARD_BORDER
    P_SEC = UI_MUTED
    P_TEALC = (0.0, 0.212, 0.251, 0.85)     # #003640

    def _lbl(parent, x, y, text, col, size, align="left"):
        w = Label(pos=[x, y], relative={"pos": True}, text=text, font_color=col,
                  font_size=size, halign=align, valign="center", shadow=False)
        parent.add_widget(w)
        return w

    def _box(parent, x, y, w, h, bg, border=None, bw=1, show=True):
        r = RelativeLayout(pos=[x, y], size=[w, h], relative={"pos": True, "size": True},
                           bg_color=bg, border_width=bw if border else 0, border_color=border or (0, 0, 0, 0),
                           halign="center", valign="center", show=show)
        parent.add_widget(r)
        return r

    # --- Planet Information Panel (07) - CENTERED, wide card ---
    info_panel = RelativeLayout(
        pos=[0.5, 0.485], size=[0.735, 0.667], relative={"pos": True, "size": True},
        bg_color=P_PANEL, border_width=1, border_color=UI_CARD_BORDER,
        halign="center", valign="center", show=False)
    canvas.add_widget(info_panel)
    _solid_backing(info_panel)

    # header: "PLANET DISCOVERED" chip + name + nickname + timer pill
    chip = _box(info_panel, 0.17, 0.92, 0.24, 0.06, (0.0, 0.212, 0.251, 0.40), (0.412, 0.804, 0.898, 0.30))
    _lbl(chip, 0.5, 0.5, "PLANET DISCOVERED", P_CYAN, 14, "center")
    info_kicker = chip
    info_title = _lbl(info_panel, 0.06, 0.81, "PLANET", P_LGOLD, 48)
    info_nick = _lbl(info_panel, 0.36, 0.80, "", P_GOLD, 17)
    info_timer_box = _box(info_panel, 0.88, 0.85, 0.12, 0.08, P_TEALC, (0.412, 0.804, 0.898, 0.70))
    info_timer = _lbl(info_timer_box, 0.5, 0.5, "15s", (0.84, 0.96, 1.0, 1.0), 20, "center")
    info_bonus = _lbl(info_panel, 0.94, 0.75, "+10 PTS", P_CYAN, 15, "right")
    _box(info_panel, 0.5, 0.72, 0.90, 0.003, P_OUT)

    # left column: planet image in a dark rounded box
    img_box = _box(info_panel, 0.25, 0.44, 0.36, 0.44, P_DEEP, P_OUT)
    planet_imgs = {}
    for p in planets_json.get("planets", FALLBACK_PLANETS):
        ipath = os.path.join(_base_dir(), p.get("image", f"imgFactsPlanet/{p.get('name_en','').upper()}.jpg"))
        if not os.path.isfile(ipath):
            continue
        try:
            im = Image(pos=[0.5, 0.5], size=[1.0, 1.0], relative={"pos": True, "size": True},
                       texture=ipath, halign="center", valign="center", use_aspect_ratio=True)
            im.show = False
            img_box.add_widget(im)
            planet_imgs[p["order"]] = im
        except Exception as e:
            print("AstroHop: could not load planet image:", ipath, e)

    # right column: DID YOU KNOW? + fact text + 3 telemetry cards (aligned at x=0.49)
    _lbl(info_panel, 0.49, 0.665, "DID YOU KNOW?", P_LGOLD, 24)
    info_body = _lbl(info_panel, 0.49, 0.51, "", UI_TEXT, 16)
    tele_vals = []
    for k, (head, col) in enumerate((("ORDER", P_LGOLD), ("TYPE", (0.957, 0.953, 0.937, 1.0)), ("MOONS", P_CYAN))):
        c = _box(info_panel, 0.5625 + k * 0.152, 0.27, 0.145, 0.12, P_NAVY, P_OUT)
        _lbl(c, 0.10, 0.72, head, P_SEC, 13)
        tele_vals.append(_lbl(c, 0.10, 0.30, "-", col, 18))

    # bottom: progress bar (cyan -> light gold), note, CONTINUE TO QUIZ
    _box(info_panel, 0.5, 0.155, 0.90, 0.003, (0.255, 0.275, 0.345, 0.6))
    bar_bg = RelativeLayout(pos=[0.05, 0.12], size=[0.90, 0.018], relative={"pos": True, "size": True},
                            bg_color=P_NAVY, halign="left", valign="center")
    info_panel.add_widget(bar_bg)
    info_bar = RelativeLayout(pos=[0.05, 0.12], size=[0.90, 0.018], relative={"pos": True, "size": True},
                              bg_color=P_CYAN, halign="left", valign="center")
    info_panel.add_widget(info_bar)
    info_note = _lbl(info_panel, 0.05, 0.055, "Panel closes automatically in 15 seconds", P_SEC, 14)
    info_btn = LabelButton(
        pos=[0.815, 0.055], size=[0.29, 0.082], relative={"pos": True, "size": True},
        bg_color=UI_GOLD_LIGHT, hover_color=(1.0, 0.93, 0.74, 1.0), border_width=0, border_color=(0, 0, 0, 0),
        text="ENTER ->", text_pos=[0.5, 0.5], font_size=19, font_color=UI_DARK_TEXT,
        halign="center", valign="center", on_press=lambda _w: close_info_panel())
    info_panel.add_widget(info_btn)

    # bottom-center PLANET PROGRESS pill (shown with the panel)
    prog_pill = RelativeLayout(pos=[0.5, 0.06], size=[0.24, 0.05], relative={"pos": True, "size": True},
                               bg_color=(0.090, 0.114, 0.169, 0.90), border_width=1, border_color=P_GOLD,
                               halign="center", valign="center", show=False)
    canvas.add_widget(prog_pill)
    _lbl(prog_pill, 0.07, 0.5, "PLANET PROGRESS", P_SEC, 14)
    prog_pill_num = _lbl(prog_pill, 0.50, 0.5, "00 / 08", P_CYAN, 16)
    prog_pill_name = _lbl(prog_pill, 0.95, 0.5, "", P_LGOLD, 16, "right")

    # --- Planet Quiz Panel (08) - center card ---
    quiz_panel = RelativeLayout(
        pos=[0.5, 0.47], size=[0.78, 0.78], relative={"pos": True, "size": True},
        bg_color=(0, 0, 0, 0), border_width=0, border_color=(0, 0, 0, 0),
        halign="center", valign="center", show=False)
    canvas.add_widget(quiz_panel)
    # Modern glass panel: gradient navy (slightly see-through), cyan->purple glowing frame
    try:
        quiz_panel.add_widget(Image(pos=[0.5, 0.5], size=[1.03, 1.04], relative={"pos": True, "size": True},
                                    texture=os.path.join(_base_dir(), "assets", "ui", "panel_quiz.png"),
                                    halign="center", valign="center", use_aspect_ratio=False))
    except Exception as e:
        print("AstroHop quiz panel image error:", e)
        _solid_backing(quiz_panel)
    quiz_red = None
    try:
        quiz_red = Image(pos=[0.5, 0.5], size=[1.03, 1.04], relative={"pos": True, "size": True},
                         texture=os.path.join(_base_dir(), "assets", "ui", "panel_quiz_red.png"),
                         halign="center", valign="center", use_aspect_ratio=False)
        quiz_panel.add_widget(quiz_red)
        quiz_red.show = False
    except Exception as e:
        print("AstroHop red frame error:", e)
    _lbl(quiz_panel, 0.06, 0.93, "QUIZ TIME", COL_CYAN_, 13)
    quiz_count = _lbl(quiz_panel, 0.60, 0.93, "", COL_CYAN_, 13)
    quiz_title = _lbl(quiz_panel, 0.06, 0.87, "PLANET QUIZ", COL_GOLD_, 34)
    quiz_timer_box = RelativeLayout(pos=[0.88, 0.89], size=[0.15, 0.06], relative={"pos": True, "size": True},
                                    bg_color=COL_TEAL, border_width=1, border_color=COL_CYAN_,
                                    halign="center", valign="center")
    quiz_panel.add_widget(quiz_timer_box)
    quiz_timer = _lbl(quiz_timer_box, 0.5, 0.5, "10s", COL_WHITE, 14, "center")
    quiz_q = _lbl(quiz_panel, 0.06, 0.74, "", UI_TEXT, 22)
    quiz_div = RelativeLayout(pos=[0.5, 0.815], size=[0.88, 0.003], relative={"pos": True, "size": True},
                              bg_color=(1, 1, 1, 0.10), halign="center", valign="center")
    quiz_panel.add_widget(quiz_div)
    quiz_btns = []
    quiz_badges = []
    for idx, (bx, by) in enumerate(((0.265, 0.57), (0.735, 0.57), (0.265, 0.42), (0.735, 0.42))):
        b = LabelButton(
            pos=[bx, by], size=[0.44, 0.125], relative={"pos": True, "size": True},
            bg_color=COL_OPT, hover_color=COL_OPT_HOVER, border_width=1,
            border_color=(1, 1, 1, 0.12), text="", text_pos=[0.18, 0.5],
            font_size=15, font_color=COL_WHITE, halign="center", valign="center", halign_text="left",
            on_press=lambda _w, i=idx: _select_quiz_option(i))
        quiz_panel.add_widget(b)
        quiz_btns.append(b)
        bsz = 0.072                                  # circle height (panel units)
        bw_ = bsz * 0.72 / 1.30                      # width so it stays round in this panel
        badge = Image(pos=[bx - 0.175, by], size=[bw_, bsz], relative={"pos": True, "size": True},
                      texture=os.path.join(_base_dir(), "assets", "ui", "pills", "pill_badge_1.png"),
                      halign="center", valign="center", use_aspect_ratio=False)
        quiz_panel.add_widget(badge)
        letter = _lbl(quiz_panel, bx - 0.175, by, "ABCD"[idx], COL_CYAN_, 16, "center")
        badge.letter = letter
        quiz_badges.append(badge)
    quiz_result = RelativeLayout(pos=[0.5, 0.25], size=[0.88, 0.13], relative={"pos": True, "size": True},
                                 bg_color=(0.60, 0.02, 0.02, 1.0), border_width=1, border_color=(1, 0.4, 0.4, 0.6),
                                 halign="center", valign="center", show=False)
    quiz_panel.add_widget(quiz_result)
    quiz_feedback = _lbl(quiz_result, 0.04, 0.68, "", COL_WHITE, 15)
    quiz_pts = _lbl(quiz_result, 0.96, 0.68, "", COL_WHITE, 15, "right")
    quiz_correct = _lbl(quiz_result, 0.04, 0.30, "", COL_WHITE, 14)
    quiz_div2 = RelativeLayout(pos=[0.5, 0.165], size=[0.88, 0.003], relative={"pos": True, "size": True},
                               bg_color=(1, 1, 1, 0.10), halign="center", valign="center")
    quiz_panel.add_widget(quiz_div2)
    quiz_note = _lbl(quiz_panel, 0.06, 0.07, "CORRECT: +5 PTS   -   WRONG / TIME UP: -5 PTS", (0.72, 0.78, 0.88, 1), 15)
    quiz_submit = LabelButton(
        pos=[0.80, 0.07], size=[0.32, 0.088], relative={"pos": True, "size": True},
        bg_color=(0.09, 0.11, 0.17, 0.95), hover_color=(0.09, 0.11, 0.17, 1.0), border_width=1,
        border_color=(0.25, 0.27, 0.35, 1.0), text="SUBMIT ANSWER", text_pos=[0.5, 0.5], font_size=20,
        font_color=(1.0, 1.0, 1.0, 1.0), halign="center", valign="center",
        on_press=lambda _w: _submit_quiz())
    quiz_panel.add_widget(quiz_submit)
    quiz_continue = LabelButton(
        pos=[0.80, 0.07], size=[0.32, 0.088], relative={"pos": True, "size": True},
        bg_color=UI_GOLD_LIGHT, hover_color=(1.0, 0.93, 0.74, 1.0), border_width=0,
        text="CONTINUE ->", text_pos=[0.5, 0.5], font_size=20, font_color=(0.06, 0.08, 0.13, 1.0),
        halign="center", valign="center", show=False, on_press=lambda _w: close_quiz_panel())
    quiz_panel.add_widget(quiz_continue)
    _set_btn_show(quiz_continue, False)

    # --- Pre-Game Mission Briefing Card (no timer; pauses player until START MISSION) ---
    intro_panel = RelativeLayout(
        pos=[0.5, 0.48], size=[0.56, 0.58], relative={"pos": True, "size": True},
        bg_color=(0.085, 0.120, 0.245, 0.97), border_width=2, border_color=(1.0, 0.78, 0.28, 0.95),
        halign="center", valign="center", show=True)
    canvas.add_widget(intro_panel)
    intro_pill = _box(intro_panel, 0.50, 0.88, 0.52, 0.10, (1.0, 0.84, 0.36, 1.0), (1.0, 0.92, 0.65, 1.0), bw=2)
    _lbl(intro_pill, 0.50, 0.50, "MISSION BRIEFING", (0.08, 0.06, 0.03, 1.0), 22, "center")
    _lbl(intro_panel, 0.50, 0.75, "EXPEDITION OBJECTIVE", P_CYAN, 13, "center")
    _box(intro_panel, 0.50, 0.69, 0.86, 0.003, (1.0, 0.78, 0.28, 0.25))
    _lbl(intro_panel, 0.07, 0.57,
         "Hop across the orbital platforms and reach all 8 planets\n"
         "from Mercury to Neptune. Touch each planet to learn its\n"
         "facts, pass the quizzes, and plant the flag on Neptune.",
         UI_TEXT, 18)
    for k, (val, head, col) in enumerate((
        ("8 PLANETS", "COLLECT ALL", P_CYAN),
        ("5 \u2605 LIVES", "CHECKPOINTS 2, 4, 6", (0.98, 0.72, 0.22, 1.0)),
        ("+10 / +5", "DISCOVER & QUIZ", UI_GREEN),
    )):
        mc = _box(intro_panel, 0.21 + k * 0.29, 0.34, 0.26, 0.16, P_NAVY, P_OUT)
        _lbl(mc, 0.50, 0.64, val, col, 18, "center")
        _lbl(mc, 0.50, 0.26, head, P_SEC, 11, "center")
    _lbl(intro_panel, 0.07, 0.125, "Press ENTER or click START MISSION when ready", P_SEC, 14)
    intro_btn = LabelButton(
        pos=[0.78, 0.125], size=[0.30, 0.105], relative={"pos": True, "size": True},
        bg_color=UI_GOLD_LIGHT, hover_color=(1.0, 0.93, 0.74, 1.0), border_width=0, border_color=(0, 0, 0, 0),
        text="START MISSION ->", text_pos=[0.5, 0.5], font_size=16, font_color=UI_DARK_TEXT,
        halign="center", valign="center", on_press=lambda _w: close_intro_panel())
    intro_panel.add_widget(intro_btn)

    # Floating +SCORE indicator added LAST so it always renders above all panels
    score_pop = Label(pos=[0.475, 0.834], relative={"pos": True}, text="", font_color=UI_GREEN,
                      font_size=26, halign="center", valign="center", shadow=True, show=False)
    canvas.add_widget(score_pop)

    quizzes_by_order = {}
    for q in quiz_json.get("questions", FALLBACK_QUESTIONS):
        quizzes_by_order.setdefault(int(q.get("about_planet_order", q["triggered_after_planet"])), []).append(q)

    _STATE.clear()
    _STATE.update({
        "planets": {p["order"]: p for p in planets_json.get("planets", FALLBACK_PLANETS)},
        "quizzes": quizzes_by_order,
        "visited": set(),
        "answered": set(),
        "checkpoints": set(),
        "canvas": canvas,
        "lbl_score": lbl_score,
        "lbl_planets": lbl_planets,
        "lbl_lives": lbl_lives,
        "toast_lbl": toast_lbl,
        "toast_until": 0.0,
        "info_panel": info_panel,
        "info_title": info_title,
        "info_bonus": info_bonus,
        "info_body": info_body,
        "info_close_at": 0.0,
        "info_order": 0,
        "auto_step_until": 0.0,
        "pending_quiz_order": 0,
        "quiz_panel": quiz_panel,
        "quiz_title": quiz_title,
        "quiz_q": quiz_q,
        "quiz_btns": quiz_btns,
        "quiz_feedback": quiz_feedback,
        "active_quiz": None,
        "quiz_deadline": 0.0,
        "quiz_close_at": 0.0,
        "win_at": 0.0,
        "score_saved": False,
        "last_facing": 1,
        "fall_cooldown_until": 0.0,
        "fall_z": 2.0,
        "lives": MAX_LIVES,
        "fall_armed": True,
        "start_z": float(start_pos.z),
    })
    _STATE.update({
        "info_nick": info_nick, "info_timer": info_timer, "info_bar": info_bar,
        "info_note": info_note, "planet_imgs": planet_imgs,
        "quiz_timer": quiz_timer, "quiz_result": quiz_result, "quiz_pts": quiz_pts,
        "quiz_correct": quiz_correct, "quiz_continue": quiz_continue,
        "quiz_wait_order": 0, "quiz_jumps": 0, "quiz_open_at": 0.0,
        "toast_box": toast_box, "prog_bar": prog_bar, "life_pips": life_pips,
        "quiz_badges": quiz_badges, "tele_vals": tele_vals, "prog_pill": prog_pill,
        "prog_pill_num": prog_pill_num, "prog_pill_name": prog_pill_name, "quiz_submit": quiz_submit, "quiz_selected": -1,
        "quiz_correct_n": 0, "quiz_total_n": 0, "paused": False, "pause_canvas": None, "pause_started": 0.0,
        "win_pending": False,
        "quiz_red": quiz_red, "quiz_count": quiz_count, "score_pop": score_pop,
        "score_pop_until": 0.0, "score_last": 0, "quiz_queue": [], "shake_until": 0.0,
        "planet_bob": None, "intro_panel": intro_panel, "intro_btn": intro_btn,
    })
    player["ui_lock"] = True
    set_music_paused(False)

    # Start Flag_Wave loop on Flag_Armature, hide Alien_Armature until CP3 cutscene
    flag_arm = scene.objects.get("Flag_Armature")
    if flag_arm is not None:
        flag_arm.playAction("Flag_Wave", 1, 40, layer=0, play_mode=bge.logic.KX_ACTION_MODE_LOOP)
    jup = scene.objects.get("Planet_Jupiter") or scene.objects.get("Planet_Position_05_Jupiter")
    jx0 = jup.worldPosition.x if jup else 442.48
    jz0 = (jup.worldPosition.z - 8.0) if jup else 104.9
    for _anm, _bsc in (("Alien_Armature_Mega", 46.0), ("Alien_Armature", 32.0), ("Alien_Armature_Med", 22.0), ("Alien_Armature_Small1", 14.0), ("Alien_Armature_Small2", 14.0)):
        _ao = scene.objects.get(_anm)
        if _ao is not None:
            _ao.localScale = (_bsc, _bsc, _bsc)
            _ao.worldPosition = (jx0, -23.07, jz0)
            _ao.setVisible(False, True)


def _hud_lives(lives):
    lives = max(0, int(lives))
    _STATE["lbl_lives"].text = f"{lives} / {MAX_LIVES}"
    try:
        _STATE["lbl_lives"].font_color = UI_RED if lives <= 1 else COL_WHITE
    except Exception:
        pass
    star_on = UI_RED if lives <= 1 else (0.98, 0.72, 0.22, 1.0)
    star_off = (0.38, 0.42, 0.50, 0.42)
    for i, star in enumerate(_STATE.get("life_pips", [])):
        alive = i < lives
        try:
            star.font_color = star_on if alive else star_off
        except Exception:
            pass


def _go_menu():
    """MENU button / ESC in the Game scene opens the pause menu."""
    toggle_pause()


def _pause_timers(delta):
    for k in ("info_close_at", "quiz_deadline", "quiz_open_at", "toast_until", "win_at", "fall_cooldown_until"):
        if _STATE.get(k, 0.0):
            _STATE[k] += delta


def toggle_pause():
    if not _STATE:
        return
    if _STATE.get("paused"):
        resume_game()
    else:
        pause_game()


def pause_game():
    player = _get_player()
    if player is None or _STATE.get("paused") or player.get("game_won", False):
        return
    _STATE["paused"] = True
    set_music_paused(True)
    _STATE["pause_started"] = time.time()
    _STATE["lock_before_pause"] = bool(player.get("ui_lock", False))
    player["ui_lock"] = True
    set_music_paused(True)
    try:
        ch = bge.constraints.getCharacter(player)
        if ch is not None:
            ch.walkDirection = (0.0, 0.0, 0.0)
    except Exception:
        pass
    try:
        player.suspendPhysics()
    except Exception:
        pass
    bge.render.showMouse(True)

    G = (1.00, 0.78, 0.28, 0.95)
    canvas = Canvas()
    dim = RelativeLayout(pos=[0.5, 0.5], size=[1.0, 1.0], relative={"pos": True, "size": True},
                         bg_color=(0.02, 0.03, 0.08, 0.60), halign="center", valign="center")
    canvas.add_widget(dim)
    card = RelativeLayout(pos=[0.5, 0.5], size=[0.32, 0.64], relative={"pos": True, "size": True},
                          bg_color=(0.085, 0.120, 0.245, 0.97), border_width=2, border_color=G,
                          halign="center", valign="center")
    canvas.add_widget(card)
    _solid_backing(card)

    def t(x, y, text, col, size):
        card.add_widget(Label(pos=[x, y], relative={"pos": True}, text=text, font_color=col,
                              font_size=size, halign="center", valign="center", shadow=False))

    t(0.5, 0.92, "ASTROHOP", (0.40, 0.85, 1.0, 1.0), 13)
    hdr = RelativeLayout(pos=[0.5, 0.82], size=[0.66, 0.10], relative={"pos": True, "size": True},
                         bg_color=(1.0, 0.84, 0.36, 1.0), border_width=2, border_color=(1.0, 0.93, 0.68, 1.0),
                         halign="center", valign="center")
    card.add_widget(hdr)
    hdr.add_widget(Label(pos=[0.5, 0.5], relative={"pos": True}, text="GAME PAUSED",
                         font_color=(0.08, 0.06, 0.03, 1.0), font_size=24, halign="center", valign="center", shadow=False))
    card.add_widget(RelativeLayout(pos=[0.5, 0.75], size=[0.88, 0.004], relative={"pos": True, "size": True},
                                   bg_color=(1, 1, 1, 0.10), halign="center", valign="center"))
    rows = [
        ("RESUME", G, (0.92, 0.77, 0.48, 1.0), (0.06, 0.08, 0.13, 1.0), G, resume_game),
        ("RESTART", (0.09, 0.11, 0.17, 1.0), (0.15, 0.18, 0.27, 1.0), COL_WHITE, (0.80, 0.65, 0.38, 0.6), restart_game),
        ("SETTINGS", (0.09, 0.11, 0.17, 1.0), (0.15, 0.18, 0.27, 1.0), COL_WHITE, (1, 1, 1, 0.15), lambda: _show_toast("SETTINGS COMING SOON", 1.5)),
        ("MAIN MENU", (0.09, 0.11, 0.17, 1.0), (0.15, 0.18, 0.27, 1.0), (0.85, 0.88, 0.94, 1.0), (1, 1, 1, 0.15), quit_to_menu),
    ]
    y = 0.62
    _STATE["pause_btns"] = []
    for text, bg, hov, fc, bc, cb in rows:
        b = LabelButton(
            pos=[0.5, y], size=[0.86, 0.11], relative={"pos": True, "size": True},
            bg_color=bg, hover_color=hov, border_width=1, border_color=bc,
            text=text, text_pos=[0.5, 0.5], font_size=16, font_color=fc,
            halign="center", valign="center", on_press=lambda _w, f=cb: (play_sfx("clickbuttom"), f()))
        card.add_widget(b)
        _STATE["pause_btns"].append((b, cb))
        y -= 0.15
    t(0.5, 0.06, "UP / DOWN  or  1-4 TO MOVE   -   ENTER TO SELECT   -   S TO RESUME", (0.67, 0.71, 0.76, 1.0), 10)
    _STATE["pause_sel"] = 0
    _pause_highlight()
    _STATE["pause_canvas"] = canvas


def _pause_highlight():
    sel = _STATE.get("pause_sel", 0)
    for k, (b, _cb) in enumerate(_STATE.get("pause_btns", [])):
        on = (k == sel)
        fcol = (0.063, 0.075, 0.122, 1.0) if on else (0.933, 0.949, 0.980, 1.0)
        _set_btn_color(b, (0.969, 0.871, 0.624, 1.0) if on else (0.09, 0.11, 0.17, 0.95))
        try:
            b.font_color = fcol
        except Exception:
            pass
        try:
            if hasattr(b, "label") and b.label is not None:
                b.label.font_color = fcol
        except Exception:
            pass


def _pause_keys():
    kb = bge.logic.keyboard.inputs
    btns = _STATE.get("pause_btns", [])
    if not btns:
        return
    sel = _STATE.get("pause_sel", 0)
    if kb[bge.events.UPARROWKEY].activated or kb[bge.events.WKEY].activated:
        sel = (sel - 1) % len(btns)
    if kb[bge.events.DOWNARROWKEY].activated:
        sel = (sel + 1) % len(btns)
    for k, key in enumerate((bge.events.ONEKEY, bge.events.TWOKEY, bge.events.THREEKEY, bge.events.FOURKEY)):
        if k < len(btns) and kb[key].activated:
            sel = k
    if sel != _STATE.get("pause_sel", 0):
        _STATE["pause_sel"] = sel
        _pause_highlight()
        play_sfx("clickbuttom")
    if kb[bge.events.RETKEY].activated or kb[bge.events.PADENTER].activated:
        play_sfx("clickbuttom")
        btns[sel][1]()


def _close_pause_canvas():
    c = _STATE.get("pause_canvas")
    if c is not None:
        for attr in ("remove", "kill", "end"):
            if hasattr(c, attr):
                try:
                    getattr(c, attr)(); break
                except Exception:
                    pass
        try:
            c.show = False
        except Exception:
            pass
    _STATE["pause_canvas"] = None


def resume_game():
    if not _STATE.get("paused"):
        return
    _close_pause_canvas()
    _pause_timers(time.time() - _STATE.get("pause_started", time.time()))
    _STATE["paused"] = False
    set_music_paused(False)
    player = _get_player()
    if player is not None:
        try:
            player.restorePhysics()
        except Exception:
            pass
        player["ui_lock"] = _STATE.get("lock_before_pause", False)


def restart_game():
    player = _get_player()
    if player is not None:
        try:
            player.restorePhysics()
        except Exception:
            pass
    _cleanup_game_ui()
    _STATE.clear()
    _ANIM.clear()
    stop_music()
    play_music("game")
    set_music_paused(False)
    bge.logic.getCurrentScene().replace("Game")


def quit_to_menu():
    _close_pause_canvas()
    _STATE["paused"] = False
    bge.logic.getCurrentScene().replace("Menu")


def _show_toast(msg, duration=2.2):
    if "toast_lbl" in _STATE:
        _STATE["toast_lbl"].text = msg
        _STATE["toast_lbl"].show = True
        if _STATE.get("toast_box") is not None:
            _STATE["toast_box"].show = True
        _STATE["toast_until"] = time.time() + duration


def _safe_floor_z(x):
    """Return lowest safe Z threshold along the scaled Arena_Orbital platforms."""
    if x < -325.0:
        return -8.0
    if x < 280.0:
        return -4.0
    if x < 680.0:
        return 12.0
    return 42.0


def _panel_open():
    for k in ("info_panel", "quiz_panel"):
        w = _STATE.get(k)
        try:
            if w is not None and w.show:
                return True
        except Exception:
            pass
    return False


def _panel_freeze(player):
    """Returns True while a panel is open (game frozen). Unfreezes when it closes."""
    if _panel_open():
        if not _STATE.get("panel_frozen"):
            _STATE["panel_frozen"] = True
            _STATE["freeze_pos"] = player.worldPosition.copy()
            try:
                player.suspendPhysics()
            except Exception:
                try:
                    player.suspendDynamics()
                except Exception:
                    pass
        try:
            player.worldPosition = _STATE["freeze_pos"]
            player.worldLinearVelocity = (0.0, 0.0, 0.0)
        except Exception:
            pass
        try:
            ch = bge.constraints.getCharacter(player)
            if ch is not None:
                ch.walkDirection = (0.0, 0.0, 0.0)
        except Exception:
            pass
        # no fall may be counted while frozen or right after
        _STATE["fall_cooldown_until"] = time.time() + 0.6
        return True
    if _STATE.get("panel_frozen"):
        _STATE["panel_frozen"] = False
        try:
            player.restorePhysics()
        except Exception:
            try:
                player.restoreDynamics()
            except Exception:
                pass
        try:
            player.worldLinearVelocity = (0.0, 0.0, 0.0)
        except Exception:
            pass
    return False


def _is_player_fallen(scene, player):
    pos_z = float(player.worldPosition.z)
    ref_z = float(player.get("checkpoint_z", _STATE.get("start_z", pos_z)))
    if pos_z < ref_z - FALL_DISTANCE:
        return True
    kz = scene.objects.get("kill zone") or scene.objects.get("kill_zone") or scene.objects.get("Kill_Zone")
    if kz is not None:
        try:
            if bool(player.collide(kz)[0]):
                return True
        except Exception:
            pass
        if pos_z <= float(kz.worldPosition.z) + 1.5:
            return True
    return False


# ---------------------------------------------------------------------------
# CAMERA POINTS OF VIEW  -  press TAB to cycle
# Gameplay stays on the same path (D = forward, A = back), only the view changes.
# Offsets are relative to the player: (x = along the path, y = sideways, z = up)
# ---------------------------------------------------------------------------
CAMERA_MODES = [
    # name,        camera offset,                      look-at offset,      lens (None = keep original)
    ("SIDE VIEW",   None,                               None,                None),
    ("BEHIND VIEW", (-24.0, 0.0, 10.0),                 (18.0, 0.0, 3.0),    30.0),
    ("ANGLED VIEW", (-30.0, -42.0, 24.0),               (10.0, 0.0, 2.0),    32.0),
    ("TOP VIEW",    (4.0, -12.0, 75.0),                 (6.0, 0.0, 0.0),     32.0),
    ("FRONT VIEW",  (26.0, -6.0, 8.0),                  (0.0, 0.0, 3.0),     30.0),
]
CAMERA_SMOOTH = 0.12          # 0..1, higher = camera follows faster
_CAM = {"mode": 0, "orig_ori": None, "orig_lens": None}


def _cycle_camera_mode():
    _CAM["mode"] = (_CAM["mode"] + 1) % len(CAMERA_MODES)
    try:
        _show_toast(CAMERA_MODES[_CAM["mode"]][0] + "  (TAB TO CHANGE)", 1.5)
    except Exception:
        pass


def _update_camera(scene, player, lane_y):
    cam = scene.objects.get("Camera") or scene.active_camera
    if cam is None:
        return
    if scene.active_camera is not cam:
        scene.active_camera = cam
    if _CAM["orig_ori"] is None:
        _CAM["orig_ori"] = cam.worldOrientation.copy()
        try:
            _CAM["orig_lens"] = float(cam.lens)
        except Exception:
            _CAM["orig_lens"] = None
    ppos = player.worldPosition
    name, off, look, lens = CAMERA_MODES[_CAM["mode"]]
    if off is None:                                   # original 2.5D side camera
        tx, ty, tz = float(ppos.x) + 12.0, lane_y - CAMERA_DISTANCE, float(ppos.z) + CAMERA_HEIGHT
        target_q = _CAM["orig_ori"].to_quaternion()
        lens = _CAM["orig_lens"]
        k = 0.15
    else:
        tx, ty, tz = float(ppos.x) + off[0], lane_y + off[1], float(ppos.z) + off[2]
        lx, ly, lz = float(ppos.x) + look[0], lane_y + look[1], float(ppos.z) + look[2]
        d = mathutils.Vector((lx - tx, ly - ty, lz - tz))
        if d.length < 1e-4:
            d = mathutils.Vector((1, 0, 0))
        target_q = d.to_track_quat("-Z", "Y")
        k = CAMERA_SMOOTH
    cp = cam.worldPosition
    cam.worldPosition = (cp.x + (tx - cp.x) * k, cp.y + (ty - cp.y) * k, cp.z + (tz - cp.z) * k)
    try:
        cur_q = cam.worldOrientation.to_quaternion()
        cam.worldOrientation = cur_q.slerp(target_q, k).to_matrix()
    except Exception as e:
        print("AstroHop camera rotate error:", e)
    if lens:
        try:
            cam.lens = cam.lens + (lens - cam.lens) * k
        except Exception:
            pass
    cam_tgt = scene.objects.get("Camera_Target")
    if cam_tgt is not None:
        cam_tgt.worldPosition = (tx, ty, tz)


# ---------------------------------------------------------------------------
# QUIZ / HUD EFFECTS
# ---------------------------------------------------------------------------
QUIZ_WARN_SECONDS = 3.0       # red frame + pulse when this many seconds are left
PLANET_BOB_HEIGHT = 1.6       # planet float up/down (units)
PLANET_BOB_SPEED = 2.0        # cycles per second * 2pi
QUIZ_PANEL_POS = [0.5, 0.47]
QUIZ_PANEL_SIZE = [0.64, 0.72]


def close_intro_panel():
    if not _STATE:
        return
    ip = _STATE.get("intro_panel")
    if ip is None or not ip.show:
        return
    ip.show = False
    try:
        ip.opacity = 0.0
        ip.bg_color = (0.0, 0.0, 0.0, 0.0)
        ip.border_color = (0.0, 0.0, 0.0, 0.0)
    except Exception:
        pass
    ib = _STATE.get("intro_btn")
    if ib is not None:
        _set_btn_show(ib, False)
    cv = _STATE.get("canvas")
    if cv is not None:
        try:
            cv.remove_widget(ip)
        except Exception:
            pass
    player = _get_player()
    if player is not None and not player.get("game_won", False):
        player["ui_lock"] = False
    play_music("game")
    set_music_paused(False)


def _shake_quiz():
    _STATE["shake_until"] = time.time() + 0.45


def _update_effects(scene, player, now):
    qp = _STATE.get("quiz_panel")
    red = _STATE.get("quiz_red")
    # 1) quiz: last 3 s -> red frame + pulse;  wrong bonus answer -> shake
    if qp is not None and qp.show:
        rem = _STATE.get("quiz_deadline", 0) - now
        answering = _STATE.get("active_quiz") is not None and not _STATE["quiz_continue"].show
        warn = answering and (rem <= QUIZ_WARN_SECONDS or _STATE.get("quiz_timeout_done"))
        shaking = now < _STATE.get("shake_until", 0)
        if red is not None:
            red.show = bool(warn or shaking)
        dx, k = 0.0, 1.0
        if shaking:
            dx = 0.012 * math.sin(now * 60.0)
        elif warn:
            k = 1.0 + 0.018 * math.sin(now * 14.0)          # in-out pulse
        try:
            qp.pos = [QUIZ_PANEL_POS[0] + dx, QUIZ_PANEL_POS[1]]
            qp.size = [QUIZ_PANEL_SIZE[0] * k, QUIZ_PANEL_SIZE[1] * k]
        except Exception:
            pass
        try:
            _STATE["quiz_timer"].font_color = UI_RED if warn else COL_WHITE
        except Exception:
            pass
    # 2) floating score popup (+10 / -5) under SCORE + POINT.mpeg sound on gain
    sc = int(player.get("score", 0))
    diff = sc - int(_STATE.get("score_last", 0))
    pop = _STATE.get("score_pop")
    if diff and pop is not None:
        pop.text = ("+" if diff > 0 else "") + str(diff) + " PTS"
        pop.font_color = UI_GREEN if diff > 0 else UI_RED
        _STATE["score_pop_until"] = now + 1.6
        if diff > 0:
            play_sfx("point")
    _STATE["score_last"] = sc
    if pop is not None:
        left = _STATE.get("score_pop_until", 0) - now
        if left > 0:
            t = 1.0 - left / 1.6
            pop.show = True
            pop.pos = [0.475, 0.834 - 0.016 * t]
            c = pop.font_color
            pop.font_color = (c[0], c[1], c[2], max(0.0, 1.0 - (t * t)))
        else:
            pop.show = False
    # 3) planets float up and down (visual only)
    if _STATE.get("planet_bob") is None:
        bob = []
        for o in scene.objects:
            n = o.name.lower()
            if o.parent is not None or "trigger" in n or "checkpoint" in n:
                continue
            if n.startswith("planet") or "planet_model" in n or ("placeholder" in n and "planet" in n):
                bob.append((o, float(o.worldPosition.z), len(bob) * 0.9))
        _STATE["planet_bob"] = bob
        print("AstroHop planet bob:", [b[0].name for b in bob])
    for o, z0, ph in _STATE["planet_bob"]:
        try:
            n_low = o.name.lower()
            if "beacon" not in n_low and "position" not in n_low:
                o.applyRotation((0.0, 0.0, 0.012), True)
            p = o.worldPosition.copy()
            p.z = z0 + PLANET_BOB_HEIGHT * math.sin(now * PLANET_BOB_SPEED + ph)
            o.worldPosition = p
        except Exception:
            pass


def update_game():
    if not _STATE:
        return
    scene = bge.logic.getCurrentScene()
    player = scene.objects.get("Player")
    if player is None:
        return

    if player.visible:
        player.setVisible(False, False)
    _sync_rounded()
    if os.environ.get("ASTROHOP_AUTO_TEST"):
        _run_auto_test()
    if os.environ.get("ASTROHOP_ALIEN_TEST"):
        _run_alien_test()
    if os.environ.get("ASTROHOP_APPENDIX_DIR"):
        import sys as _sys
        _sd = os.environ["ASTROHOP_APPENDIX_DIR"]
        if _sd not in _sys.path:
            _sys.path.insert(0, _sd)
        import capture_appendix_shots as _ap
        if _ap.on_scene_tick not in bge.logic.getCurrentScene().pre_draw:
            bge.logic.getCurrentScene().pre_draw.append(_ap.on_scene_tick)
    if os.environ.get("ASTROHOP_STORY_CAPTURE"):
        import sys as _sys
        _sd = os.environ.get("ASTROHOP_STORY_CAPTURE")
        if _sd and _sd not in _sys.path:
            _sys.path.insert(0, _sd)
        import capture_story_shots as _css
        _css._story_tick()
    # S = pause menu
    kb0 = bge.logic.keyboard.inputs
    if kb0[bge.events.SKEY].activated:   # S = pause / resume
        toggle_pause()
    elif _STATE.get("paused"):
        _pause_keys()                    # UP/DOWN/1-4 move, ENTER selects
    if _STATE.get("paused"):
        return

    # Freeze the world while the FACT panel or QUIZ panel is open:
    # player is held in place (no gravity, no falling), resumes automatically on close.
    _panel_freeze(player)

    # Keep player locked on the arena's 2.5D Y plane (lane_y), except in 3D CP2 Cliff & Final Mountain
    pos = player.worldPosition
    lane_y = float(player.get("lane_y", pos.y))
    bnds = _STATE.get("obs", {}).get("bounds", {})
    hill_x = float(bnds.get("hill_x", 1440.0))
    c2x = float(bnds.get("cp2_x", 380.0))
    in_3d = (pos.x >= hill_x) or ((c2x - 28.0) <= pos.x <= (c2x + 92.0))
    if not in_3d:
        if abs(pos.y - lane_y) > 0.001:
            player.worldPosition = (pos.x, lane_y, pos.z)
    elif not player.get("ui_lock", False):
        # Free 3D lateral movement (Up/Down arrows) across CP2 cliff & Final Mountain
        kb_y = bge.logic.keyboard.inputs
        if kb_y[bge.events.UPARROWKEY].active:
            player.worldPosition.y += 0.14
        elif kb_y[bge.events.DOWNARROWKEY].active:
            player.worldPosition.y -= 0.14

    # --- Fall detection (zone floor + kill zone) ---
    pos_x = float(player.worldPosition.x)
    pos_z = float(player.worldPosition.z)
    fell = _is_player_fallen(scene, player)
    now_f = time.time()
    if now_f < _STATE.get("fall_cooldown_until", 0.0):
        fell = False                      # grace period right after a respawn
    elif not _STATE.get("fall_armed", True) and not fell:
        _STATE["fall_armed"] = True       # back on a platform -> next fall counts again
    if fell:
        on_player_fell()

    # Camera follow & TAB 360 orbit handled natively via Player -> Camera_Pivot -> Camera + Camera_Follow Logic Nodes.

    now = time.time()
    rig_root = scene.objects.get("Astronaut_Rig_Root")
    arm = scene.objects.get("Astronaut_Armature")

    # Count jumps after a planet's facts were read -> quiz after JUMPS_BEFORE_QUIZ jumps
    if _STATE.get("quiz_wait_order", 0) and not player.get("ui_lock", False):
        kb = bge.logic.keyboard.inputs
        if _STATE["quiz_open_at"] == 0.0 and (kb[bge.events.WKEY].activated or kb[bge.events.UPARROWKEY].activated):
            _STATE["quiz_jumps"] += 1
            if _STATE["quiz_jumps"] >= JUMPS_BEFORE_QUIZ:
                _STATE["quiz_open_at"] = now + QUIZ_DELAY_AFTER_JUMPS
    if _STATE.get("quiz_open_at", 0.0) and now >= _STATE["quiz_open_at"]:
        order = _STATE["quiz_wait_order"]
        _STATE["quiz_open_at"] = 0.0
        _STATE["quiz_wait_order"] = 0
        _STATE["quiz_jumps"] = 0
        _open_quiz(order)

    _update_effects(scene, player, now)

    # Astronaut animation state machine (Idle/Walk/Run/Jump/Fall/Wave/Plant/Panting)
    _update_animation(player, scene, now)

    # Sync Score alias & HUD labels
    score = int(player.get("score", 0))
    player["Score"] = score
    lives = int(_STATE.get("lives", player.get("lives", MAX_LIVES)))
    player["lives"] = lives
    pdone = int(player.get("planets_done", 0))
    _STATE["lbl_score"].text = str(score)
    _STATE["lbl_planets"].text = f"PLANET {pdone} / 8"
    try:
        _STATE["prog_bar"].size = [max(0.001, 0.88 * pdone / 8.0), 0.10]
    except Exception:
        pass
    _hud_lives(lives)

    # Pre-game Mission Briefing Card: wait for ENTER or START MISSION click
    ip = _STATE.get("intro_panel")
    if ip is not None and ip.show:
        kb_i = bge.logic.keyboard.inputs
        if kb_i[bge.events.RETKEY].activated or kb_i[bge.events.PADENTER].activated:
            close_intro_panel()
        return

    # 15-second Planet Info Panel timer
    if _STATE["info_panel"].show:
        rem_f = max(0.0, _STATE["info_close_at"] - now)
        _STATE["info_timer"].text = f"{int(math.ceil(rem_f))}s"
        try:
            _STATE["info_bar"].size = [0.90 * (rem_f / INFO_DURATION), 0.018]
            t = rem_f / INFO_DURATION   # cyan -> light gold as time runs out
            _STATE["info_bar"].bg_color = (0.412 + (0.910 - 0.412) * (1 - t), 0.804 + (0.831 - 0.804) * (1 - t), 0.898 + (0.608 - 0.898) * (1 - t), 1.0)
        except Exception:
            pass
        kb = bge.logic.keyboard.inputs
        if kb[bge.events.RETKEY].activated or now >= _STATE["info_close_at"]:
            close_info_panel()

    if _STATE["toast_lbl"].show and now >= _STATE["toast_until"]:
        _STATE["toast_lbl"].show = False
        if _STATE.get("toast_box") is not None:
            _STATE["toast_box"].show = False

    # 10-second Quiz timer (-5 points if time runs out)
    if _STATE["quiz_panel"].show and _STATE["quiz_continue"].show:
        if not _STATE.get("quiz_auto_close_at"):
            _STATE["quiz_auto_close_at"] = now + 2.5
        elif now >= _STATE["quiz_auto_close_at"]:
            _STATE["quiz_auto_close_at"] = 0
            close_quiz_panel()
    else:
        _STATE["quiz_auto_close_at"] = 0
    if _STATE["quiz_panel"].show and _STATE.get("active_quiz") and not _STATE["quiz_continue"].show:
        rem_f = max(0.0, _STATE["quiz_deadline"] - now)
        rem = max(0, int(math.ceil(rem_f)))
        _STATE["quiz_timer"].text = f"{rem}s"
        try:
            _STATE["quiz_timer"].font_color = UI_RED if rem <= 3 else COL_WHITE
        except Exception:
            pass
        if rem > 0:
            # 1 tick/sec for 10..4s; 2 ticks/sec urgent double-beat for the last 3 seconds!
            tick_step = int(math.ceil(rem_f * 2.0)) if rem_f <= 3.0 else rem
            if tick_step != _STATE.get("quiz_last_tick_step"):
                _STATE["quiz_last_tick_step"] = tick_step
                _play_quiz_tick(urgent=(rem_f <= 3.0))
        if now >= _STATE["quiz_deadline"] and not _STATE.get("quiz_timeout_done"):
            _timeout_quiz()
    # Quiz keyboard shortcuts: A/B/C/D select, ENTER submits, ENTER again continues
    kbq = bge.logic.keyboard.inputs
    enter = kbq[bge.events.RETKEY].activated or kbq[bge.events.PADENTER].activated
    if _STATE["quiz_panel"].show and _STATE.get("active_quiz") is not None:
        if _STATE["quiz_continue"].show:
            if enter:
                close_quiz_panel()
        else:
            for idx, key in enumerate((bge.events.AKEY, bge.events.BKEY, bge.events.CKEY, bge.events.DKEY)):
                if kbq[key].activated and idx < len(_STATE["active_quiz"].get("options", [])):
                    _select_quiz_option(idx)
            if enter:
                _submit_quiz()
    elif _STATE["quiz_continue"].show and enter:
        close_quiz_panel()

    if _STATE["win_at"] > 0.0:
        cine_t0 = _STATE.get("win_cine_start", 0.0)
        if cine_t0 > 0.0:
            from mathutils import Vector
            elapsed = now - cine_t0
            cam = scene.objects.get("Camera_Victory") or scene.active_camera or scene.objects.get("Camera")
            if cam is not None:
                if scene.active_camera is not cam:
                    scene.active_camera = cam
                # Side (-90 deg, -Y) -> Front (0 deg, +X) -> Other Side (+90 deg, +Y) -> Front (0 deg, +X)
                # Wide distance (78..84) + target z+8.5 frames full astronaut, flag top, sparkles, and summit arena cleanly
                if elapsed < 1.3:
                    t_seg = elapsed / 1.3
                    ang = -math.pi * 0.5 + t_seg * (math.pi * 0.5)
                    dist, elev = 78.0, 20.0
                elif elapsed < 3.0:
                    t_seg = (elapsed - 1.3) / 1.7
                    ang = t_seg * (math.pi * 0.5)
                    dist, elev = 78.0 + 3.0 * t_seg, 20.0 + 2.0 * t_seg
                else:
                    t_seg = min(1.0, (elapsed - 3.0) / 1.8)
                    ang = (math.pi * 0.5) * (1.0 - t_seg)
                    dist, elev = 81.0 + 3.0 * t_seg, 22.0 + 2.0 * t_seg
                ppos = player.worldPosition
                cam_pos = Vector((
                    ppos.x + dist * math.cos(ang),
                    ppos.y + dist * math.sin(ang),
                    ppos.z + elev,
                ))
                cam.worldPosition = cam_pos
                target = Vector((ppos.x, ppos.y, ppos.z + 8.5))
                direction = target - cam_pos
                cam.worldOrientation = direction.to_track_quat("-Z", "Y").to_matrix()
            # Animate celebration sparkles spiraling around the astronaut
            ppos = player.worldPosition
            for k in range(1, 17):
                sp = scene.objects.get(f"Obs_CelebSpark_{k:02d}")
                if sp is not None:
                    sp.visible = True
                    sa = elapsed * 3.2 + k * (2.0 * math.pi / 16.0)
                    sr = 2.4 + 1.4 * math.sin(elapsed * 2.5 + k)
                    sz = ((elapsed * 3.0 + k * 0.4) % 6.0)
                    sp.worldPosition = (
                        ppos.x + sr * math.cos(sa),
                        ppos.y + sr * math.sin(sa),
                        ppos.z + 0.8 + sz,
                    )
            # After Flag_Plant (~1.5s): leave flag planted on summit, astronaut flies/hops up WITHOUT flag waving + cheering HORE!
            if elapsed >= 1.5:
                arm = scene.objects.get("Astronaut_Armature")
                flag_arm = scene.objects.get("Flag_Armature")
                if not _STATE.get("win_flag_detached"):
                    _STATE["win_flag_detached"] = True
                    if flag_arm is not None:
                        try:
                            fpos = flag_arm.worldPosition.copy()
                            flag_arm.removeParent()
                            flag_arm.worldPosition = fpos
                            from mathutils import Euler as _EU
                            flag_arm.worldOrientation = _EU((0.0, 0.0, 0.0), "XYZ").to_matrix()
                            _play(flag_arm, "Flag_Wave", loop=True, layer=1, priority=0)
                        except Exception as _fe:
                            print("AstroHop flag detach err:", _fe)
                    _play_opt_sfx("celebrate")
                    _show_toast("HORE! HORE! MISSION COMPLETED!", 4.2)
                if arm is not None and not _STATE.get("win_wave_started"):
                    _STATE["win_wave_started"] = True
                    _ANIM["wave"] = True
                    _play(arm, "Astronaut_Wave", loop=True)
                if now >= _STATE.get("win_next_hop", 0.0):
                    _STATE["win_next_hop"] = now + 0.55
                    try:
                        ch = bge.constraints.getCharacter(player)
                        if ch is not None and ch.onGround:
                            ch.jump()
                    except Exception:
                        pass
        if now >= _STATE["win_at"]:
            _STATE["win_at"] = 0.0
            scene.replace("Win")
    cam = scene.active_camera or scene.objects.get("Camera")
    if cam is not None and cam.name == "Camera":
        if "cam_orig_lpos" not in _STATE:
            _STATE["cam_orig_lpos"] = cam.localPosition.copy()
        if now < _STATE.get("cam_shake_until", 0.0):
            amp = float(_STATE.get("cam_shake_amp", 0.5))
            base_lp = _STATE["cam_orig_lpos"]
            cam.localPosition.x = base_lp.x + amp * (math.sin(now * 95.0) + 0.45 * math.cos(now * 143.0))
            cam.localPosition.z = base_lp.z + amp * 0.85 * (math.cos(now * 113.0) + 0.45 * math.sin(now * 167.0))
            _STATE["cam_shaking"] = True
        elif _STATE.get("cam_shaking"):
            cam.localPosition = _STATE["cam_orig_lpos"].copy()
            _STATE["cam_shaking"] = False
    elif now < _STATE.get("cam_shake_until", 0.0) and cam is not None:
        amp = float(_STATE.get("cam_shake_amp", 0.5))
        cam.worldPosition.x += amp * math.sin(now * 95.0)
        cam.worldPosition.z += amp * 0.8 * math.cos(now * 113.0)
    update_obstacles()


def _wrap(text, width=44):
    words, lines, cur = text.split(), [], ""
    for w in words:
        if len(cur) + len(w) + 1 > width:
            lines.append(cur); cur = w
        else:
            cur = (cur + " " + w).strip()
    if cur:
        lines.append(cur)
    return "\n".join(lines)


PLANET_TELEMETRY = {"1": ["1st Planet", "Terrestrial", "No Moons"], "2": ["2nd Planet", "Terrestrial", "No Moons"], "3": ["3rd Planet", "Terrestrial", "1 Moon"], "4": ["4th Planet", "Terrestrial", "2 Moons"], "5": ["5th Planet", "Gas Giant", "95 Moons"], "6": ["6th Planet", "Gas Giant", "146 Moons"], "7": ["7th Planet", "Ice Giant", "28 Moons"], "8": ["8th Planet", "Ice Giant", "16 Moons"]}


# ---------------------------------------------------------------------------
# ASTRONAUT ANIMATION CONTROLLER
#   D = Walk   Shift+D = Run   A = Walk backwards (speed -1, no turning)
#   W = Jump   (auto) Fall in the air
#   E = Wave (toggle)   F = Flag Plant   Q = Panting (toggle)
#   Flag_Wave loops on the flag all the time.
# Missing actions are skipped and listed once in the console.
# ---------------------------------------------------------------------------
ANIM_BLEND = 9            # crossfade frames (~0.15 s at 60 fps)
ANIM_FPS = 60.0
RUN_SPEED_MULT = 1.8      # run speed vs walk
WALK_SPEED = 0.15         # same value as the Player logic node
PANT_AFTER_RUN = 3.0      # seconds of panting after stopping a run
FALL_SPEED = -0.6         # vertical speed (units/frame) that counts as falling

_ANIM = {}


def _action_info(name):
    """(start, end, bone names) of an action, or None if it does not exist."""
    cache = _ANIM.setdefault("info", {})
    if name in cache:
        return cache[name]
    info = None
    act = bpy.data.actions.get(name)
    if act is not None:
        fs, fe = act.frame_range
        bones = set()
        try:
            for fc in act.fcurves:
                dp = fc.data_path
                if dp.startswith('pose.bones["'):
                    bones.add(dp.split('"')[1])
        except Exception:
            pass
        info = (float(fs), float(fe), bones)
    else:
        _ANIM.setdefault("missing", set()).add(name)
        print("AstroHop anim: action not found ->", name)
    cache[name] = info
    return info


def _arm_for(name, arm, flag):
    """Pick the armature an action belongs to (by its bone names)."""
    info = _action_info(name)
    if info is None:
        return None
    bones = info[2]
    for ob in (arm, flag):
        if ob is None:
            continue
        try:
            names = {ch.name for ch in ob.channels}
        except Exception:
            names = set()
        if bones and bones & names:
            return ob
    return flag if name.startswith("Flag") else arm


def _play(ob, name, loop=True, layer=0, speed=1.0, blend=ANIM_BLEND, priority=0):
    info = _action_info(name)
    if ob is None or info is None:
        return False
    fs, fe, _ = info
    if speed < 0:
        fs, fe = fe, fs
    mode = bge.logic.KX_ACTION_MODE_LOOP if loop else bge.logic.KX_ACTION_MODE_PLAY
    try:
        ob.playAction(name, fs, fe, layer=layer, priority=priority, blendin=blend,
                      play_mode=mode, speed=abs(speed))
    except TypeError:
        ob.playAction(name, fs, fe, layer=layer, play_mode=mode)
    return True


def _duration(name):
    info = _action_info(name)
    if info is None:
        return 0.0
    return abs(info[1] - info[0]) / ANIM_FPS


def _on_ground(player):
    try:
        ch = bge.constraints.getCharacter(player)
        if ch is not None:
            return bool(ch.onGround)
    except Exception:
        pass
    return abs(_ANIM.get("vz", 0.0)) < 0.02


def _set_walk(player, x):
    try:
        ch = bge.constraints.getCharacter(player)
        if ch is not None:
            ch.walkDirection = (x, 0.0, 0.0)
    except Exception:
        pass


def _update_animation(player, scene, now):
    arm = scene.objects.get("Astronaut_Armature")
    flag = scene.objects.get("Flag_Armature")
    if arm is None:
        return
    rig = scene.objects.get("Astronaut_Rig_Root")

    # vertical speed from position (works with Character physics too)
    z = float(player.worldPosition.z)
    _ANIM["vz"] = z - _ANIM.get("last_z", z)
    _ANIM["last_z"] = z

    kb = bge.logic.keyboard.inputs
    act = lambda k: kb[k].active
    hit = lambda k: kb[k].activated
    locked = bool(player.get("ui_lock", False)) or bool(player.get("game_won", False))

    d = act(bge.events.DKEY) or act(bge.events.RIGHTARROWKEY)
    a = act(bge.events.AKEY) or act(bge.events.LEFTARROWKEY)
    run_key = act(bge.events.SPACEKEY) or act(bge.events.LEFTSHIFTKEY) or act(bge.events.RIGHTSHIFTKEY)
    if run_key and not a and not d:
        d = True  # SPACE alone = Run forward (+X)
    if locked:
        d = a = run_key = False

    st = _ANIM.setdefault("state", "Idle")
    plant_until = _ANIM.get("plant_until", 0.0)
    jump_until = _ANIM.get("jump_until", 0.0)
    ground = _on_ground(player)
    if ground:
        _ANIM["last_ground"] = now
        if now - _ANIM.get("last_jump_sfx", 0.0) > 0.12:
            _ANIM["air_jumps"] = 0

    # ---- one-shot inputs ----
    if not locked:
        if hit(bge.events.FKEY) and now >= plant_until and ground:
            _ANIM["plant_until"] = now + max(_duration("Flag_Plant"), _duration("Flag_Plant_Prop"), 0.5)
            for nm in ("Flag_Plant", "Flag_Plant_Prop"):
                ob = _arm_for(nm, arm, flag)
                _play(ob, nm, loop=False, layer=1 if ob is flag else 0, priority=0)
            _ANIM["state"] = st = "Plant"
        if (hit(bge.events.WKEY) or hit(bge.events.UPARROWKEY)) and now >= plant_until:
            can_first_jump = ground or (now - _ANIM.get("last_ground", 0.0) < 0.12)
            air_jumps = int(_ANIM.get("air_jumps", 0))
            if can_first_jump and air_jumps == 0:
                _ANIM["air_jumps"] = 1
                _ANIM["last_jump_sfx"] = now
                play_sfx("jump")
                _ANIM["jump_until"] = now + max(_duration("Astronaut_Jump"), 0.3)
                jump_until = _ANIM["jump_until"]
            elif air_jumps < 2:
                _ANIM["air_jumps"] = air_jumps + 1
                _ANIM["last_jump_sfx"] = now
                play_sfx("jump")
                _ANIM["jump_until"] = now + max(_duration("Astronaut_Jump"), 0.3)
                jump_until = _ANIM["jump_until"]
        if hit(bge.events.EKEY):
            _ANIM["wave"] = not _ANIM.get("wave", False)
            _ANIM["pant"] = False
        if hit(bge.events.QKEY):
            _ANIM["pant"] = not _ANIM.get("pant", False)
            _ANIM["wave"] = False

    plant_until = _ANIM.get("plant_until", 0.0)

    # ---- movement speed controlled by Player Logic Nodes (only freeze while planting) ----
    if now < plant_until:
        _set_walk(player, 0.0)              # A / D / W ignored while planting
        d = a = run_key = False

    moving = (d or a) and not (d and a)
    if moving:
        _ANIM["wave"] = False
        _ANIM["pant"] = False

    # remember running -> panting after stop
    if moving and run_key:
        _ANIM["was_running"] = True
    elif _ANIM.get("was_running") and not moving:
        _ANIM["was_running"] = False
        _ANIM["pant_auto_until"] = now + PANT_AFTER_RUN

    # ---- choose state by priority ----
    near_planet_air = False
    if not ground and _STATE:
        px, pz = player.worldPosition.x, player.worldPosition.z
        visited = _STATE.get("visited", set())
        for order_i in range(1, 9):
            if order_i in visited:
                continue
            p_obj = scene.objects.get(f"Trigger_Planet_{order_i:02d}")
            if p_obj is not None:
                dx = p_obj.worldPosition.x - px
                dz = p_obj.worldPosition.z - pz
                if dx * dx + dz * dz < 72.0:  # within ~8.5 units while airborne
                    near_planet_air = True
                    break

    falling = (not ground) and _ANIM["vz"] < FALL_SPEED / 60.0 * 10 and now >= jump_until and now >= _ANIM.get("reach_until", 0.0) and not near_planet_air
    if now < _ANIM.get("reach_until", 0.0) or near_planet_air:
        want = "Reach"
    elif falling:
        want = "Fall"
    elif now < jump_until:
        want = "Jump"
    elif now < plant_until:
        want = "Plant"
    elif moving and run_key:
        want = "Run"
    elif moving:
        want = "Walk"
    elif _ANIM.get("wave"):
        want = "Wave"
    elif _ANIM.get("pant") or now < _ANIM.get("pant_auto_until", 0.0):
        want = "Panting"
    else:
        want = "Idle"

    # ---- Turn character body smoothly: +X right, -X left (back), -Y toward camera when Waving (except victory cinematic) ----
    if player.get("game_won", False):
        _ANIM["facing"] = 1
        yaw_target = 0.0
    elif want == "Wave":
        yaw_target = -math.pi * 0.5
    elif moving and d and not a:
        _ANIM["facing"] = 1
        yaw_target = 0.0
    elif moving and a and not d:
        _ANIM["facing"] = -1
        yaw_target = math.pi
    else:
        yaw_target = 0.0 if _ANIM.get("facing", 1) >= 0 else math.pi
    if rig is not None:
        cur_yaw = float(_ANIM.get("yaw", 0.0))
        diff = (yaw_target - cur_yaw + math.pi) % (2.0 * math.pi) - math.pi
        step = 0.28
        cur_yaw = yaw_target if abs(diff) <= step else (cur_yaw + (step if diff > 0 else -step))
        _ANIM["yaw"] = cur_yaw
        rig.localOrientation = Euler((0.0, 0.0, cur_yaw), "XYZ").to_matrix()

    if want != st or not _ANIM.get("started"):
        _ANIM["started"] = True
        _ANIM["state"] = want
        if want == "Reach":
            if not _play(arm, "Astronaut_Reach", loop=False, blend=3):
                _play(arm, "Astronaut_Jump", loop=False, blend=4)
        elif want == "Fall":
            if not _play(arm, "Astronaut_Fall", loop=True):
                _play(arm, "Astronaut_Jump", loop=False)
        elif want == "Jump":
            _play(arm, "Astronaut_Jump", loop=False, blend=4)
        elif want == "Plant":
            pass  # already started above
        elif want == "Run":
            if not _play(arm, "Astronaut_Run", loop=True, speed=1.35):
                _play(arm, "Astronaut_Walk", loop=True, speed=1.8)
        elif want == "Walk":
            _play(arm, "Astronaut_Walk", loop=True)
        elif want == "Wave":
            _play(arm, "Astronaut_Wave", loop=True)
        elif want == "Panting":
            _play(arm, "Astronaut_Panting", loop=True)
        else:
            _play(arm, "Astronaut_Idle", loop=True)

    # Flag_Wave always looping on the flag (layer 0), Plant uses layer 1 on top
    if flag is not None and not flag.isPlayingAction(0):
        _play(flag, "Flag_Wave", loop=True, layer=0)



def on_planet_touched(order):
    """Called when the astronaut reaches a planet: show facts for 15 seconds."""
    if not _STATE:
        return
    order = int(order)
    player = _get_player()
    if player is None or order in _STATE["visited"]:
        return
    _STATE["visited"].add(order)
    _ANIM["reach_until"] = time.time() + 0.55
    play_sfx("MencapaiPlaner")
    player["score"] = int(player.get("score", 0)) + 10
    player["Score"] = player["score"]
    player["planets_done"] = len(_STATE["visited"])
    player["ui_lock"] = True
    set_music_paused(True)
    try:
        ch = bge.constraints.getCharacter(player)
        if ch is not None:
            ch.walkDirection = (0.0, 0.0, 0.0)
    except Exception:
        pass

    scene = bge.logic.getCurrentScene()
    ring = scene.objects.get(f"Planet_Beacon_{order:02d}")
    if ring is not None:
        ring.visible = False

    # cancel any quiz still waiting from the previous planet
    if _STATE.get("quiz_wait_order"):
        _STATE["quiz_wait_order"] = 0
        _STATE["quiz_open_at"] = 0.0
        _STATE["quiz_jumps"] = 0

    pdata = _STATE["planets"].get(order, {"name_en": f"Planet {order}", "facts": []})
    name = pdata.get("name_en", pdata.get("name_id", "Planet"))
    _STATE["info_order"] = order
    _STATE["info_close_at"] = time.time() + INFO_DURATION
    _STATE["info_title"].text = name.upper()
    _STATE["info_nick"].text = pdata.get("nickname", f"PLANET {order} / 8")
    _STATE["info_bonus"].text = "+10 PTS"
    _STATE["info_timer"].text = f"{int(INFO_DURATION)}s"
    _STATE["info_body"].text = _wrap(" ".join(pdata.get("facts", [])), 44)
    tele = (pdata.get("order_label"), pdata.get("type"), pdata.get("moons"))
    if not all(tele):
        tele = tuple(PLANET_TELEMETRY.get(str(order), PLANET_TELEMETRY.get(order, ["-", "-", "-"])))
    for w, v in zip(_STATE.get("tele_vals", []), tele):
        w.text = v
    if _STATE.get("prog_pill") is not None:
        _STATE["prog_pill_num"].text = f"{order:02d} / 08"
        _STATE["prog_pill_name"].text = name.upper()
        _STATE["prog_pill"].show = True
    _STATE["info_note"].text = f"Panel closes automatically in {int(INFO_DURATION)} seconds"
    for o, im in _STATE.get("planet_imgs", {}).items():
        im.show = (o == order)
    _STATE["info_panel"].show = True
    set_music_paused(True)


def close_info_panel():
    if not _STATE or not _STATE["info_panel"].show:
        return
    _STATE["info_panel"].show = False
    if _STATE.get("prog_pill") is not None:
        _STATE["prog_pill"].show = False
    _STATE["info_close_at"] = 0.0
    order = _STATE.get("info_order", 0)
    _STATE["info_order"] = 0
    player = _get_player()
    if player is None:
        return
    if order in _STATE["quizzes"] and order not in _STATE["answered"]:
        if order >= 8:
            _open_quiz(order)            # last planet: quiz right away
            return
        _STATE["quiz_wait_order"] = order  # quiz surprises the player after 4 jumps (no warning toast)
        _STATE["quiz_jumps"] = 0
        _STATE["quiz_open_at"] = 0.0
    if not player.get("game_won", False):
        player["ui_lock"] = False
        set_music_paused(False)
        set_music_paused(False)


def on_quiz_triggered(after_planet_order):
    """Old level trigger boxes still call this - quizzes now open after 4 jumps instead."""
    return


def _open_quiz(order):
    if not _STATE:
        return
    order = int(order)
    player = _get_player()
    if player is None or order in _STATE["answered"] or _STATE["quiz_panel"].show:
        return
    q_list = _STATE["quizzes"].get(order)
    if not q_list:
        return
    _STATE["quiz_queue"] = sorted(q_list, key=lambda x: int(x.get("seq", 0)))
    _STATE["quiz_total_in_set"] = len(_STATE["quiz_queue"])
    _show_quiz_question()


def _show_quiz_question():
    player = _get_player()
    if player is None or not _STATE.get("quiz_queue"):
        return
    q = _STATE["quiz_queue"].pop(0)
    _STATE["active_quiz"] = q
    dur = float(q.get("duration", QUIZ_DURATION))
    _STATE["quiz_dur"] = dur
    _STATE["quiz_deadline"] = time.time() + dur
    _STATE["quiz_timeout_done"] = False
    n_all = _STATE.get("quiz_total_in_set", 1)
    n_now = n_all - len(_STATE["quiz_queue"])
    try:
        _STATE["quiz_count"].text = f"QUESTION {n_now} / {n_all}" + ("   -   BONUS QUESTION" if q.get("random") else "")
    except Exception:
        pass
    player["ui_lock"] = True
    set_music_paused(True)
    try:
        ch = bge.constraints.getCharacter(player)
        if ch is not None:
            ch.walkDirection = (0.0, 0.0, 0.0)
    except Exception:
        pass
    _STATE["quiz_title"].text = "BONUS QUESTION" if q.get("random") else f"{q['about_planet_name'].upper()} - PLANET QUIZ"
    _STATE["quiz_q"].text = _wrap(q["question"], 52)
    max_opt_len = max((len(o) for o in q.get("options", [])), default=0)
    opt_fs = 13 if max_opt_len > 30 else 15
    for i, btn in enumerate(_STATE["quiz_btns"]):
        opt = q["options"][i] if i < len(q["options"]) else ""
        btn.text = _wrap(opt, 32) if len(opt) > 34 else opt
        try:
            btn.font_size = opt_fs
        except Exception:
            pass
        _set_btn_show(btn, bool(opt))
        _set_btn_color(btn, (0.09, 0.11, 0.17, 0.95))
        if i < len(_STATE.get("quiz_badges", [])):
            _STATE["quiz_badges"][i].show = bool(opt)
            try:
                _STATE["quiz_badges"][i].letter.show = bool(opt)
            except Exception:
                pass
            _badge_style(i, False)
    _STATE["quiz_timer"].text = f"{int(dur)}s"
    try:
        _STATE["quiz_timer"].font_color = COL_WHITE
    except Exception:
        pass
    _STATE["quiz_last_tick_step"] = None
    _STATE["toast_lbl"].show = False
    if _STATE.get("toast_box") is not None:
        _STATE["toast_box"].show = False
    _STATE["quiz_result"].show = False
    _set_btn_show(_STATE["quiz_continue"], False)
    _STATE["quiz_selected"] = -1
    _set_submit_enabled(False)
    _set_btn_show(_STATE["quiz_submit"], True)
    _STATE["quiz_panel"].show = True


def _finish_quiz(choice_idx, timed_out=False):
    q = _STATE.get("active_quiz")
    player = _get_player()
    if q is None or player is None or _STATE["quiz_continue"].show:
        return
    if q.get("random"):
        ci_r = int(q["correct_index"])
        if timed_out:
            if not _STATE.get("quiz_timeout_done"):
                _STATE["quiz_timeout_done"] = True
                _STATE["quiz_timer"].text = "0s"
                _shake_quiz()
                _show_toast("TIME'S UP! PICK THE CORRECT ANSWER", 2.0)
            return
        if int(choice_idx) != ci_r:                 # wrong: shake + red, stay on question
            play_sfx("wrong")
            _set_btn_color(_STATE["quiz_btns"][int(choice_idx)], (0.45, 0.0, 0.04, 0.75))
            _shake_quiz()
            _STATE["quiz_selected"] = -1
            _set_submit_enabled(False)
            return
    if not _STATE.get("quiz_queue"):
        _STATE["answered"].add(int(q.get("about_planet_order", q["triggered_after_planet"])))
    _STATE["quiz_total_n"] = _STATE.get("quiz_total_n", 0) + 1
    ci = int(q["correct_index"])
    correct_txt = f"The correct answer is {'ABCD'[ci]}. {q['options'][ci]}."
    _set_btn_color(_STATE["quiz_btns"][ci], (0.06, 0.30, 0.36, 0.95))
    if not timed_out and int(choice_idx) == ci:
        player["score"] = int(player.get("score", 0)) + 5
        _STATE["quiz_correct_n"] = _STATE.get("quiz_correct_n", 0) + 1
        play_sfx("correct")
        _STATE["quiz_result"].bg_color = (0.0, 0.31, 0.36, 1.0)
        _STATE["quiz_result"].border_color = (0.41, 0.80, 0.90, 1.0)
        _STATE["quiz_feedback"].text = "CORRECT ANSWER!"
        _STATE["quiz_pts"].text = "+5 PTS"
        _STATE["quiz_correct"].text = "Great job, explorer!"
    else:
        player["score"] = int(player.get("score", 0)) - 5
        play_sfx("wrong")
        _STATE["quiz_result"].bg_color = (0.58, 0.0, 0.04, 1.0)
        _STATE["quiz_result"].border_color = (1.0, 0.33, 0.29, 1.0)
        _STATE["quiz_feedback"].text = "TIME'S UP!" if timed_out else "INCORRECT ANSWER!"
        _STATE["quiz_pts"].text = "-5 PTS"
        _STATE["quiz_correct"].text = correct_txt
        if not timed_out:
            _set_btn_color(_STATE["quiz_btns"][int(choice_idx)], (0.45, 0.0, 0.04, 0.75))
    player["Score"] = player["score"]
    _STATE["quiz_timer"].text = "0s" if timed_out else _STATE["quiz_timer"].text
    _STATE["quiz_result"].show = True
    _set_btn_show(_STATE["quiz_submit"], False)
    _set_btn_show(_STATE["quiz_continue"], True)


def _set_submit_enabled(on):
    b = _STATE.get("quiz_submit")
    if b is None:
        return
    if on:
        _set_btn_color(b, (0.969, 0.871, 0.624, 1.0)); b.font_color = UI_DARK_TEXT
    else:
        _set_btn_color(b, (0.09, 0.11, 0.17, 0.95)); b.font_color = (0.67, 0.71, 0.76, 1.0)


def _badge_style(k, selected):
    badges = _STATE.get("quiz_badges", [])
    if k >= len(badges):
        return
    b = badges[k]
    name = "pill_cyanfill_1.png" if selected else "pill_badge_1.png"
    try:
        b.texture = os.path.join(_base_dir(), "assets", "ui", "pills", name)
        b.letter.font_color = (0.04, 0.06, 0.13, 1.0) if selected else (0.36, 0.78, 0.91, 1.0)
    except Exception:
        pass


def _select_quiz_option(i):
    if _STATE.get("active_quiz") is None or _STATE["quiz_continue"].show:
        return
    _STATE["quiz_selected"] = int(i)
    for k, btn in enumerate(_STATE["quiz_btns"]):
        if k == i:
            _set_btn_color(btn, (0.10, 0.36, 0.48, 0.60))
        else:
            _set_btn_color(btn, (0.09, 0.11, 0.17, 0.95))
        _badge_style(k, k == i)
    _set_submit_enabled(True)


def _submit_quiz():
    if _STATE.get("quiz_selected", -1) < 0:
        return
    _finish_quiz(_STATE["quiz_selected"])


def _timeout_quiz():
    _finish_quiz(-1, timed_out=True)


def _answer_quiz(choice_idx):
    _finish_quiz(choice_idx)


def close_quiz_panel():
    if not _STATE:
        return
    q = _STATE.get("active_quiz")
    if _STATE.get("quiz_queue"):                  # more questions for this planet
        _STATE["quiz_auto_close_at"] = 0
        _show_quiz_question()
        return
    _STATE["quiz_panel"].show = False
    _STATE["active_quiz"] = None
    try:
        _STATE["quiz_red"].show = False
        _STATE["quiz_panel"].pos = [0.5, 0.47]
        _STATE["quiz_panel"].size = [0.78, 0.78]
    except Exception:
        pass
    player = _get_player()
    if player is None:
        return
    if _STATE.get("win_pending") or (q and int(q.get("about_planet_order", 0)) >= 8):
        _STATE["win_pending"] = False
        _STATE["summit_ready"] = True
        player["ui_lock"] = False
        _show_toast("CLIMB THE MOUNTAIN & PRESS [B] AT THE TOP!", 3.5)
        return
    if not player.get("game_won", False):
        player["ui_lock"] = False
        set_music_paused(False)
        set_music_paused(False)


def on_checkpoint_reached(cp_index):
    if not _STATE:
        return
    cp_index = int(cp_index)
    if cp_index in _STATE["checkpoints"]:
        return
    scene = bge.logic.getCurrentScene()
    player = scene.objects.get("Player")
    cp = scene.objects.get(f"Checkpoint_{cp_index:02d}")
    if player is None or cp is None:
        return
    _STATE["checkpoints"].add(cp_index)
    lane_y = float(player.get("lane_y", cp.worldPosition.y))
    player["checkpoint_x"] = float(cp.worldPosition.x)
    player["checkpoint_y"] = lane_y
    player["checkpoint_z"] = float(cp.worldPosition.z + 5.2)
    _show_toast(f"CHECKPOINT {cp_index} SAVED!", 2.5)


def _stop_momentum(player):
    try:
        player.worldLinearVelocity = (0.0, 0.0, 0.0)
    except Exception:
        pass
    try:
        ch = bge.constraints.getCharacter(player)
        if ch is not None:
            ch.walkDirection = (0.0, 0.0, 0.0)
    except Exception:
        pass


def on_player_fell():
    if not _STATE:
        return
    scene = bge.logic.getCurrentScene()
    player = scene.objects.get("Player")
    if player is None or player.get("game_won", False):
        return
    # Guard against stuck collision sensors on kill_zone firing after respawn
    if not _is_player_fallen(scene, player):
        return
    now = time.time()
    # Only ONE life per fall: ignore repeated calls (kill zone node + Python check,
    # or the player still overlapping the kill zone right after respawn)
    if now < _STATE.get("fall_cooldown_until", 0.0) or not _STATE.get("fall_armed", True):
        return
    _STATE["fall_cooldown_until"] = now + RESPAWN_GRACE
    _STATE["fall_armed"] = False

    play_sfx("fall")
    lives = int(_STATE.get("lives", MAX_LIVES)) - 1
    _STATE["lives"] = lives
    player["lives"] = lives
    _hud_lives(lives)

    if lives > 0:
        cx = float(player.get("checkpoint_x", -464.195))
        cy = float(player.get("checkpoint_y", player.get("lane_y", -19.432)))
        cz = float(player.get("checkpoint_z", 11.0))
        player.worldPosition = (cx, cy, cz + 2.0)
        _stop_momentum(player)
        _show_toast(f"FELL! LIVES LEFT: {lives}", 2.2)
    else:
        save_score_on_gameover()
        scene.replace("Game_Over")


def on_win_flag():
    if not _STATE:
        return
    # Wait until Neptune's facts and quiz are finished, then guide player up the Final Mountain
    if _STATE["info_panel"].show or _STATE["quiz_panel"].show or 8 not in _STATE["answered"]:
        _STATE["win_pending"] = True
        return
    if not _STATE.get("summit_ready"):
        _STATE["summit_ready"] = True
        _show_toast("CLIMB THE MOUNTAIN & PRESS [B] AT THE TOP!", 3.5)
        return


def _do_win():
    player = _get_player()
    if player is None or player.get("game_won", False):
        return
    player["game_won"] = True
    player["ui_lock"] = True
    set_music_paused(True)
    _STATE["info_panel"].show = False
    _STATE["quiz_panel"].show = False

    scene = bge.logic.getCurrentScene()
    cam_vic = scene.objects.get("Camera_Victory")
    if cam_vic is not None:
        scene.active_camera = cam_vic
    arm = scene.objects.get("Astronaut_Armature")
    rig = scene.objects.get("Astronaut_Rig_Root")
    _ANIM["facing"] = 1
    _ANIM["yaw"] = 0.0
    if rig is not None:
        rig.localOrientation = Euler((0.0, 0.0, 0.0), "XYZ").to_matrix()
    _ANIM["plant_until"] = time.time() + 1.5
    _ANIM["state"] = "Plant"
    if arm is not None:
        _play(arm, "Flag_Plant", loop=False, layer=0, priority=0)
    flag_arm = scene.objects.get("Flag_Armature")
    if flag_arm is not None:
        _play(flag_arm, "Flag_Plant_Prop", loop=False, layer=1, priority=0)

    if not _STATE.get("score_saved"):
        _STATE["score_saved"] = True
        save_score_entry(player.get("score", 0), True, player.get("planets_done", 0))

    _play_opt_sfx("celebrate")
    play_sfx("win")
    _show_toast("PLANTING MISSION FLAG...", 1.5)
    _STATE["win_cine_start"] = time.time()
    _STATE["win_wave_started"] = False
    _STATE["win_flag_detached"] = False
    _STATE["win_next_hop"] = time.time() + 1.55
    _STATE["win_at"] = time.time() + 5.8


def save_score_on_gameover():
    player = _get_player()
    if player is None:
        return
    if not _STATE.get("score_saved"):
        _STATE["score_saved"] = True
        save_score_entry(player.get("score", 0), False, player.get("planets_done", 0))


# ---------------------------------------------------------------------------
# End / Menu Screen UI Helpers (called by Menu_UI, Win_UI, GameOver_UI Logic Nodes)
# ---------------------------------------------------------------------------

def _build_screen_base(title_text, title_color, subtitle_text, primary_label, primary_scene):
    bge.render.showMouse(True)
    _clear_menu()
    canvas = Canvas()
    bg = RelativeLayout(
        pos=[0.5, 0.5], size=[1.0, 1.0],
        relative={"pos": True, "size": True},
        bg_color=COL_BG_NAVY, halign="center", valign="center"
    )
    canvas.add_widget(bg)

    card = RelativeLayout(
        pos=[0.5, 0.5], size=[0.66, 0.78],
        relative={"pos": True, "size": True},
        bg_color=COL_PANEL, border_width=3, border_color=title_color,
        halign="center", valign="center"
    )
    bg.add_widget(card)

    lbl_title = Label(
        pos=[0.5, 0.86], relative={"pos": True},
        text=title_text, font_color=title_color, font_size=40,
        halign="center", valign="center", shadow=True
    )
    lbl_sub = Label(
        pos=[0.5, 0.74], relative={"pos": True},
        text=subtitle_text, font_color=COL_WHITE, font_size=22,
        halign="center", valign="center", shadow=True
    )
    lbl_hist = Label(
        pos=[0.5, 0.46], relative={"pos": True},
        text=get_history_summary(), font_color=COL_WHITE, font_size=18, line_height=1.45,
        halign="center", valign="center", shadow=True
    )

    btn_primary = LabelButton(
        pos=[0.35, 0.16], size=[0.26, 0.11],
        relative={"pos": True, "size": True},
        bg_color=COL_GREEN, hover_color=COL_GREEN_HOVER,
        border_width=2, border_color=COL_WHITE,
        text=primary_label, text_pos=[0.5, 0.5],
        font_size=20, font_color=COL_WHITE,
        halign="center", valign="center",
        on_press=lambda _w: bge.logic.getCurrentScene().replace(primary_scene)
    )

    secondary_label = "EXIT" if primary_scene == "Game" and title_text == "ASTROHOP" else "MAIN MENU"
    def _on_secondary(_w):
        if secondary_label == "EXIT":
            bge.logic.endGame()
        else:
            bge.logic.getCurrentScene().replace("Menu")

    btn_secondary = LabelButton(
        pos=[0.65, 0.16], size=[0.26, 0.11],
        relative={"pos": True, "size": True},
        bg_color=COL_BTN, hover_color=COL_BTN_HOVER,
        border_width=2, border_color=COL_WHITE,
        text=secondary_label, text_pos=[0.5, 0.5],
        font_size=20, font_color=COL_WHITE,
        halign="center", valign="center",
        on_press=_on_secondary
    )

    for w in (lbl_title, lbl_sub, lbl_hist, btn_primary, btn_secondary):
        card.add_widget(w)
    _STATE["screen_canvas"] = canvas


# ---------------------------------------------------------------------------
# Welcome Screen (01) + Main Menu (02) — background photo assets/ui/bg_welcome.png
# ---------------------------------------------------------------------------
COL_GOLD = (0.80, 0.65, 0.38, 1.0)
COL_GOLD_HOVER = (0.92, 0.77, 0.48, 1.0)
COL_CYAN = (0.35, 0.80, 0.95, 1.0)
COL_DARK = (0.03, 0.05, 0.12, 0.88)
COL_ROW = (0.08, 0.11, 0.20, 0.92)
COL_ROW_HOVER = (0.16, 0.20, 0.32, 0.95)
COL_ROW_ACTIVE = (0.30, 0.24, 0.10, 0.95)


# ---- Design tokens from "AstroHop - Game UI" (glass cards, gold & cyan) ----
UI_CARD = (0.086, 0.122, 0.239, 0.80)      # rgba(32,44,84,.72)->(12,18,42,.84)
UI_CARD_BORDER = (1.0, 1.0, 1.0, 0.13)
UI_ROW = (1.0, 1.0, 1.0, 0.06)
UI_ROW_BORDER = (1.0, 1.0, 1.0, 0.11)
UI_ROW_HOVER = (1.0, 1.0, 1.0, 0.12)
UI_ACTIVE = (0.86, 0.73, 0.47, 0.24)       # gold glass (NEW EXPEDITION)
UI_GOLD = (0.788, 0.643, 0.361, 1.0)       # #C9A45C
UI_GOLD_LIGHT = (0.969, 0.871, 0.624, 1.0) # #F7DE9F
UI_GOLD_TEXT = (0.957, 0.835, 0.553, 1.0)  # #F4D58D
UI_TITLE = (0.984, 0.906, 0.682, 1.0)      # #FBE7AE
UI_CYAN = (0.361, 0.784, 0.910, 1.0)       # #5CC8E8
UI_TEXT = (1.000, 1.000, 1.000, 1.0)       # pure white
UI_SOFT = (0.880, 0.900, 0.950, 1.0)       # crisp light
UI_MUTED = (0.760, 0.800, 0.880, 1.0)      # soft white
UI_GREEN = (0.239, 0.890, 0.655, 1.0)      # #3DE3A7
UI_RED = (1.0, 0.42, 0.42, 1.0)
UI_DARK_TEXT = (0.000, 0.000, 0.000, 1.0)  # pure black
UI_TEAL_SEL = (0.10, 0.36, 0.48, 0.55)


def _glass(parent, x, y, w, h, border=UI_CARD_BORDER, bg=UI_CARD, show=True, bw=1):
    c = RelativeLayout(pos=[x, y], size=[w, h], relative={"pos": True, "size": True},
                       bg_color=bg, border_width=bw, border_color=border,
                       halign="center", valign="center", show=show)
    parent.add_widget(c)
    return c


def _pill(parent, x, y, w, h, text, cb, primary=True, size=15):
    if primary:
        return _button(parent, x, y, w, h, text, cb, bg=UI_GOLD_LIGHT, hover=(1.0, 0.93, 0.74, 1.0),
                       fcol=UI_DARK_TEXT, size=size)
    return _button(parent, x, y, w, h, text, cb, bg=(1, 1, 1, 0.05), hover=UI_ROW_HOVER, fcol=UI_TEXT, size=size)


def _bg_image(parent):
    path = os.path.join(_base_dir(), "assets", "ui", "bg_welcome.png")
    if not os.path.isfile(path):
        print("AstroHop: bg_welcome.png not found at", path)
        return
    try:
        img = Image(
            pos=[0.5, 0.5],
            size=[1.0, 1.0],
            relative={"pos": True, "size": True},
            texture=path,
            halign="center",
            valign="center",
            use_aspect_ratio=False,
        )
        parent.add_widget(img)
    except Exception as e:
        print("AstroHop: could not load background image:", e)


def _label(parent, x, y, text, color=COL_WHITE, size=18, align="left"):
    w = Label(pos=[x, y], relative={"pos": True}, text=text, font_color=color,
              font_size=size, halign=align, valign="center", shadow=True)
    parent.add_widget(w)
    return w


def _button(parent, x, y, w, h, text, on_press, bg=COL_GOLD, hover=COL_GOLD_HOVER,
            fcol=(0.05, 0.06, 0.10, 1.0), size=18, align="center"):
    btn = LabelButton(pos=[x, y], size=[w, h], relative={"pos": True, "size": True},
                      bg_color=bg, hover_color=hover, border_width=1,
                      border_color=(1, 1, 1, 0.15), text=text,
                      text_pos=[0.5 if align == "center" else 0.06, 0.5],
                      font_size=size, font_color=fcol,
                      halign="center", valign="center", halign_text=align,
                      on_press=on_press)
    parent.add_widget(btn)
    _SCREEN_BTNS.append((btn, on_press))      # keyboard navigation on menu screens
    def _hover_sel(_w=None, b=btn):
        for k, (bb, _c) in enumerate(_MENU_NAV["btns"]):
            if bb is b and k != _MENU_NAV["sel"]:
                _MENU_NAV["sel"] = k
                _menu_nav_paint()
    btn._astro_sel = _hover_sel
    btn.on_enter = _hover_sel
    return btn


def _clear_menu():
    old = _STATE.get("screen_canvas")
    if old is not None:
        try:
            old.show = False
        except Exception:
            pass
        try:
            old.unregister()
        except Exception:
            try:
                old.remove()
            except Exception:
                pass
        try:
            old.clear()
        except Exception:
            pass
        _STATE["screen_canvas"] = None


def _new_screen():
    _MENU_NAV["btns"] = []
    del _SCREEN_BTNS[:]
    try:
        sc = bge.logic.getCurrentScene()
        if _menu_nav_tick not in sc.pre_draw:
            sc.pre_draw.append(_menu_nav_tick)
    except Exception as e:
        print("AstroHop nav hook error:", e)
    bge.render.showMouse(True)
    _clear_menu()
    canvas = Canvas()
    root = RelativeLayout(pos=[0.5, 0.5], size=[1.0, 1.0],
                          relative={"pos": True, "size": True},
                          bg_color=COL_BG_NAVY, halign="center", valign="center")
    canvas.add_widget(root)
    _bg_image(root)
    _STATE["screen_canvas"] = canvas
    return root


def show_welcome_screen():
    bge.render.showMouse(True)
    sc = bge.logic.getCurrentScene()
    sp = sc.objects.get("Story_Video_Plane")
    if sp is not None:
        sp.visible = False
    root = _new_screen()
    _MENU_NAV["back_cb"] = None
    _label(root, 0.065, 0.575, "ASTROHOP", UI_TITLE, 78)
    root.add_widget(RelativeLayout(pos=[0.10, 0.492], size=[0.07, 0.0045],
                                   relative={"pos": True, "size": True},
                                   bg_color=UI_GOLD, halign="center", valign="center"))
    _label(root, 0.065, 0.435, "Explore the Solar System from Mercury to Neptune.", UI_TEXT, 21)
    _label(root, 0.065, 0.390, "Master every planetary quiz and plant the mission flag.", UI_SOFT, 17)
    go_story = lambda _w: play_story_video_in_blender(show_main_menu)
    btn = _button(root, 0.16, 0.285, 0.19, 0.074, "START EXPLORING", go_story, size=16)
    _label(root, 0.065, 0.06, "Press ENTER or click START EXPLORING", UI_SOFT, 13)
    _menu_nav_start([(btn, go_story)], 0)


def _show_history_popup(root):
    _label(root, 0.62, 0.30, get_history_summary(), COL_WHITE, 15)


# ---------------------------------------------------------------------------
# MAIN MENU keyboard navigation: only the SELECTED row is highlighted (gold).
# UP/LEFT = prev, DOWN/RIGHT = next, ENTER = open, ESC = back.
# ---------------------------------------------------------------------------
_MENU_NAV = {"btns": [], "sel": 0, "scene": None, "back_cb": None}
_SCREEN_BTNS = []
MENU_SEL_COLOR = (0.969, 0.871, 0.624, 1.0)   # bright gold pill
MENU_ROW_COLOR = (1.0, 1.0, 1.0, 0.06)        # normal pill


def _menu_nav_paint():
    for k, (b, _cb) in enumerate(_MENU_NAV["btns"]):
        on = k == _MENU_NAV["sel"]
        normal = getattr(b, "_astro_pill_img", None)
        gold = getattr(b, "_astro_gold_img", None)
        if normal is None:
            pair = _BTN_GOLD.get(id(b))
            if pair:
                normal, gold = pair
        try:
            b.bg_color = (0, 0, 0, 0)          # never a square fill
            b.hover_color = (0, 0, 0, 0)
            b.click_color = (0, 0, 0, 0)
            b.border_width = 0
            b.border_color = (0, 0, 0, 0)
        except Exception:
            pass
        if normal is not None and gold is not None:
            gold.show = on                      # gold oval pill only on the selected one
            normal.show = not on
        else:
            _set_btn_color(b, MENU_SEL_COLOR if on else MENU_ROW_COLOR)
        fcol = UI_DARK_TEXT if on else UI_TEXT
        try:
            b.font_color = fcol
        except Exception:
            pass
        try:
            if hasattr(b, "label") and b.label is not None:
                b.label.font_color = fcol
        except Exception:
            pass
        rlbl = getattr(b, "_astro_right_lbl", None)
        if rlbl is not None:
            try:
                rlbl.font_color = UI_DARK_TEXT if on else UI_SOFT
            except Exception:
                pass


def _menu_nav_tick(*_a):
    import time as _t
    now = _t.time()
    if now - _MENU_NAV.get("last", 0) < 0.008:
        return
    _MENU_NAV["last"] = now
    _menu_nav_body()


def _menu_nav_body():
    if not _MENU_NAV.get("alive"):
        _MENU_NAV["alive"] = True
        print("AstroHop menu nav: running")
    btns = _MENU_NAV["btns"]
    if not btns and _SCREEN_BTNS:              # other screens: adopt their buttons
        _MENU_NAV["btns"] = list(_SCREEN_BTNS)
        _MENU_NAV["sel"] = 0
        _menu_nav_paint()
        btns = _MENU_NAV["btns"]
    if not btns:
        return
    try:
        kb = bge.logic.keyboard.inputs
        ev = bge.events
        held = _MENU_NAV.setdefault("held", set())
        def _pressed(key):
            inp = kb[key]
            down = bool(inp.active or inp.activated)
            was = key in held
            if down:
                held.add(key)
            else:
                held.discard(key)
            return bool(inp.activated or (down and not was))

        if _pressed(ev.ESCKEY) and callable(_MENU_NAV.get("back_cb")):
            cb_back = _MENU_NAV["back_cb"]
            _MENU_NAV["btns"] = []
            play_sfx("clickbuttom")
            cb_back()
            return
        sel = _MENU_NAV["sel"]
        up_hit = any(_pressed(k) for k in (ev.UPARROWKEY, ev.WKEY, ev.PAGEUPKEY, ev.LEFTARROWKEY))
        dn_hit = any(_pressed(k) for k in (ev.DOWNARROWKEY, ev.SKEY, ev.PAGEDOWNKEY, ev.RIGHTARROWKEY))
        if up_hit:
            sel = (sel - 1) % len(btns)
        if dn_hit:
            sel = (sel + 1) % len(btns)
        if sel != _MENU_NAV["sel"]:
            _MENU_NAV["sel"] = sel
            _menu_nav_paint()
            try:
                play_sfx("clickbuttom")
            except Exception:
                pass
        if _pressed(ev.RETKEY) or _pressed(ev.PADENTER):
            b, cb = btns[sel]
            _MENU_NAV["btns"] = []
            try:
                play_sfx("clickbuttom")
            except Exception:
                pass
            cb(b)
    except Exception as e:
        print("AstroHop menu nav error:", e)


def _menu_nav_start(nav, sel=0):
    _MENU_NAV["btns"] = list(nav)
    _MENU_NAV["sel"] = sel
    _menu_nav_paint()
    try:
        sc = bge.logic.getCurrentScene()
        if _menu_nav_tick not in sc.pre_draw:
            sc.pre_draw.append(_menu_nav_tick)
    except Exception as e:
        print("AstroHop menu nav hook error:", e)


def show_main_menu():
    bge.render.showMouse(True)
    root = _new_screen()                     # keeps the original background photo completely visible behind buttons
    _MENU_NAV["back_cb"] = show_welcome_screen
    _label(root, 0.05, 0.855, "ASTROHOP", UI_TITLE, 70)
    _label(root, 0.052, 0.775, "MAIN MENU", UI_CYAN, 13)

    data = load_history()
    has_save = bool(data.get("history"))
    hs = data.get("high_score")
    status_lbl = _label(root, 0.05, 0.088, "", UI_GOLD_TEXT, 13)

    # TODO: replace placeholder notice once dedicated audio/keybind settings screen is added
    def _on_settings(_w):
        status_lbl.text = "Settings menu coming soon. Audio and controls are active in-game."

    rows = [
        ("CONTINUE EXPEDITION", "" if has_save else "", lambda _w: bge.logic.getCurrentScene().replace("Game"), False),
        ("NEW EXPEDITION", ">", lambda _w: show_mission_briefing(), False),
        ("GAME HISTORY", f"HIGH SCORE: {hs if hs is not None else '-'}", lambda _w: show_game_history(), False),
        ("HOW TO PLAY", ">", lambda _w: show_how_to_play(), False),
        ("SETTINGS", "COMING SOON", _on_settings, False),
        ("STORY", ">", lambda _w: play_story_video_in_blender(show_main_menu), False),
    ]
    y = 0.63
    nav = []
    for text, right, cb, active in rows:
        btn = _button(root, 0.245, y, 0.400, 0.082, "  " + text, cb,
                      bg=UI_ROW, hover=UI_ROW_HOVER,
                      fcol=UI_TEXT, size=21, align="left")
        nav.append((btn, cb))
        if right:
            btn._astro_right_lbl = _label(root, 0.430, y, right, UI_SOFT, 20 if right == ">" else 13, "right")
        y -= 0.095
    _label(root, 0.05, 0.045, "UP / DOWN / PgUp / PgDn to move   |   ENTER to select", UI_SOFT, 13)
    _menu_nav_start(nav, 0)          # top button (CONTINUE EXPEDITION) selected first in gold


_STORY_PLAYER = {"active": False, "tex": None, "vid": None, "snd_h": None, "on_done": None, "end_t": 0.0}


def play_story_video_in_blender(on_done=None):
    """Play story/ASTROHOP_STORY_VIDEO.mp4 directly inside UPBGE on Story_Video_Plane, then call on_done()."""
    vid_path = os.path.join(_base_dir(), "story", "ASTROHOP_STORY_VIDEO.mp4")
    sc = bge.logic.getCurrentScene()
    plane = sc.objects.get("Story_Video_Plane")
    if not os.path.isfile(vid_path) or plane is None:
        show_story_screen()
        return

    _MENU_NAV["btns"] = []
    del _SCREEN_BTNS[:]
    _clear_menu()
    bge.render.showMouse(True)
    set_music_paused(True)

    # Minimal transparent overlay with SKIP STORY button
    canvas = Canvas()
    overlay = RelativeLayout(pos=[0.5, 0.5], size=[1.0, 1.0],
                             relative={"pos": True, "size": True},
                             bg_color=(0, 0, 0, 0), halign="center", valign="center")
    canvas.add_widget(overlay)
    _STATE["screen_canvas"] = canvas

    def _finish(_w=None):
        if not _STORY_PLAYER.get("active"):
            return
        _STORY_PLAYER["active"] = False
        try:
            if _story_tick in sc.pre_draw:
                sc.pre_draw.remove(_story_tick)
        except Exception:
            pass
        if _STORY_PLAYER.get("snd_h") is not None:
            try:
                _STORY_PLAYER["snd_h"].stop()
            except Exception:
                pass
            _STORY_PLAYER["snd_h"] = None
        if _STORY_PLAYER.get("vid") is not None:
            try:
                _STORY_PLAYER["vid"].stop()
            except Exception:
                pass
        _STORY_PLAYER["vid"] = None
        _STORY_PLAYER["tex"] = None
        try:
            plane.visible = False
        except Exception:
            pass
        set_music_paused(False)
        cb = _STORY_PLAYER.get("on_done") or show_main_menu
        _STORY_PLAYER["on_done"] = None
        cb()

    skip_btn = _pill(overlay, 0.885, 0.075, 0.17, 0.062, "SKIP STORY >", _finish, primary=True, size=14)
    _label(overlay, 0.04, 0.055, "Press ENTER, SPACE, or ESC to skip story", UI_SOFT, 12)

    # Bind VideoFFmpeg onto Story_Video_Plane + play video audio via aud
    try:
        mat_id = bge.texture.materialID(plane, "IMbg_welcome.png")
    except Exception:
        mat_id = 0
    try:
        tex = bge.texture.Texture(plane, mat_id)
        vid = bge.texture.VideoFFmpeg(vid_path)
        vid.repeat = 0
        vid.play()
        tex.source = vid
        plane.visible = True
        _STORY_PLAYER["tex"] = tex
        _STORY_PLAYER["vid"] = vid
    except Exception as e:
        print("AstroHop VideoFFmpeg err:", e)
        _STORY_PLAYER["active"] = True
        _STORY_PLAYER["on_done"] = on_done or show_main_menu
        _finish()
        return

    if _aud is not None:
        try:
            gd = bge.logic.globalDict
            dev = gd.get("_music_device") or _aud.Device()
            gd["_music_device"] = dev
            snd = _aud.Sound(vid_path)
            h = dev.play(snd)
            h.volume = 1.0
            _STORY_PLAYER["snd_h"] = h
        except Exception as e:
            print("AstroHop video audio err:", e)

    _STORY_PLAYER["active"] = True
    _STORY_PLAYER["on_done"] = on_done or show_main_menu
    _STORY_PLAYER["end_t"] = time.time() + 56.0
    _STORY_PLAYER["skip_at"] = time.time() + 0.45

    def _story_tick(*_a):
        if not _STORY_PLAYER.get("active"):
            return
        try:
            _STORY_PLAYER["tex"].refresh(True)
        except Exception:
            pass
        now = time.time()
        kb = bge.logic.keyboard.inputs
        ev = bge.events
        if now >= _STORY_PLAYER.get("skip_at", 0.0):
            if kb[ev.ESCKEY].activated or kb[ev.RETKEY].activated or kb[ev.SPACEKEY].activated:
                _finish()
                return
        v = _STORY_PLAYER.get("vid")
        stopped = False
        try:
            if v is not None and v.status == bge.texture.SOURCE_STOPPED and now >= _STORY_PLAYER.get("skip_at", 0.0) + 1.0:
                stopped = True
        except Exception:
            pass
        if stopped or now >= _STORY_PLAYER.get("end_t", 0.0):
            _finish()

    if _story_tick not in sc.pre_draw:
        sc.pre_draw.append(_story_tick)


def show_story_screen(slide_idx=0):
    bge.render.showMouse(True)
    root = _new_screen()
    _MENU_NAV["back_cb"] = show_main_menu
    root.add_widget(RelativeLayout(pos=[0.5, 0.5], size=[1.0, 1.0], relative={"pos": True, "size": True},
                                   bg_color=(0.015, 0.022, 0.055, 0.58), halign="center", valign="center"))

    chapters = (
        (
            "CHAPTER 1 / 4  //  YEAR 2145",
            "SOLAR SYSTEM EXPEDITION",
            "In the year 2145, humanity looked beyond the stars, ready to mark its greatest milestone across all eight planets of the Solar System.",
            "Year 2145 Solar System Expedition.png",
        ),
        (
            "CHAPTER 2 / 4  //  THE MISSION",
            "ONE ASTRONAUT. ONE MISSION FLAG.",
            "One brave astronaut is chosen for the mission, carrying the AstroHop flag and a planetary scanner to unlock the secrets of every world.",
            "AstroHop_ One Mission Flag.png",
        ),
        (
            "CHAPTER 3 / 4  //  THE CHALLENGE",
            "EXPLORE. LEARN. SURVIVE.",
            "Across floating platforms, falling spikes, and giant rolling asteroids, the astronaut must study each planet and pass every quiz to move forward.",
            "ea0f0975-d7ab-4cc5-8aaf-5e14f96999da.png",
        ),
        (
            "CHAPTER 4 / 4  //  FINAL SUMMIT",
            "ASTROHOP - EXPLORE THE SOLAR SYSTEM",
            "Reach Neptune, climb the final cosmic summit, plant the AstroHop flag, and complete the expedition!",
            "e544a203-c056-4846-8efa-6ddadc989300.png",
        ),
    )
    idx = int(slide_idx) % len(chapters)
    kicker, title, body, img_name = chapters[idx]

    _label(root, 0.05, 0.925, kicker, UI_CYAN, 13)
    _label(root, 0.05, 0.858, title, UI_TITLE, 42)

    card = _glass(root, 0.50, 0.495, 0.90, 0.58,
                  border=(0.36, 0.78, 0.91, 0.38), bg=(0.045, 0.068, 0.145, 0.94))
    img_path = os.path.join(_base_dir(), "story", img_name)
    if os.path.isfile(img_path):
        try:
            card.add_widget(Image(
                pos=[0.32, 0.50], size=[0.56, 0.86], relative={"pos": True, "size": True},
                texture=img_path, halign="center", valign="center", use_aspect_ratio=True,
            ))
        except Exception as e:
            print("AstroHop story image err:", e)
    _label(card, 0.63, 0.78, "MISSION STORY", UI_GOLD_TEXT, 14)
    _label(card, 0.63, 0.56, _wrap(body, 34), UI_TEXT, 16)
    status_lbl = _label(card, 0.63, 0.24, "", UI_GREEN, 13)

    def _play_video(_w):
        vid_path = os.path.join(_base_dir(), "story", "ASTROHOP_STORY_VIDEO.mp4")
        if os.path.isfile(vid_path):
            set_music_paused(True)
            try:
                os.startfile(vid_path)
                status_lbl.text = "Playing ASTROHOP_STORY_VIDEO.mp4..."
            except Exception as e:
                status_lbl.text = f"Could not open video: {e}"
        else:
            status_lbl.text = "Story video file not found in story/ folder."

    cb_vid = _play_video
    cb_next = lambda _w, n=(idx + 1) % len(chapters): show_story_screen(n)
    cb_play = lambda _w: bge.logic.getCurrentScene().replace("Game")
    cb_back = lambda _w: show_main_menu()

    b_vid = _pill(root, 0.145, 0.125, 0.19, 0.068, "PLAY STORY VIDEO", cb_vid, primary=True, size=14)
    b_next = _pill(root, 0.355, 0.125, 0.19, 0.068, "NEXT CHAPTER >", cb_next, primary=False, size=14)
    b_go = _pill(root, 0.565, 0.125, 0.19, 0.068, "START EXPEDITION", cb_play, primary=False, size=14)
    b_back = _pill(root, 0.875, 0.905, 0.14, 0.060, "< MAIN MENU", cb_back, primary=False, size=13)
    _label(root, 0.05, 0.045, "UP / DOWN / PgUp / PgDn to switch   |   ENTER to select   |   ESC for Main Menu", UI_SOFT, 13)
    _menu_nav_start([(b_vid, cb_vid), (b_next, cb_next), (b_go, cb_play), (b_back, cb_back)], 0)


def _side_image(parent, filename, x, y, w, h):
    path = os.path.join(_base_dir(), "assets", "ui", filename)
    if not os.path.isfile(path):
        return False
    try:
        img = Image(
            pos=[x, y],
            size=[w, h],
            relative={"pos": True, "size": True},
            texture=path,
            halign="center",
            valign="center",
            use_aspect_ratio=False,
        )
        parent.add_widget(img)
        return True
    except Exception as e:
        print("AstroHop: could not load side image:", filename, e)
        return False


def show_mission_briefing():
    bge.render.showMouse(True)
    root = _new_screen()
    _MENU_NAV["back_cb"] = show_main_menu
    root.add_widget(RelativeLayout(pos=[0.5, 0.5], size=[1.0, 1.0], relative={"pos": True, "size": True},
                                   bg_color=(0.015, 0.022, 0.055, 0.52), halign="center", valign="center"))
    _label(root, 0.05, 0.925, "MISSION BRIEFING", UI_CYAN, 13)
    _label(root, 0.05, 0.855, "READY FOR LAUNCH", UI_TITLE, 52)
    _label(root, 0.05, 0.775, "Leap across orbital platforms, touch all 8 planets to unlock 15-second science cards,", UI_TEXT, 16)
    _label(root, 0.05, 0.740, "and answer surprise 10-second quizzes on your way to plant the flag on Neptune.", UI_SOFT, 15)

    specs = (
        ("5 \u2605", "STARTING LIVES", (0.98, 0.72, 0.22, 1.0)),
        ("+10 PTS", "PER PLANET", UI_GREEN),
        ("+5 / -5", "QUIZ SCORE", UI_CYAN),
        ("120 PTS", "MAX SCORE", UI_TITLE),
    )
    for k, (val, head, col) in enumerate(specs):
        c = _glass(root, 0.108 + k * 0.126, 0.625, 0.116, 0.094,
                   border=(0.36, 0.78, 0.91, 0.30), bg=(0.055, 0.082, 0.165, 0.94))
        _label(c, 0.50, 0.64, val, col, 22, "center")
        _label(c, 0.50, 0.24, head, UI_SOFT, 10, "center")

    cb_go = lambda _w: bge.logic.getCurrentScene().replace("Game")
    cb_back = lambda _w: show_main_menu()
    btn_go = _pill(root, 0.145, 0.495, 0.19, 0.070, "START EXPEDITION", cb_go, primary=True, size=15)
    btn_back = _pill(root, 0.318, 0.495, 0.125, 0.070, "< MAIN MENU", cb_back, primary=False, size=14)
    _menu_nav_start([(btn_go, cb_go), (btn_back, cb_back)], 0)

    # Grand Solar System Orbital Route Showcase (tall card with large aspect-true planets)
    rw, rh = 0.90, 0.39
    route = _glass(root, 0.50, 0.225, rw, rh,
                   border=(0.36, 0.78, 0.91, 0.38), bg=(0.048, 0.072, 0.152, 0.96))
    _label(route, 0.03, 0.90, "SOLAR SYSTEM EXPEDITION ROUTE", UI_CYAN, 13)
    _label(route, 0.97, 0.90, "CHECKPOINTS: 02 VENUS  |  04 MARS  |  06 SATURN   |   FINAL FLAG: 08 NEPTUNE", UI_GOLD_TEXT, 11, "right")
    route.add_widget(RelativeLayout(pos=[0.50, 0.53], size=[0.86, 0.007], relative={"pos": True, "size": True},
                                    bg_color=(0.85, 0.69, 0.38, 0.48), halign="center", valign="center"))

    planets = (
        ("MERCURY", 0.118, "01"),
        ("VENUS",   0.138, "02  CP 1"),
        ("EARTH",   0.148, "03"),
        ("MARS",    0.128, "04  CP 2"),
        ("JUPITER", 0.200, "05"),
        ("SATURN",  0.194, "06  CP 3"),
        ("URANUS",  0.152, "07"),
        ("NEPTUNE", 0.152, "08  FLAG"),
    )
    for k, (nm, s, tag) in enumerate(planets):
        x = 0.072 + k * (0.856 / 7.0)
        ip = os.path.join(_base_dir(), "imgFactsPlanet", PLANET_IMG_FILES.get(nm, nm + ".png"))
        if os.path.isfile(ip):
            try:
                # Planet PNGs are 2800x1575 (16:9); iw*rw == ih*rh keeps spheres 100% round
                route.add_widget(Image(pos=[x, 0.54], size=[s / rw, s / rh],
                                       relative={"pos": True, "size": True}, texture=ip,
                                       halign="center", valign="center"))
            except Exception as e:
                print("AstroHop: route image error", nm, e)
        is_ms = ("CP" in tag) or ("FLAG" in tag)
        _label(route, x, 0.185, tag, UI_GOLD_LIGHT if is_ms else UI_CYAN, 11, "center")
        _label(route, x, 0.085, nm, UI_TEXT, 13, "center")

def show_game_history():
    """Personal mission record screen (no leaderboard)."""
    bge.render.showMouse(True)
    G = (0.78, 0.63, 0.36, 1.0); LG = (0.91, 0.83, 0.61, 1.0); CY = (0.41, 0.80, 0.90, 1.0)
    CARD = (0.09, 0.11, 0.17, 0.97); ROW = (0.07, 0.10, 0.17, 0.97); DIM = (0.67, 0.71, 0.76, 1.0)
    RED = (1.0, 0.33, 0.29, 1.0); GREEN = (0.11, 0.62, 0.46, 1.0)
    data = load_history()
    hist = list(data.get("history", []))
    best = max(hist, key=lambda e: e.get("score", 0)) if hist else None
    last = hist[-1] if hist else None

    root = _new_screen()
    root.add_widget(RelativeLayout(pos=[0.5, 0.5], size=[1.0, 1.0], relative={"pos": True, "size": True},
                                   bg_color=(0.04, 0.06, 0.13, 0.88), halign="center", valign="center"))
    # title banner
    banner = RelativeLayout(pos=[0.5, 0.90], size=[0.42, 0.09], relative={"pos": True, "size": True},
                            bg_color=G, border_width=3, border_color=LG, halign="center", valign="center")
    root.add_widget(banner)
    _label(banner, 0.5, 0.5, "MISSION RECORDS & HISTORY", (0.10, 0.07, 0.02, 1.0), 26, "center")
    _label(root, 0.5, 0.825, "YOUR PERSONAL EXPEDITION TRACK RECORD", CY, 13, "center")
    _button(root, 0.09, 0.90, 0.12, 0.06, "< MAIN MENU", lambda _w: show_main_menu(),
            bg=(0.09, 0.11, 0.17, 1.0), hover=(0.17, 0.19, 0.25, 1.0), fcol=COL_WHITE, size=14)

    def info(e):
        if not e:
            return "No sessions played yet."
        qt = e.get("quiz_total", 0)
        quiz = f"Quiz {e.get('quiz_correct', 0)}/{qt} Correct" if qt else "Quiz -"
        return f"Session #{e['game_number']:02d}  -  {e.get('planets_done', 0)}/8 Planets  -  {quiz}"

    # two big summary cards
    for x, badge, e, col, head in ((0.29, "BEST RECORD", best, G, "MY HIGHEST SCORE"),
                                   (0.71, "LATEST SESSION", last, CY, "MY LATEST SCORE")):
        c = RelativeLayout(pos=[x, 0.66], size=[0.38, 0.22], relative={"pos": True, "size": True},
                           bg_color=CARD, border_width=3, border_color=col, halign="center", valign="center")
        root.add_widget(c)
        pill = RelativeLayout(pos=[0.80, 0.82], size=[0.32, 0.17], relative={"pos": True, "size": True},
                              bg_color=col, halign="center", valign="center")
        c.add_widget(pill)
        _label(pill, 0.5, 0.5, badge, (0.06, 0.06, 0.10, 1.0), 12, "center")
        icon = RelativeLayout(pos=[0.13, 0.50], size=[0.16, 0.42], relative={"pos": True, "size": True},
                              bg_color=(0.25, 0.18, 0.02, 1.0) if col == G else (0.0, 0.21, 0.25, 1.0),
                              border_width=2, border_color=col, halign="center", valign="center")
        c.add_widget(icon)
        _label(icon, 0.5, 0.5, "*" if col == G else ">", col, 30, "center")
        _label(c, 0.27, 0.80, head, DIM, 13)
        _label(c, 0.27, 0.50, f"{e['score']} PTS" if e else "- PTS", LG if col == G else COL_WHITE, 40)
        _label(c, 0.27, 0.18, info(e), DIM, 12)

    # session list (latest first, up to 4)
    _label(root, 0.10, 0.50, "SESSION HISTORY", G, 18)
    _label(root, 0.90, 0.50, f"{len(hist)} SESSIONS PLAYED", DIM, 12, "right")
    detail = _label(root, 0.5, 0.06, "", CY, 13, "center")
    rows = list(reversed(hist))[:4]
    if not rows:
        _label(root, 0.5, 0.33, "No missions yet. Start your first expedition!", DIM, 18, "center")
    y = 0.43
    for e in rows:
        is_best = best is not None and e is best
        r = RelativeLayout(pos=[0.5, y], size=[0.80, 0.075], relative={"pos": True, "size": True},
                           bg_color=(0.16, 0.12, 0.04, 0.97) if is_best else ROW, border_width=2,
                           border_color=G if is_best else (1, 1, 1, 0.12), halign="center", valign="center")
        root.add_widget(r)
        date = e.get("timestamp", "")[:10]
        _label(r, 0.03, 0.62, ("* " if is_best else "") + f"SESSION #{e['game_number']:02d}", LG if is_best else COL_WHITE, 15)
        _label(r, 0.03, 0.27, date, DIM, 11)
        _label(r, 0.26, 0.62, "PLANETS", DIM, 11)
        _label(r, 0.26, 0.27, f"{e.get('planets_done', 0)} / 8", CY, 14)
        qt = e.get("quiz_total", 0)
        _label(r, 0.39, 0.62, "QUIZ", DIM, 11)
        _label(r, 0.39, 0.27, f"{e.get('quiz_correct', 0)} / {qt} CORRECT" if qt else "-", COL_WHITE, 14)
        won = e.get("won")
        st = RelativeLayout(pos=[0.60, 0.5], size=[0.15, 0.50], relative={"pos": True, "size": True},
                            bg_color=(0.0, 0.31, 0.36, 1.0) if won else (0.45, 0.0, 0.04, 1.0),
                            border_width=1, border_color=GREEN if won else RED, halign="center", valign="center")
        r.add_widget(st)
        _label(st, 0.5, 0.5, "COMPLETED" if won else "MISSION STOPPED", COL_WHITE, 11, "center")
        _label(r, 0.80, 0.5, f"{e['score']} PTS", LG, 18, "right")
        txt = (f"Session #{e['game_number']:02d} - {date} - Score {e['score']} pts - "
               f"{e.get('planets_done', 0)}/8 planets - " + ("Mission completed!" if won else "Mission stopped."))
        _button(r, 0.92, 0.5, 0.13, 0.62, "VIEW DETAILS", lambda _w, t=txt: setattr(detail, "text", t),
                bg=(0.09, 0.11, 0.17, 1.0), hover=(0.17, 0.19, 0.25, 1.0), fcol=CY, size=11)
        y -= 0.09


def show_how_to_play():
    bge.render.showMouse(True)
    root = _new_screen()
    _MENU_NAV["back_cb"] = show_main_menu
    CARD_BG = (0.050, 0.075, 0.155, 0.96)
    BORDER_CYAN = (0.36, 0.78, 0.91, 0.34)
    BORDER_GOLD = (0.85, 0.70, 0.40, 0.42)
    KEY_BG = (0.025, 0.040, 0.095, 0.98)

    root.add_widget(RelativeLayout(pos=[0.5, 0.5], size=[1.0, 1.0], relative={"pos": True, "size": True},
                                   bg_color=(0.024, 0.038, 0.092, 0.86), halign="center", valign="center"))

    _label(root, 0.05, 0.915, "HOW TO PLAY", UI_TITLE, 46)
    _label(root, 0.05, 0.852, "Flight controls, 360 camera orbit, scoring rules, and expedition flow", UI_SOFT, 15)

    cb_play = lambda _w: bge.logic.getCurrentScene().replace("Game")
    cb_menu = lambda _w: show_main_menu()

    # Asymmetric middle section: wide 2-column Flight & Action Deck (left) + Scoring & 5-Star Lives card (right)
    deck = _glass(root, 0.34, 0.545, 0.58, 0.46, border=BORDER_CYAN, bg=CARD_BG)
    _label(deck, 0.04, 0.90, "MOVEMENT & CAMERA", UI_CYAN, 12)
    _label(deck, 0.04, 0.81, "PLATFORMING CONTROLS", UI_TITLE, 18)

    _label(deck, 0.53, 0.90, "ACTIONS & SYSTEM", UI_CYAN, 12)
    _label(deck, 0.53, 0.81, "ASTRONAUT COMMANDS", UI_TITLE, 18)

    deck.add_widget(RelativeLayout(pos=[0.50, 0.43], size=[0.0025, 0.68],
                                   relative={"pos": True, "size": True},
                                   bg_color=(1.0, 1.0, 1.0, 0.10), halign="center", valign="center"))

    left_rows = (
        ("D", "Walk forward"),
        ("A", "Turn & walk back"),
        ("SPACE", "Hold to run"),
        ("W", "Jump across platforms"),
        ("TAB", "Orbit camera 360 deg"),
    )
    right_rows = (
        ("E", "Face camera & wave"),
        ("F", "Plant mission flag"),
        ("Q", "Catch breath (toggle)"),
        ("S", "Pause / resume"),
        ("ENTER", "Confirm / close card"),
    )

    for col_idx, (rows_col, x_key, x_txt, k_col) in enumerate((
        (left_rows,  0.105, 0.185, UI_GOLD_LIGHT),
        (right_rows, 0.595, 0.675, UI_CYAN),
    )):
        y0 = 0.67
        for key, desc in rows_col:
            kc = RelativeLayout(pos=[x_key, y0], size=[0.125, 0.098], relative={"pos": True, "size": True},
                                bg_color=KEY_BG, border_width=1, border_color=k_col,
                                halign="center", valign="center")
            deck.add_widget(kc)
            _label(kc, 0.5, 0.5, key, k_col, 12, "center")
            _label(deck, x_txt, y0, desc, UI_TEXT, 14)
            y0 -= 0.138

    # Right focused card: Scoring & 5-Star Lives (fits inside x=0.65..0.95, zero right clipping)
    sc = _glass(root, 0.80, 0.545, 0.30, 0.46, border=BORDER_GOLD, bg=CARD_BG)
    _label(sc, 0.07, 0.90, "RULES & REWARDS", UI_CYAN, 12)
    _label(sc, 0.07, 0.81, "SCORING & LIVES", UI_TITLE, 18)

    stars_bar = RelativeLayout(pos=[0.50, 0.675], size=[0.86, 0.105], relative={"pos": True, "size": True},
                               bg_color=KEY_BG, border_width=1, border_color=BORDER_GOLD,
                               halign="center", valign="center")
    sc.add_widget(stars_bar)
    _label(stars_bar, 0.08, 0.50, "\u2605 \u2605 \u2605 \u2605 \u2605", (0.98, 0.72, 0.22, 1.0), 16)
    _label(stars_bar, 0.92, 0.50, "5 LIVES", UI_GOLD_LIGHT, 13, "right")

    score_rows = (
        ("Discover a planet", "+10 PTS", UI_GREEN),
        ("Correct quiz answer", "+5 PTS", UI_CYAN),
        ("Wrong or time's up", "-5 PTS", UI_RED),
        ("Fall off platform", "-1 \u2605", UI_GOLD_LIGHT),
        ("Maximum score", "120 PTS", UI_TITLE),
    )
    for k, (t, v, col) in enumerate(score_rows):
        yy = 0.535 - k * 0.108
        _label(sc, 0.07, yy, t, UI_TEXT, 13)
        _label(sc, 0.93, yy, v, col, 13, "right")

    # Bottom horizontal Expedition Sequence strip (x=0.05..0.95)
    seq = _glass(root, 0.50, 0.195, 0.90, 0.17, border=BORDER_CYAN, bg=CARD_BG)
    _label(seq, 0.03, 0.83, "EXPEDITION SEQUENCE", UI_TITLE, 14)
    _label(seq, 0.97, 0.83, "CHECKPOINTS SAVED AFTER PLANETS 2, 4, 6", UI_CYAN, 12, "right")

    steps = (
        ("01  Touch a Planet", "Read its 15s science card (+10 pts)"),
        ("02  Keep Platforming", "Jump across the orbital gaps"),
        ("03  10s Surprise Quiz", "Answer fast after 4 jumps (+5 pts)"),
        ("04  Reach Neptune", "Plant the mission flag to win"),
    )
    for k, (t, d) in enumerate(steps):
        x = 0.03 + k * 0.242
        _label(seq, x, 0.48, t, UI_GOLD_LIGHT, 14)
        _label(seq, x, 0.20, d, UI_SOFT, 12)

    _label(root, 0.05, 0.055, "Arrow Keys to switch button   |   ENTER to confirm   |   ESC for Main Menu", UI_SOFT, 13)
    btn_play = _pill(root, 0.86, 0.055, 0.18, 0.064, "START EXPEDITION", cb_play, primary=True, size=14)
    btn_menu = _pill(root, 0.885, 0.895, 0.13, 0.062, "< MAIN MENU", cb_menu, primary=False, size=13)
    _menu_nav_start([(btn_play, cb_play), (btn_menu, cb_menu)], 0)

def _show_toast_safe(msg):
    print("AstroHop:", msg)


def init_menu_ui():
    if os.environ.get("ASTROHOP_APPENDIX_DIR"):
        try:
            import sys as _sys
            _sd = os.environ["ASTROHOP_APPENDIX_DIR"]
            if _sd not in _sys.path:
                _sys.path.insert(0, _sd)
            import capture_appendix_shots as _ap
            sc = bge.logic.getCurrentScene()
            if _ap.on_scene_tick not in sc.pre_draw:
                sc.pre_draw.append(_ap.on_scene_tick)
        except Exception as e:
            print("Appendix hook err:", e)
    if os.environ.get("ASTROHOP_STORY_CAPTURE") or os.environ.get("ASTROHOP_ALIEN_TEST"):
        bge.logic.getCurrentScene().replace("Game")
        return
    play_music("menu")
    show_welcome_screen()
    if os.environ.get("ASTROHOP_TEST_STORY"):
        play_story_video_in_blender(show_main_menu)
        sc = bge.logic.getCurrentScene()
        _cnt = {"n": 0}
        def _snap(*_a):
            _cnt["n"] += 1
            if _cnt["n"] == 45:
                bge.render.makeScreenshot(os.environ["ASTROHOP_TEST_STORY"])
                pl = sc.objects.get("Story_Video_Plane")
                v = _STORY_PLAYER.get("vid")
                with open(os.environ["ASTROHOP_TEST_STORY"] + ".txt", "w") as fp:
                    fp.write(f"PLANE_VIS={pl.visible if pl else None} VID_STATUS={v.status if v else None} ACTIVE={_STORY_PLAYER.get('active')}\n")
        sc.pre_draw.append(_snap)


def _end_screen_build(music_kind, badge_txt, badge_bg, badge_border, kicker_col, title_txt,
                      sub_txt, stat3_head, stat3_val, stat3_col, primary_lbl, last_s, planets, extra_badge=""):
    if os.environ.get("ASTROHOP_APPENDIX_DIR"):
        try:
            import sys as _sys
            _sd = os.environ["ASTROHOP_APPENDIX_DIR"]
            if _sd not in _sys.path:
                _sys.path.insert(0, _sd)
            import capture_appendix_shots as _ap
            sc = bge.logic.getCurrentScene()
            if _ap.on_scene_tick not in sc.pre_draw:
                sc.pre_draw.append(_ap.on_scene_tick)
        except Exception:
            pass
    play_music(music_kind)
    bge.render.showMouse(True)
    root = _new_screen()
    _MENU_NAV["back_cb"] = lambda: bge.logic.getCurrentScene().replace("Menu")
    root.add_widget(RelativeLayout(pos=[0.5, 0.5], size=[1.0, 1.0], relative={"pos": True, "size": True},
                                   bg_color=(0.015, 0.022, 0.055, 0.48), halign="center", valign="center"))

    card = _glass(root, 0.30, 0.50, 0.44, 0.76, border=badge_border, bg=(0.085, 0.120, 0.245, 0.97), bw=2)
    icon = _glass(card, 0.50, 0.855, 0.135, 0.14, border=badge_border, bg=badge_bg, bw=2)
    _label(icon, 0.50, 0.50, badge_txt, UI_TEXT if music_kind == "gameover" else UI_DARK_TEXT, 34, "center")
    _label(card, 0.50, 0.725, "EXPEDITION SESSION REPORT", kicker_col, 12, "center")
    _label(card, 0.50, 0.635, title_txt, UI_TITLE if music_kind == "win" else UI_TEXT, 44, "center")
    _label(card, 0.50, 0.525, sub_txt, UI_SOFT, 16, "center")

    stats = _glass(card, 0.50, 0.355, 0.86, 0.155, border=(1.0, 0.78, 0.28, 0.65), bg=(0.055, 0.082, 0.180, 0.96), bw=2)
    for x, head, val, col in (
        (0.18, "FINAL SCORE", f"{last_s} PTS", UI_GOLD_LIGHT),
        (0.50, "PLANETS", f"{planets} / 8", UI_CYAN),
        (0.82, stat3_head, stat3_val, stat3_col),
    ):
        _label(stats, x, 0.70, head, UI_MUTED, 10, "center")
        _label(stats, x, 0.32, val, col, 20, "center")

    if extra_badge:
        b = _glass(card, 0.50, 0.240, 0.38, 0.058, border=UI_GOLD, bg=(0.79, 0.64, 0.36, 0.20))
        _label(b, 0.50, 0.50, extra_badge, UI_GOLD_LIGHT, 12, "center")

    def _go_game(_w):
        _clear_menu()
        bge.logic.getCurrentScene().replace("Game")
    cb_go = _go_game
    cb_menu = lambda _w: bge.logic.getCurrentScene().replace("Menu")
    btn_go = _pill(card, 0.32, 0.115, 0.38, 0.105, primary_lbl, cb_go, primary=True, size=20)
    btn_menu = _pill(card, 0.72, 0.115, 0.32, 0.105, "MAIN MENU", cb_menu, primary=False, size=19)
    _menu_nav_start([(btn_go, cb_go), (btn_menu, cb_menu)], 0)


def init_win_ui():
    gd = bge.logic.globalDict
    last_s = gd.get("last_score", 0)
    hs = gd.get("high_score", last_s)
    planets = gd.get("last_planets", 8)
    new_record = last_s >= (hs or 0)
    _end_screen_build(
        "win", "\u2605", UI_GOLD_LIGHT, (0.79, 0.64, 0.36, 0.65), UI_GREEN,
        "MISSION COMPLETE", "The AstroHop flag now stands on Neptune.\nGreat job, astronaut!",
        "BEST SCORE", f"{hs} PTS", UI_GREEN, "PLAY AGAIN", last_s, planets,
        "NEW PERSONAL RECORD!" if new_record else "",
    )


def init_gameover_ui():
    last_s = bge.logic.globalDict.get("last_score", 0)
    planets = bge.logic.globalDict.get("last_planets", 0)
    _end_screen_build(
        "gameover", "!", (0.85, 0.20, 0.13, 1.0), (1.0, 0.39, 0.31, 0.65), (1.0, 0.54, 0.48, 1.0),
        "MISSION FAILED", "Your expedition has stopped.\nDon't give up, astronaut!",
        "RESULT", "STOPPED", (1.0, 0.48, 0.42, 1.0), "TRY AGAIN", last_s, planets,
    )


def _play_opt_sfx(name):
    """Play an optional obstacle SFX only if the file exists in assets/audio/."""
    proj_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    audio_dir = os.path.join(proj_root, "assets", "audio")
    aliases = [name]
    if name == "challenge_clear":
        aliases.append("challange_clear")
    for cand in aliases:
        for prefix in ("sfx_", ""):
            for ext in (".ogg", ".mp3", ".wav", ".flac", ".mpeg"):
                if os.path.isfile(os.path.join(audio_dir, f"{prefix}{cand}{ext}")):
                    play_sfx(cand)
                    return


def update_obstacles():
    """Per-frame obstacle logic called by Game_Logic Run_Obstacles_Py Logic Node."""
    if not _STATE or _STATE.get("paused"):
        return
    intro = _STATE.get("intro_panel")
    if intro is not None and getattr(intro, "show", False):
        return
    info_p = _STATE.get("info_panel")
    quiz_p = _STATE.get("quiz_panel")
    if (info_p is not None and getattr(info_p, "show", False)) or (quiz_p is not None and getattr(quiz_p, "show", False)):
        return
    player = _get_player()
    if player is None:
        return
    scene = bge.logic.getCurrentScene()
    now = time.time()
    obs = _STATE.setdefault("obs", {})
    if now - obs.get("last_t", 0.0) < 0.002:
        return
    dt = min(0.05, max(0.001, now - obs.get("last_t", now)))
    obs["last_t"] = now

    # Unlock temporary hit stagger once timer expires (only if no UI panel is open)
    if obs.get("hit_locked") and now < obs.get("unlock_at", 0.0):
        player.worldPosition.x += obs.get("drag_vx", -10.0) * dt
        player.worldPosition.y += obs.get("drag_vy", 0.0) * dt
        arm_p = scene.objects.get("Astronaut_Armature")
        rig_p = scene.objects.get("Astronaut_Rig_Root")
        if arm_p is not None:
            _play(arm_p, "Astronaut_Fall", loop=True, layer=0, blend=2)
        if rig_p is not None and obs.get("tumble"):
            rig_p.applyRotation((0.0, -9.0 * dt, 0.0), False)
        return
    if obs.get("hit_locked") and now >= obs.get("unlock_at", 0.0):
        obs["hit_locked"] = False
        obs["tumble"] = False
        obs["drag_vy"] = 0.0
        rig_p = scene.objects.get("Astronaut_Rig_Root")
        if rig_p is not None:
            from mathutils import Euler as _Eu
            rig_p.localOrientation = _Eu((0.0, 0.0, float(_ANIM.get("yaw", 0.0))), "XYZ").to_matrix()
        info_open = _STATE.get("info_panel") and _STATE["info_panel"].show
        quiz_open = _STATE.get("quiz_panel") and _STATE["quiz_panel"].show
        if not info_open and not quiz_open and not player.get("game_won", False):
            player["ui_lock"] = False

    px = player.worldPosition.x
    pz = player.worldPosition.z

    bounds = obs.get("bounds")
    if bounds is None:
        d1 = scene.objects.get("Obs_CP1_Deck")
        d2 = scene.objects.get("Obs_CP2_Plat_1")
        cp3 = scene.objects.get("Checkpoint_03") or scene.objects.get("Pijakan_Besar_04")
        sm = scene.objects.get("Obs_SummitPedestal") or scene.objects.get("Obs_FinalSummit")
        hp1 = scene.objects.get("Obs_HillPlat_01")
        bounds = {
            "cp1_x": d1.worldPosition.x if d1 else -296.0,
            "cp1_z": d1.worldPosition.z if d1 else 9.25,
            "cp2_x": d2.worldPosition.x if d2 else 302.0,
            "cp2_z": d2.worldPosition.z if d2 else 56.62,
            "cp3_x": cp3.worldPosition.x if cp3 else 682.0,
            "cp3_z": cp3.worldPosition.z if cp3 else 71.30,
            "hill_x": (hp1.worldPosition.x - 6.0) if hp1 else 1445.0,
            "sm_x": sm.worldPosition.x if sm else 1524.0,
            "sm_z": sm.worldPosition.z if sm else 127.0,
        }
        obs["bounds"] = bounds

    c1x, c1z = bounds["cp1_x"], bounds["cp1_z"]
    c2x, c2z = bounds["cp2_x"], bounds["cp2_z"]
    c3x, c3z = bounds["cp3_x"], bounds["cp3_z"]
    smx, smz = bounds["sm_x"], bounds["sm_z"]

    # ---- CHALLENGE 1: FALLING SPIKES (CP1 - Extended runway, high off-screen spikes, sudden drop, -10 pts & -1 life on hit) ----
    if (c1x - 20.0) <= px <= (c1x + 145.0):
        if not obs.get("cp1_entered"):
            obs["cp1_entered"] = True
            _show_toast("DANGER ZONE: WATCH ABOVE!", 1.8)
        spikes = obs.setdefault("spikes", {})
        for idx in range(1, 6):
            nm = f"Obs_Spike_{idx:02d}"
            sp = scene.objects.get(nm)
            if sp is None:
                continue
            st = spikes.get(nm)
            if st is None:
                st = {
                    "hx": sp.worldPosition.x,
                    "cur_x": sp.worldPosition.x + random.uniform(-3.0, 3.0),
                    "hz": sp.worldPosition.z,
                    "phase": 0,
                    "t0": now + random.uniform(0.0, 0.75),
                    "trig_r": random.uniform(7.5, 14.5),
                    "shake_d": random.uniform(0.18, 0.55),
                    "drop_spd": random.uniform(52.0, 92.0),
                }
                spikes[nm] = st
            ph = st["phase"]
            if ph == 0:  # IDLE (hidden high off-screen)
                sp.worldPosition.x = st["cur_x"]
                sp.worldPosition.z = st["hz"]
                sp.color = (0.85, 0.22, 0.18, 1.0)
                if now >= st["t0"] and abs(px - st["cur_x"]) < st["trig_r"]:
                    st["phase"] = 1
                    st["t0"] = now
                    _play_opt_sfx("warning")
                    _play_opt_sfx("rumble")
            elif ph == 1:  # IRREGULAR PANIC SHAKE BEFORE DROP
                sp.worldPosition.x = st["cur_x"] + math.sin(now * 85.0) * 0.75
                sp.color = (1.0, 0.25 if int(now * 24) % 2 == 0 else 0.05, 0.05, 1.0)
                _STATE["cam_shake_until"] = max(_STATE.get("cam_shake_until", 0.0), now + 0.14)
                _STATE["cam_shake_amp"] = max(float(_STATE.get("cam_shake_amp", 0.0)) if now < _STATE.get("cam_shake_until", 0.0) else 0.0, 1.5)
                if now - st["t0"] >= st["shake_d"]:
                    st["phase"] = 2
                    st["t0"] = now
                    sp.worldPosition.x = st["cur_x"]
                    _play_opt_sfx("rock_fall")
                    _show_toast("INCOMING METEOR! DODGE!", 0.9)
            elif ph == 2:  # FAST IRREGULAR DROP WITH HEAVY SHAKE
                sp.worldPosition.z -= st["drop_spd"] * dt
                _STATE["cam_shake_until"] = max(_STATE.get("cam_shake_until", 0.0), now + 0.14)
                _STATE["cam_shake_amp"] = max(float(_STATE.get("cam_shake_amp", 0.0)) if now < _STATE.get("cam_shake_until", 0.0) else 0.0, 2.4)
                if sp.worldPosition.z <= c1z + 1.8:
                    sp.worldPosition.z = c1z + 1.8
                    st["phase"] = 3
                    st["t0"] = now
                    _play_opt_sfx("rock_impact")
                    _play_opt_sfx("rumble")
                    _STATE["cam_shake_until"] = now + 0.65
                    _STATE["cam_shake_amp"] = 4.2
            elif ph == 3:  # IMPACT LINGER
                if now - st["t0"] >= random.uniform(0.35, 0.70):
                    st["phase"] = 4
                    st["t0"] = now + random.uniform(0.55, 1.65)
                    sp.worldPosition.z = st["hz"]
            else:  # RESET cooldown with fresh irregular parameters
                if now >= st["t0"]:
                    st["cur_x"] = st["hx"] + random.uniform(-3.5, 3.5)
                    st["trig_r"] = random.uniform(7.5, 14.5)
                    st["shake_d"] = random.uniform(0.18, 0.55)
                    st["drop_spd"] = random.uniform(52.0, 92.0)
                    st["phase"] = 0

            if st["phase"] in (2, 3):
                if abs(px - sp.worldPosition.x) < 2.1 and abs(pz - sp.worldPosition.z) < 4.5:
                    if now >= obs.get("hit_cd", 0.0):
                        obs["hit_cd"] = now + 1.4
                        player["score"] = int(player.get("score", 0)) - 10
                        player["Score"] = player["score"]
                        _play_opt_sfx("hit")
                        _show_toast("-10 PTS! HIT BY METEORITE!", 1.8)
                        on_player_fell()
                        return

    if px > (c1x + 138.0) and not obs.get("cp1_done"):
        obs["cp1_done"] = True
        _play_opt_sfx("challenge_clear")
        _show_toast("FALLING SPIKES CLEARED!", 1.8)

    # ---- CHALLENGE 2: EXTENDED LONG RUNWAY + 12 VARIED ROLLING ASTEROIDS (-10 PTS ON HIT) ----
    if (2 in _STATE.get("checkpoints", set()) or px >= (c2x - 90.0)) and not obs.get("cp2_entered"):
        obs["cp2_entered"] = True
        _play_opt_sfx("rumble")
        _play_opt_sfx("rock_roll")
        _show_toast("INCOMING ASTEROID STORM! DODGE!", 2.4)
    if obs.get("cp2_entered"):
        # 12 boulders of many sizes (tiny fast pebbles to mega boulders) rolling continuously!
        roll_cfg = (
            ("Obs_RollAst_12", 22.0, 11.10, 0.0, 1.4),   # MEGA boulder
            ("Obs_RollAst_5",  24.0, 10.50, 0.2, 1.3),   # HUGE boulder
            ("Obs_RollAst_3",  27.5, 9.25,  0.4, 1.1),   # HUGE boulder
            ("Obs_RollAst_11", 26.0, 8.55,  0.6, 1.2),   # Very large
            ("Obs_RollAst_9",  29.0, 6.90,  0.8, 1.0),   # Large
            ("Obs_RollAst_6",  31.5, 6.25,  1.0, 1.0),   # Medium-large
            ("Obs_RollAst_2",  33.0, 5.50,  1.2, 0.85),  # Medium
            ("Obs_RollAst_8",  35.5, 4.35,  1.4, 0.80),  # Small-medium
            ("Obs_RollAst_4",  41.0, 3.50,  1.6, 0.75),  # Small fast
            ("Obs_RollAst_1",  40.0, 3.00,  1.8, 0.70),  # Small fast
            ("Obs_RollAst_10", 43.0, 2.70,  2.0, 0.65),  # Tiny fast
            ("Obs_RollAst_7",  45.0, 2.25,  2.2, 0.60),  # Tiny super fast
        )
        rasts = obs.setdefault("roll_asts", {})
        spawn_x = c2x + 150.0
        end_x = c2x - 22.0
        deck_top_z = c2z + 0.30
        if (c2x - 100.0) <= px <= (c2x + 175.0) and now >= obs.get("cp2_chaos_sfx", 0.0):
            obs["cp2_chaos_sfx"] = now + random.uniform(0.65, 1.15)
            _play_opt_sfx(random.choice(("rock_roll", "rumble", "rock_impact")))
            _STATE["cam_shake_until"] = max(_STATE.get("cam_shake_until", 0.0), now + 0.20)
            _STATE["cam_shake_amp"] = max(float(_STATE.get("cam_shake_amp", 0.0)) if now < _STATE.get("cam_shake_until", 0.0) else 0.0, 0.95)
        for idx_r, (nm, spd, rad, delay, gap) in enumerate(roll_cfg):
            a = scene.objects.get(nm)
            if a is None:
                continue
            rst = rasts.get(nm)
            if rst is None:
                # Pre-seed many boulders ALREADY rolling along the runway when entering CP2!
                if idx_r < 8:
                    start_x = spawn_x - idx_r * 15.0
                    rst = {"ready_at": now, "spd": spd * random.uniform(0.90, 1.20)}
                    rasts[nm] = rst
                    a.visible = True
                    a.worldPosition.x = start_x
                    a.worldPosition.y = -23.07
                    a.worldPosition.z = deck_top_z + rad
                else:
                    rst = {"ready_at": now + delay * 0.5, "spd": spd}
                    rasts[nm] = rst
                    a.visible = False
            if now < rst["ready_at"]:
                continue
            if not a.visible:
                a.visible = True
                a.worldPosition.x = spawn_x
                a.worldPosition.y = -23.07
                a.worldPosition.z = deck_top_z + rad
                rst["spd"] = spd * random.uniform(0.85, 1.28)
                if px <= c2x + 170.0:
                    _play_opt_sfx("rock_roll")
            cur_spd = float(rst.get("spd", spd))
            a.worldPosition.x -= cur_spd * dt
            a.applyRotation((0.0, -(cur_spd / max(rad, 0.5)) * dt, 0.0), False)
            if a.worldPosition.x < end_x:
                a.visible = False
                a.worldPosition.x = spawn_x
                rst["ready_at"] = now + gap * random.uniform(0.55, 1.45)
                continue
            # Solid boulder push-out so character never clips inside rolling rock + -10 pts & tumble knockback
            dx_b = px - a.worldPosition.x
            dz_b = pz - a.worldPosition.z
            dist_b = math.hypot(dx_b, dz_b)
            min_r = rad + 1.05
            if dist_b < min_r:
                if dist_b > 0.01:
                    nx_b, nz_b = dx_b / dist_b, dz_b / dist_b
                else:
                    nx_b, nz_b = -1.0, 0.25
                player.worldPosition.x = a.worldPosition.x + nx_b * (min_r + 0.25)
                player.worldPosition.z = max(player.worldPosition.z, a.worldPosition.z + nz_b * (min_r + 0.15))
                if now >= obs.get("hit_cd", 0.0):
                    obs["hit_cd"] = now + 1.5
                    obs["hit_locked"] = True
                    obs["tumble"] = True
                    obs["unlock_at"] = now + 0.55
                    obs["drag_vx"] = -28.0
                    obs["drag_vy"] = 0.0
                    player.worldPosition.y = float(player.get("lane_y", -23.07))
                    player["ui_lock"] = True
                    player["score"] = int(player.get("score", 0)) - 10
                    player["Score"] = player["score"]
                    _play_opt_sfx("hit")
                    _play_opt_sfx("rock_impact")
                    _STATE["cam_shake_until"] = now + 0.30
                    _STATE["cam_shake_amp"] = 0.55
                    _show_toast("-10 PTS! SWEPT AWAY BY ASTEROID!", 1.5)

    if px > (c2x + 140.0) and not obs.get("cp2_done"):
        obs["cp2_done"] = True
        _play_opt_sfx("challenge_clear")
        _show_toast("ASTEROID RUNWAY CLEARED!", 1.8)

    # ---- CHALLENGE 3: EXTENDED EXISTING ARENA PLATFORMS MOVING (HARDER + MORE SPACED) ----
    mp_cfg = (
        ("Pijakan_Kecil_12", 9.0, 2.4, 0.0, 0.0, 0.0),
        ("Pijakan_Kecil_13", 0.0, 0.0, 7.0, 2.7, 0.8),
        ("Pijakan_Asteroid_08", 8.0, 2.5, 5.5, 2.5, 1.6),
        ("Pijakan_Kecil_14", 0.0, 0.0, 7.5, 3.0, 2.4),
        ("Pijakan_Jembatan_02", 9.5, 2.2, 0.0, 0.0, 3.1),
        ("Pijakan_Kecil_15", 8.0, 2.7, 6.0, 2.7, 0.4),
        ("Pijakan_Asteroid_09", 0.0, 0.0, 7.2, 2.9, 1.3),
        ("Pijakan_Kecil_16", 9.2, 2.6, 0.0, 0.0, 2.1),
        ("Pijakan_Tinggi_04", 0.0, 0.0, 6.8, 2.8, 2.9),
        ("Pijakan_Kecil_17", 8.5, 2.9, 5.8, 2.9, 3.7),
        ("Pijakan_Tinggi_05", 9.0, 2.4, 0.0, 0.0, 4.4),
        ("Pijakan_Kecil_18", 0.0, 0.0, 7.8, 3.1, 5.1),
    )
    mps = obs.setdefault("mps", {})
    ch_p = None
    try:
        ch_p = bge.constraints.getCharacter(player)
    except Exception:
        pass
    p_grounded = bool(ch_p is not None and ch_p.onGround)
    carried = False
    for nm, ax, fx, az, fz, ph in mp_cfg:
        mp = scene.objects.get(nm)
        if mp is None:
            continue
        mst = mps.get(nm)
        if mst is None:
            mst = {"x0": mp.worldPosition.x, "z0": mp.worldPosition.z}
            mps[nm] = mst
        old_x = mp.worldPosition.x
        old_z = mp.worldPosition.z
        if ax:
            mp.worldPosition.x = mst["x0"] + ax * math.sin(now * fx + ph)
        if az:
            mp.worldPosition.z = mst["z0"] + az * math.cos(now * fz + ph)
        dx_m = mp.worldPosition.x - old_x
        dz_m = mp.worldPosition.z - old_z
        if not carried and p_grounded and abs(px - old_x) <= 4.8 and abs(pz - old_z) <= 3.2:
            player.worldPosition.x += dx_m
            player.worldPosition.z += dz_m
            carried = True

    if (c3x + 20.0) <= px <= (bounds["hill_x"] - 5.0) and not obs.get("cp3_entered"):
        obs["cp3_entered"] = True
        _show_toast("RUN! ALIEN CHASE ON MOVING PLATFORMS!", 2.4)

    if px > (bounds["hill_x"] - 10.0) and not obs.get("cp3_done"):
        obs["cp3_done"] = True
        _play_opt_sfx("challenge_clear")
        _show_toast("MOVING PLATFORMS CLEARED!", 1.8)

    # ---- CHECKPOINT 3: 5 ALIENS (1 ULTRA-MEGA, 1 GIANT, 1 MEDIUM, 2 SMALL) FROM JUPITER + PACK CHASE ----
    alien_specs = (
        ("Alien_Armature_Mega",  -2.0,  1.5, 19.8, 5.5, 45.8, 46.0),   # Ultra-Mega Boss (46x)
        ("Alien_Armature",        2.0, -0.5, 20.8, 4.6, 31.9, 32.0),   # Giant (32x)
        ("Alien_Armature_Med",   -5.5, -2.8, 22.0, 3.6, 21.9, 22.0),   # Medium (22x)
        ("Alien_Armature_Small1", 5.0,  2.8, 23.2, 2.8, 13.9, 14.0),   # Small 1 (14x)
        ("Alien_Armature_Small2",-7.5,  2.2, 22.6, 2.8, 13.9, 14.0),   # Small 2 (14x)
    )
    aliens_present = [(nm, scene.objects.get(nm), ox, oy, spd, cr, h_u, b_sc) for nm, ox, oy, spd, cr, h_u, b_sc in alien_specs if scene.objects.get(nm) is not None]
    if aliens_present and not os.environ.get("ASTROHOP_STORY_CAPTURE"):
        if px >= (c3x - 3.0) and not obs.get("alien_started"):
            obs["alien_started"] = True
            obs["alien_phase"] = "cutscene"
            obs["alien_el"] = 0.0
            obs["alien_orig_cam"] = scene.active_camera
            obs["alien_spot_toast"] = False
            obs["alien_jump_sfx"] = False
            obs["alien_chase_sfx_h"] = None
            player["ui_lock"] = True
            try:
                ch = bge.constraints.getCharacter(player)
                if ch is not None:
                    ch.walkDirection = (0.0, 0.0, 0.0)
            except Exception:
                pass
            jup = scene.objects.get("Planet_Jupiter") or scene.objects.get("Planet_Position_05_Jupiter")
            jx = jup.worldPosition.x if jup else 442.48
            jz = jup.worldPosition.z if jup else 112.92
            obs["alien_jup"] = (jx, -23.07, jz)
            for _nm, ao, ox, oy, _spd, _cr, h_u, b_sc in aliens_present:
                in_ratio = min(0.45, 13.0 / max(h_u, 1.0))
                sc_in = b_sc * in_ratio
                ao.localScale = (sc_in, sc_in, sc_in)
                z_in = (jz + 3.0) - h_u * in_ratio
                ao.worldPosition = (jx + ox * 0.5, -23.07 + oy, z_in)
                ao.setVisible(True, True)
                _play(ao, "Alien_Idle", loop=True, layer=0, blend=2)
            cam_a = scene.objects.get("Camera_Alien")
            if cam_a is not None:
                scene.active_camera = cam_a
            _set_game_music_vol(0.10)
            play_sfx("ALIEN_KELUARKAN_KEPALADANBADAN", volume=1.6)
            _show_toast("SOMETHING IS EMERGING FROM JUPITER...", 2.6)

        aph = obs.get("alien_phase")
        if aph == "cutscene":
            from mathutils import Vector, Euler
            el = obs.get("alien_el", 0.0) + min(dt, 0.05)
            obs["alien_el"] = el
            jx, jy, jz = obs.get("alien_jup", (442.48, -23.07, 112.92))
            land_plat = scene.objects.get("Pijakan_Besar_03")
            drop_z_land = (land_plat.worldPosition.z + 1.58) if land_plat else 77.64
            drop_x_base = land_plat.worldPosition.x if land_plat else (jx + 44.0)
            cam_a = scene.objects.get("Camera_Alien")

            if el < 2.80:
                # Stage 1 (0.0 - 2.8s): Slowly emerge head-to-body together from INSIDE Jupiter (no legs poking below!)
                u = el / 2.80
                s_u = u * u * (3.0 - 2.0 * u)
                for _nm, ao, ox, oy, _spd, _cr, h_u, b_sc in aliens_present:
                    in_ratio = min(0.48, 13.5 / max(h_u, 1.0))
                    sc_cur = b_sc * in_ratio
                    ao.localScale = (sc_cur, sc_cur, sc_cur)
                    z_in = (jz + 3.0) - h_u * in_ratio
                    z_out = (jz + 6.5) - h_u * in_ratio * 0.55
                    cur_z = z_in + (z_out - z_in) * s_u
                    ao.worldOrientation = Euler((0.0, 0.0, 0.0), "XYZ").to_matrix()
                    ao.worldPosition = (jx + ox * 0.5, jy + oy, cur_z)
                    _play(ao, "Alien_Idle", loop=True, layer=0, blend=3)
                if cam_a is not None:
                    cpos = Vector((jx + 34.0 - 8.0 * s_u, jy - 122.0 + 10.0 * s_u, jz + 20.0))
                    cam_a.worldPosition = cpos
                    cam_a.worldOrientation = (Vector((jx + 8.0, jy, jz - 4.0)) - cpos).to_track_quat("-Z", "Y").to_matrix()
            elif el < 5.60:
                # Stage 2 (2.8 - 5.6s): Look right & left while still embedded inside Jupiter
                u = (el - 2.80) / 2.80
                for _nm, ao, ox, oy, _spd, _cr, h_u, b_sc in aliens_present:
                    in_ratio = min(0.48, 13.5 / max(h_u, 1.0))
                    sc_cur = b_sc * in_ratio
                    ao.localScale = (sc_cur, sc_cur, sc_cur)
                    z_out = (jz + 6.5) - h_u * in_ratio * 0.55
                    ao.worldOrientation = Euler((0.0, 0.0, 0.0), "XYZ").to_matrix()
                    ao.worldPosition = (jx + ox * 0.5, jy + oy, z_out)
                    _play(ao, "Alien_LookAround", loop=True, layer=0, blend=3)
                if el >= 4.20 and not obs.get("alien_spot_toast"):
                    obs["alien_spot_toast"] = True
                    _show_toast("THE ALIENS SPOTTED YOU! RUN!", 2.4)
                if cam_a is not None:
                    cpos = Vector((jx + 26.0 - 6.0 * u, jy - 112.0, jz + 22.0))
                    cam_a.worldPosition = cpos
                    cam_a.worldOrientation = (Vector((jx + 8.0, jy, jz - 4.0)) - cpos).to_track_quat("-Z", "Y").to_matrix()
            elif el < 8.00:
                # Stage 3 (5.6 - 8.0s): Jump out of Jupiter and fall INDIVIDUALLY onto Pijakan_Besar_03 while growing to full size!
                if not obs.get("alien_jump_sfx"):
                    obs["alien_jump_sfx"] = True
                    play_sfx("ALIEN_KELUAR_DARIPLANET", volume=1.6)
                for idx_a, (_nm, ao, ox, oy, _spd, _cr, h_u, b_sc) in enumerate(aliens_present):
                    t_start = 5.60 + idx_a * 0.30
                    dur_a = 1.05
                    in_ratio = min(0.48, 13.5 / max(h_u, 1.0))
                    z_out = (jz + 6.5) - h_u * in_ratio * 0.55
                    if el < t_start:
                        sc_cur = b_sc * in_ratio
                        ao.localScale = (sc_cur, sc_cur, sc_cur)
                        ao.worldOrientation = Euler((0.0, 0.0, 0.0), "XYZ").to_matrix()
                        ao.worldPosition = (jx + ox * 0.5, jy + oy, z_out)
                        _play(ao, "Alien_LookAround", loop=True, layer=0, blend=2)
                    else:
                        u_a = min(1.0, (el - t_start) / dur_a)
                        sc_cur = b_sc * (in_ratio + (1.0 - in_ratio) * u_a)
                        ao.localScale = (sc_cur, sc_cur, sc_cur)
                        cur_x = (jx + ox * 0.5) + ((drop_x_base + ox) - (jx + ox * 0.5)) * u_a
                        arc = 7.0 * math.sin(u_a * math.pi) * (1.0 - u_a)
                        cur_z = z_out - (z_out - drop_z_land) * (u_a * u_a) + arc
                        ao.worldOrientation = Euler((0.0, 0.0, 0.0), "XYZ").to_matrix()
                        ao.worldPosition = (cur_x, jy + oy, cur_z)
                        if u_a < 1.0:
                            _play(ao, "Alien_Jump", loop=False, layer=0, blend=2)
                        else:
                            _play(ao, "Alien_Idle", loop=True, layer=0, blend=2)
                if cam_a is not None:
                    u_c = (el - 5.60) / 2.20
                    cpos = Vector((jx + 34.0 + 18.0 * u_c, jy - 135.0, jz + 18.0 - 20.0 * u_c))
                    cam_a.worldPosition = cpos
                    cam_a.worldOrientation = (Vector((jx + 22.0 + 16.0 * u_c, jy, jz - 18.0 * u_c)) - cpos).to_track_quat("-Z", "Y").to_matrix()
            else:
                # Stage 4 (7.8s+): All 4 Aliens landed on Pijakan_Besar_03 -> return to Player POV & full chase audio!
                pack = {}
                for nm, ao, ox, oy, spd, cr, _h_u, b_sc in aliens_present:
                    ao.localScale = (b_sc, b_sc, b_sc)
                    ax_s = drop_x_base + ox
                    ao.worldPosition = (ax_s, jy + oy, drop_z_land)
                    _play(ao, "Alien_Run", loop=True, layer=0, blend=2)
                    pack[nm] = {"x": ax_s, "z": drop_z_land, "oy": oy, "idx": 0, "hop": None, "spd": spd, "cr": cr}
                obs["alien_pack"] = pack
                obs["alien_phase"] = "chase"
                orig_c = obs.get("alien_orig_cam") or scene.objects.get("Camera")
                if orig_c is not None:
                    scene.active_camera = orig_c
                player["ui_lock"] = False
                _play_opt_sfx("rock_impact")
                obs["alien_chase_sfx_h"] = play_sfx_handle("ALIEN_NGEJAR_ASTRONOT", volume=1.6)
                _show_toast("RUN! THE ALIENS ARE CHASING YOU!", 2.8)

        elif aph == "chase":
            if not player.get("ui_lock", False) and not player.get("game_won", False):
                from mathutils import Euler
                plat_chain = (
                    "Pijakan_Besar_03", "Pijakan_Jembatan_01",
                    "Pijakan_Besar_04", "Obs_CP3_Step_1", "Obs_CP3_Step_2",
                    "Pijakan_Kecil_12", "Pijakan_Kecil_13", "Pijakan_Asteroid_08",
                    "Pijakan_Kecil_14", "Pijakan_Jembatan_02", "Pijakan_Kecil_15",
                    "Pijakan_Asteroid_09", "Pijakan_Kecil_16", "Pijakan_Tinggi_04",
                    "Pijakan_Kecil_17", "Pijakan_Besar_05", "Pijakan_Tinggi_05",
                    "Pijakan_Kecil_18", "Pijakan_Tinggi_06", "Pijakan_Final",
                )
                chain_objs = [scene.objects.get(nm) for nm in plat_chain if scene.objects.get(nm) is not None]
                ch_h = obs.get("alien_chase_sfx_h")
                if ch_h is None or not getattr(ch_h, "status", False):
                    obs["alien_chase_sfx_h"] = play_sfx_handle("ALIEN_NGEJAR_ASTRONOT", volume=1.6)

                pack = obs.get("alien_pack", {})
                for nm, ao, _ox, _oy, _spd, _cr, _h_u, _b_sc in aliens_present:
                    ast = pack.get(nm)
                    if ast is None:
                        continue
                    ax = float(ast["x"])
                    az = float(ast["z"])
                    idx = min(int(ast["idx"]), max(0, len(chain_objs) - 1))
                    hop = ast["hop"]
                    chase_spd = float(ast["spd"])
                    chase_dir = 1 if px >= ax else -1

                    if hop is not None:
                        hop_dir = 1 if hop["to_idx"] >= idx else -1
                        ao.worldOrientation = Euler((0.0, 0.0, 0.0 if hop_dir > 0 else math.pi), "XYZ").to_matrix()
                        t_hop = min(1.0, (now - hop["t0"]) / hop["dur"])
                        target_o = chain_objs[hop["to_idx"]]
                        tx = target_o.worldPosition.x
                        tz = target_o.worldPosition.z + 0.35
                        ax = hop["sx"] + (tx - hop["sx"]) * t_hop
                        az = hop["sz"] + (tz - hop["sz"]) * t_hop + 7.5 * math.sin(t_hop * math.pi)
                        _play(ao, "Alien_Jump", loop=False, layer=0, blend=2)
                        if t_hop >= 1.0:
                            ast["hop"] = None
                            ast["idx"] = hop["to_idx"]
                            ax, az = tx, tz
                            _play(ao, "Alien_Run", loop=True, layer=0, blend=2)
                    elif chain_objs:
                        ao.worldOrientation = Euler((0.0, 0.0, 0.0 if chase_dir > 0 else math.pi), "XYZ").to_matrix()
                        cur_o = chain_objs[idx]
                        half_w = 8.5 if "Besar" in cur_o.name or "Final" in cur_o.name else (5.5 if "Jembatan" in cur_o.name else 2.2)
                        left_edge = cur_o.worldPosition.x - half_w
                        right_edge = cur_o.worldPosition.x + half_w
                        az = cur_o.worldPosition.z + 0.35

                        if chase_dir > 0:
                            if ax < px and (ax < right_edge or idx == len(chain_objs) - 1):
                                ax = min(px, ax + chase_spd * dt)
                                _play(ao, "Alien_Run", loop=True, layer=0, blend=2)
                            elif ax >= right_edge and idx < len(chain_objs) - 1 and px > right_edge:
                                nxt_o = chain_objs[idx + 1]
                                gap_dist = max(8.0, abs(nxt_o.worldPosition.x - ax))
                                hop_dur = max(0.32, gap_dist / (chase_spd * 1.15))
                                ast["hop"] = {"t0": now, "dur": hop_dur, "sx": ax, "sz": az, "to_idx": idx + 1}
                                _play_opt_sfx("jump")
                                _play(ao, "Alien_Jump", loop=False, layer=0, blend=2)
                        else:
                            if ax > px and (ax > left_edge or idx == 0):
                                ax = max(px, ax - chase_spd * dt)
                                _play(ao, "Alien_Run", loop=True, layer=0, blend=2)
                            elif ax <= left_edge and idx > 0 and px < left_edge:
                                nxt_o = chain_objs[idx - 1]
                                gap_dist = max(8.0, abs(nxt_o.worldPosition.x - ax))
                                hop_dur = max(0.32, gap_dist / (chase_spd * 1.15))
                                ast["hop"] = {"t0": now, "dur": hop_dur, "sx": ax, "sz": az, "to_idx": idx - 1}
                                _play_opt_sfx("jump")
                                _play(ao, "Alien_Jump", loop=False, layer=0, blend=2)

                    ast["x"] = ax
                    ast["z"] = az
                    ao.worldPosition = (ax, -23.07 + ast["oy"], az)

                    # Caught -> -1 Life & respawn at Checkpoint (NOT instant Game Over!)
                    if abs(px - ax) < ast["cr"] and abs(pz - az) < 5.5:
                        try:
                            h = obs.get("alien_chase_sfx_h")
                            if h is not None and h.status:
                                h.stop()
                        except Exception:
                            pass
                        _set_game_music_vol(MUSIC_VOLUME_GAME)
                        obs["alien_started"] = False
                        obs["alien_phase"] = None
                        for _nm2, ao2, _ox2, _oy2, _spd2, _cr2, _hu2, b_sc2 in aliens_present:
                            ao2.localScale = (b_sc2, b_sc2, b_sc2)
                            ao2.setVisible(False, True)
                        _play_opt_sfx("hit", )
                        _show_toast("CAUGHT BY THE ALIEN! -1 LIFE!", 2.0)
                        on_player_fell()
                        return

                # Escaped into safe zone after Arena 3!
                if px >= (bounds["hill_x"] + 6.0):
                    obs["alien_phase"] = "escaped"
                    try:
                        h = obs.get("alien_chase_sfx_h")
                        if h is not None and h.status:
                            h.stop()
                    except Exception:
                        pass
                    _set_game_music_vol(MUSIC_VOLUME_GAME)
                    for _nm, ao, _ox, _oy, _spd, _cr, _h_u, _b_sc in aliens_present:
                        _play(ao, "Alien_Idle", loop=True, layer=0, blend=3)
                    _play_opt_sfx("challenge_clear")
                    _show_toast("ALIENS ESCAPED! CLIMB TO THE SUMMIT!", 2.2)

    # ---- FINAL COSMIC MOUNTAIN SUMMIT: Press B for Cinematic Flag Plant & Celebration ----
    if abs(px - smx) < 14.0 and pz >= (smz - 3.0) and not player.get("game_won", False):
        if not obs.get("summit_prompted") or now >= obs.get("summit_reprompt", 0.0):
            obs["summit_prompted"] = True
            obs["summit_reprompt"] = now + 2.5
            _show_toast("SUMMIT REACHED! PRESS [B] TO PLANT THE FLAG!", 2.2)
        kb = bge.logic.keyboard.inputs
        if kb[bge.events.BKEY].activated:
            _do_win()


def _run_alien_test():
    lp = os.environ.get("ASTROHOP_ALIEN_TEST", "")
    if not lp or not _STATE:
        return
    sc = bge.logic.getCurrentScene()
    p = _get_player()
    if p is None:
        return
    st = _STATE.setdefault("_alientest", {"t": 0})
    st["t"] += 1
    f = st["t"]
    out_dir = os.path.dirname(lp)
    def _log(m):
        with open(lp, "a", encoding="utf-8") as fp:
            fp.write(m + "\n")
    if f == 5:
        close_intro_panel()
        p["ui_lock"] = False
        cp3 = sc.objects.get("Checkpoint_03") or sc.objects.get("Pijakan_Besar_04")
        p.worldPosition.x = cp3.worldPosition.x if cp3 else 681.95
        p.worldPosition.y = -23.07
        p.worldPosition.z = (cp3.worldPosition.z + 2.5) if cp3 else 74.0
        _log("ALIEN_ACTIONS=" + str([a for a in ("Alien_Idle", "Alien_LookAround", "Alien_Run", "Alien_Jump") if a in bpy.data.actions]))
    elif f == 220:
        a = sc.objects.get("Alien_Armature")
        _log(f"CUTSCENE cam={sc.active_camera.name if sc.active_camera else None} phase={_STATE.get('obs',{}).get('alien_phase')} alien_vis={a.visible if a else None} z={round(a.worldPosition.z,2) if a else None} act={a.getActionName(0) if a else None}")
        bge.render.makeScreenshot(os.path.join(out_dir, "test_alien_cutscene.png"))
    elif f == 500:
        a = sc.objects.get("Alien_Armature")
        _log(f"CHASE cam={sc.active_camera.name if sc.active_camera else None} phase={_STATE.get('obs',{}).get('alien_phase')} alien_x={round(a.worldPosition.x,2) if a else None} act={a.getActionName(0) if a else None}")
        bge.render.makeScreenshot(os.path.join(out_dir, "test_alien_chase.png"))
    elif f == 505:
        _log("ALIEN_TEST_DONE")
        bge.logic.endGame()


def _run_auto_test():
    """Automated live verification hook enabled only when ASTROHOP_AUTO_TEST is set."""
    log_path = os.environ.get("ASTROHOP_AUTO_TEST", "")
    if not log_path or not _STATE:
        return
    sc = bge.logic.getCurrentScene()
    p = _get_player()
    if p is None:
        return
    st = _STATE.setdefault("_autotest", {"step": 0, "t": 0})
    st["t"] += 1
    f, step = st["t"], st["step"]

    def _log(msg):
        with open(log_path, "a", encoding="utf-8") as fp:
            fp.write(msg + "\n")

    if step == 0 and f == 8:
        if _STATE.get("intro_panel"):
            _STATE["intro_panel"].show = False
            p["ui_lock"] = False
        ch = bge.constraints.getCharacter(p)
        _log(f"JUMP_SPEED={getattr(ch, 'jumpSpeed', 'N/A') if ch else 'NO_CHAR'}")
        _log(f"HAS_REACH_ACTION={'Astronaut_Reach' in bpy.data.actions}")
        on_planet_touched(1)
        _update_animation(p, sc, time.time())
        arm = sc.objects.get("Astronaut_Armature")
        _log(f"REACH_PLAYING={arm.getActionName(0) if arm else 'NO_ARM'} STATE={_ANIM.get('state')}")
        bge.render.makeScreenshot(os.path.join(os.path.dirname(log_path), "test_reach.png"))
        close_info_panel()
        _STATE["quiz_wait_order"] = 0
        p["ui_lock"] = False
        d1 = sc.objects.get("Obs_CP1_Deck")
        p.worldPosition.x = (d1.worldPosition.x - 18.0) if d1 else -232.0
        p.worldPosition.y = -23.07
        p.worldPosition.z = (d1.worldPosition.z + 2.0) if d1 else 11.4
        st["step"], st["t"] = 1, 0
    elif step == 1 and f == 45:
        sp1 = sc.objects.get("Obs_Spike_01")
        sp_st = _STATE.get("obs", {}).get("spikes", {}).get("Obs_Spike_01", {})
        _log(f"CP1_SPIKE1 phase={sp_st.get('phase')} z={round(sp1.worldPosition.z, 2) if sp1 else None} lives={p.get('lives')}")
        bge.render.makeScreenshot(os.path.join(os.path.dirname(log_path), "test_cp1_spikes.png"))
        d2 = sc.objects.get("Obs_CP2_Plat_1")
        p.worldPosition.x = (d2.worldPosition.x + 12.0) if d2 else 314.0
        p.worldPosition.z = (d2.worldPosition.z + 2.5) if d2 else 59.0
        st["step"], st["t"] = 2, 0
    elif step == 2 and f == 45:
        a1 = sc.objects.get("Obs_RollAst_1")
        _log(f"CP2_ROLL_AST1 x={round(a1.worldPosition.x, 2) if a1 else None} z={round(a1.worldPosition.z, 2) if a1 else None} vis={a1.visible if a1 else None}")
        bge.render.makeScreenshot(os.path.join(os.path.dirname(log_path), "test_cp2_collapse.png"))
        mp = sc.objects.get("Pijakan_Kecil_12")
        p.worldPosition.x = (mp.worldPosition.x - 12.0) if mp else 814.0
        p.worldPosition.z = (mp.worldPosition.z + 2.0) if mp else 77.0
        st["step"], st["t"] = 3, 0
    elif step == 3 and f == 45:
        mp1 = sc.objects.get("Pijakan_Kecil_12")
        mp2 = sc.objects.get("Pijakan_Kecil_13")
        _log(f"CP3_EXISTING_MOVE mp1_x={round(mp1.worldPosition.x, 2) if mp1 else None} mp2_z={round(mp2.worldPosition.z, 2) if mp2 else None}")
        _log(f"PLAYER_CUBE_VISIBLE={p.visible}")
        bge.render.makeScreenshot(os.path.join(os.path.dirname(log_path), "test_cp3_moveplat.png"))
        sm = sc.objects.get("Obs_SummitPedestal") or sc.objects.get("Obs_FinalSummit")
        p.worldPosition.x = sm.worldPosition.x if sm else 1539.0
        p.worldPosition.y = sm.worldPosition.y if sm else -23.07
        p.worldPosition.z = (sm.worldPosition.z + 2.0) if sm else 130.0
        st["step"], st["t"] = 4, 0
    elif step == 4 and f == 12:
        _do_win()
    elif step == 4 and f == 60:
        c = sc.active_camera
        _log(f"F60 CAM={c.name if c else None} DIST={round((c.worldPosition - p.worldPosition).length, 2) if c else None} LENS={round(c.lens, 1) if c else None} CPOS={tuple(round(v,1) for v in c.worldPosition)} PPOS={tuple(round(v,1) for v in p.worldPosition)}")
        bge.render.makeScreenshot(os.path.join(os.path.dirname(log_path), "test_summit.png"))
    elif step == 4 and f == 130:
        sp = sc.objects.get("Obs_CelebSpark_01")
        _log(f"SUMMIT_PROMPTED={_STATE.get('obs', {}).get('summit_prompted')} ACTIVE_CAM={sc.active_camera.name if sc.active_camera else None} SPARK_VIS={sp.visible if sp else None}")
        bge.render.makeScreenshot(os.path.join(os.path.dirname(log_path), "test_summit_end.png"))
        _log("VERIFY_ALL_DONE")
    elif step == 4 and f == 132:
        bge.logic.endGame()
