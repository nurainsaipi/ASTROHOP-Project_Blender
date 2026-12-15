# PROJECT FINAL REPORT

**3D Computer Graphics & Animation**  
**President University**  
Faculty of Artificial Intelligence and Smart Manufacturing  
Informatics  

**Lecturer:** Ahmad Fadhil Naswir, Ph.D.  

**Team Members:**
- **Fina Maulida** (CIT/2025) — `001202500036`
- **Oca Arya Darma** (CIT/2025) — `001202500176`
- **Nur’ain Muzdalifah Saipi** (CIT/2025) — `001202500033`
- **Rizkha Ramadhani Hafifah** (CIT/2025) — `001202500034`

**PRESIDENT UNIVERSITY**  
Jababeka Education Park, Jl. Ki Hajar Dewantara, Kota Jababeka,  
Cikarang Baru, Bekasi 17550 – Indonesia  
Phone (021) 8910 9762-6, Fax (021) 8910 9768  
Email: info@president.ac.id | Website: http://president.ac.id

---

## TABLE OF CONTENTS
- **CHAPTER I – INTRODUCTION**
  - 1.1 Background
  - 1.2 Project Objectives
  - 1.3 Game Overview
- **CHAPTER II – CONCEPTUAL REVIEW AND BRAND IDENTITY**
  - 2.1 Educational Media Gap and Proposed Solution
  - 2.2 Brand and Visual Identity
  - 2.3 Game Story and Background
- **CHAPTER III – DEVELOPMENT METHODOLOGY AND SYSTEM ARCHITECTURE**
  - 3.1 Production Pipeline and Development Requirements
  - 3.2 3D Asset and Environment Specifications
  - 3.3 Game Logic Architecture and Gameplay Mechanics
- **CHAPTER IV – RESULTS AND DISCUSSION**
  - 4.1 Implementation of Eight-Planet Educational Content
  - 4.2 Game Flow Analysis (Winning and Losing Conditions)
  - 4.3 Team Contributions
  - 4.4 Learning Outcomes
  - 4.5 Technical and Artistic Challenges
- **CHAPTER V – CLOSING**
  - 5.1 Conclusion
  - 5.2 Recommendations for Future Development
- **APPENDIX – INTERFACE, STORY VIDEO, AND PROJECT ASSETS**

---

## CHAPTER I – INTRODUCTION

### 1.1 Background
Foundational astronomy instruction regarding the characteristics of planets within the Solar System is frequently delivered through static text-based materials that lack interactivity for elementary and middle school students (ages 9–15). This creates a learning engagement gap between conceptual scientific content and visually stimulating educational media.

To bridge this gap, **ASTROHOP: Journey Through the Solar System** was developed using the **UPBGE version 0.50** game engine under the Scientific/Educational theme. The game combines 2.5D/3D side-scrolling platformer mechanics, an integrated in-engine Story Video intro, three dynamic obstacle arenas, and interactive timed quiz evaluations, enabling players to learn scientific facts about all eight planets while completing a space exploration mission.

### 1.2 Project Objectives
1. Design and model original three-dimensional (3D) assets comprising a main astronaut character, a mission flag prop, eight rotating Solar System planets, three challenge arenas, and a low-poly outer space environment.
2. Implement rigging systems (armature and weight painting) alongside full animation cycles for both the main character and the supporting flag prop.
3. Develop 2.5D/3D platformer gameplay logic encompassing movement and sprint controls, jumping, 360° orbit camera inspection, a 3-checkpoint system, scientific Fact Panels, timed evaluation quizzes, an in-engine Story Video player, and JSON score history persistence using Logic Nodes and Python.
4. Deliver a complete UPBGE project (`Main_Game.blend` + external Python runtime & assets) and standalone executable runtime (`.exe`) accompanied by comprehensive technical documentation.

### 1.3 Game Overview

| Parameter | Specification |
| :--- | :--- |
| **Game Title** | **ASTROHOP: Journey Through the Solar System** (*"Jump. Explore. Discover."*) |
| **Game Engine** | UPBGE version 0.50 (Blender 5.0.1, Logic Nodes & Python Scripting) |
| **Theme & Genre** | Scientific / Educational (Solar System Astronomy) — 2.5D/3D Educational Platformer |
| **Target Audience** | Elementary to middle school students (ages 9–15) and beginners learning basic astronomy |

---

## CHAPTER II – CONCEPTUAL REVIEW AND BRAND IDENTITY

### 2.1 Educational Media Gap and Proposed Solution
Conventional platformer games primarily emphasize obstacle avoidance, movement, and entertainment, whereas traditional astronomy quiz applications often provide limited opportunities for immersive 3D exploration. **ASTROHOP** addresses this gap by integrating an **explore–read–answer** learning loop directly into interplanetary platforming gameplay. Players traverse floating platforms to reach each rotating planet, unlock a 15-second *"DID YOU KNOW?"* Fact Panel upon touching it (+10 points), and apply their acquired knowledge in surprise multiple-choice quizzes (+5 / −5 points) triggered after 4 jumps. By combining scientific learning, a scoring and 5-star life system, and three escalating obstacle arenas, ASTROHOP provides an engaging educational experience that encourages active learning, knowledge retention, and problem-solving skills.

### 2.2 Brand and Visual Identity
To maintain visual cohesion across assets produced in parallel by four team members, a unified brand and art direction standard tailored to learners aged 9–15 was established:

| Identity Aspect | Project Standard |
| :--- | :--- |
| **Title & Tagline** | **ASTROHOP: Journey Through the Solar System** — *"Jump. Explore. Discover."* |
| **Visual Style & Atmosphere** | Low-poly aesthetic featuring rounded, cheerful, and educational forms set against a deep cosmic nebula backdrop (`#0B1030`) with high-contrast foreground elements. |
| **Color Palette** | Deep space navy (`#0B1030`), UI glass panels (`#14214A`), gold/yellow accent (`#FFC857`), cyan highlights, emerald green (`#1D9E75`), astronaut white (`#F4F6FA`), and slate-blue platforms (`#5F6B7A`). |
| **Materials & Typography** | Solid flat-color materials for the astronaut, flag, and platforms; image textures for the eight planets, starfield backdrop, and UI screens; consistent bold display typography (`a-big-deal-font` / `AstroHop_Bold.ttf`) across all `uplogic.ui` HUD, Fact, Quiz, and Menu interfaces. |

### 2.3 Game Story and Background
**Setting:**  
AstroHop is set in outer space in the **year 2145**, along an interplanetary expedition route connecting all eight planets of the Solar System: Mercury, Venus, Earth, Mars, Jupiter, Saturn, Uranus, and Neptune. The environment features floating platforms, rotating planets, cosmic crystals, asteroids, and a galaxy-themed starfield backdrop.

**Story:**  
In the year 2145, humanity launches a Solar System expedition to explore all eight planets and expand its scientific knowledge of the universe. One brave astronaut is assigned to carry the **AstroHop mission flag** and a planetary scanner across the expedition route and plant the flag at the final cosmic summit beyond Neptune.  
This narrative is presented both in-game and through an **integrated 3D/2D Story Video** (`ASTROHOP_STORY_VIDEO.mp4`, with English voiceover narration and custom background music) that plays directly inside UPBGE after clicking **START EXPLORING** on the Welcome Screen or selecting **STORY** from the Main Menu.

Along the journey, the astronaut encounters three major challenge arenas:
1. **Falling Spikes Arena (Checkpoint 1):** Sharp meteorite spikes suspended high above the deck suddenly shake red and plummet onto the path when the astronaut approaches.
2. **Rolling Asteroids Arena (Checkpoint 2):** Small, medium, and giant boulders (larger than the astronaut) roll down a long runway toward the player, sweeping careless explorers off the edge.
3. **Moving Platforms & Alien Chase Arena (Checkpoint 3):** Upon stepping onto Checkpoint 3, a cinematic cutscene shows a hostile **Alien enemy** emerging from Planet Jupiter (two planets prior), looking left and right, spotting the astronaut, and leaping down to begin a high-speed chase across wider, faster-moving platforms. If caught by the Alien, the expedition ends in an immediate **Game Over**.

**Main Objective:**  
Complete the Solar System expedition by:
1. Exploring all eight planets in sequential order from Mercury to Neptune.
2. Discovering and reading scientific facts on each planet's Fact Panel.
3. Answering regular and bonus educational quizzes to maximize points.
4. Overcoming the three major challenge arenas while managing **5 lives** and **3 checkpoints**.
5. Reaching the final cosmic summit beyond Neptune and pressing **`B`** to plant the AstroHop mission flag in a 360° victory celebration cinematic.

---

## CHAPTER III – DEVELOPMENT METHODOLOGY AND SYSTEM ARCHITECTURE

### 3.1 Production Pipeline and Development Requirements
Project development followed a structured pipeline: arena blockout and core logic prototyping, 3D asset modeling, rigging and animation, educational content and UI design, obstacle/cinematic refinement, and final integration into `Main_Game.blend` alongside `scripts/astrohop_runtime.py`.

| Requirement Category | Technical Specifications |
| :--- | :--- |
| **Software Stack** | UPBGE version 0.50 (Blender 5.0.1 — 3D Modeling, Rigging, Animation, Logic Nodes, Python Scripting, Video Sequence Editor & Runtime Export), Canva (UI assets), and Google Drive for team asset sharing. |
| **Project Deliverables & Formats** | Master UPBGE source project (`Main_Game.blend`), external Python runtime (`scripts/astrohop_runtime.py`), quiz database (`data/quiz_questions.json`), custom audio/SFX & fonts (`assets/`), in-game Story Video (`story/ASTROHOP_STORY_VIDEO.mp4`), documentation, and standalone `.exe` runtime. |

### 3.2 3D Asset and Environment Specifications
- **Main Character (Astronaut) & Flag Prop:** An original low-poly astronaut model rigged with a full skeletal armature (`Astronaut_Armature`, root `Astronaut_Rig_Root`). The mission flag (`Flag_Armature` + subdivided cloth) is rigged with fabric bones and parented to the astronaut's **left hand bone** (`Hand.L`), remaining attached throughout exploration and detaching onto the summit pedestal during the victory celebration.
- **Enemy Character (Alien):** Appended from `assets/characters/Enemy.blend` (`Alien_low_poly`), rigged with a 12-bone skeletal armature (`Alien_Armature`: `Hips`, `Spine`, `Chest`, `Head`, `UpperArm.L/R`, `Forearm.L/R`, `Thigh.L/R`, `Shin.L/R`) using Automatic Weights (~14.3 units tall, oriented toward `+X`).
- **Animation Suite:** Astronaut & Flag (`Astronaut_Idle`, `Astronaut_Walk`, `Astronaut_Run`, `Astronaut_Jump`, `Astronaut_Fall`, `Astronaut_Wave`, `Astronaut_Panting`, `Astronaut_Reach`, `Flag_Wave`, `Flag_Plant`, `Flag_Plant_Prop`) and Alien Enemy (`Alien_Idle`, `Alien_LookAround`, `Alien_Run`, `Alien_Jump`, all with Fake User enabled).
- **Environment & Cameras:** Includes `Station_Start`, modular platforms, 8 rotating planets (`Planet_Mercury`–`Planet_Neptune`), `Trigger_Planet_*`, `Checkpoint_01`–`03`, Arena 1 spikes (`Obs_Spike_01..05`), Arena 2 runway & rolling asteroids (`Obs_CP2_Plat_1..5`, `Obs_RollAst_1..6`), Arena 3 spaced moving platforms (`Obs_CP3_Step_1..2`, `Platform_Small_12..18`, etc.), the final summit (`Obs_SummitPedestal`), plus dedicated cameras `Camera` (gameplay + `Tab` orbit), `Camera_Alien` (CP3 Alien emergence cutscene), `Camera_Victory` (summit celebration orbit), `Camera_Story` (trailer cinematography), and `Story_Video_Plane` in the `Menu` scene.

### 3.3 Game Logic Architecture and Gameplay Mechanics
Gameplay runs primarily along the 2.5D X–Z plane (`+X` progression, `Z` elevation), expanding into full 3D camera/movement at Arena 2, the final summit, and whenever the player toggles **`Tab`** orbit camera.

| Input / Mechanic | System Logic Implementation (Logic Nodes & Python) |
| :--- | :--- |
| **Player Controls** | `D` / `Right Arrow`: Walk forward (`+X`); `A` / `Left Arrow`: Walk backward (`-X`, character turns); `Space` / `Shift`: Sprint (`Astronaut_Run`); `W`: Jump (`Astronaut_Jump`, `sfx_jump.mp3`); `Tab`: 360° Orbit Camera; `E`: Wave; `F`: Plant Flag; `Q`: Panting; `S`: Pause/Resume; `Enter`: Continue / Close Fact Panel; `B`: Summit Flag-Plant Cinematic. |
| **Menu Navigation** | Mouse click or `Up`/`Down`/`PgUp`/`PgDn` + `Enter` (`Esc` to go back), with `clickbuttom.mpeg` feedback on every button press and menu navigation step. |
| **Planet & Quiz Loop** | Touching planet *N* triggers `Astronaut_Reach`, plays `MencapaiPlaner.mpeg`, adds **+10 points** (with `+10 PTS` popup & `POINT.mpeg`), and opens a **15-second Fact Panel**. After closing the panel and jumping **4 times**, a timed quiz appears for that planet (**10s** regular, **15s** bonus; last 3 seconds trigger red pulsing border + countdown tick SFX). |
| **Checkpoint & Lives System** | Players start with **5 lives (`5 ★`)**. Checkpoints save automatically after planets 2, 4, and 6. Falling below the arena or getting hit by Arena 1 falling spikes deducts **1 life** (and −10 points on spike hit) and respawns the player at the latest checkpoint. Losing all 5 lives transitions to `Game_Over`. |
| **Enemy System (CP3 Alien Chase)** | Stepping onto Checkpoint 3 locks player control (`ui_lock = True`) and switches to `Camera_Alien`: the Alien emerges from **Planet Jupiter**, plays `Alien_LookAround` (looking left and right), spots the astronaut, and leaps down onto the CP3 path. Control then returns to the player for a high-speed chase across spaced moving platforms (`19.5` u/s run + automatic parabolic platform-hopping `Alien_Jump`). Being caught triggers an **instant `Game_Over`** regardless of remaining lives; reaching the summit hill ends the chase (`ALIEN ESCAPED!`). |
| **Scoring & History Persistence** | Planet discovery: **+10 pts**; correct quiz: **+5 pts**; wrong/timeout regular quiz: **−5 pts** (negative scores permitted). Bonus questions require selecting the correct answer to proceed (shaking red on wrong choices). Session scores are saved to JSON to track Game History and High Score. |

---

## CHAPTER IV – RESULTS AND DISCUSSION

### 4.1 Implementation of Eight-Planet Educational Content
All eight planets of the Solar System rotate in place along the level trajectory, serving as both progression milestones and interactive astronomy learning stations:

| Order | Planet Name | Scientific Facts and Learning Content |
| :---: | :--- | :--- |
| **1** | **Mercury** | The smallest planet and closest to the Sun; one year on Mercury lasts only 88 Earth days. |
| **2** | **Venus** | The hottest planet in our Solar System due to its thick greenhouse atmosphere that traps heat *(followed by Checkpoint 1 & Arena 1)*. |
| **3** | **Earth** | The only planet currently known to support life, with ~71% of its surface covered by water and one natural satellite, the Moon. |
| **4** | **Mars** | Known as the "Red Planet" from iron oxide on its surface, with two small moons named Phobos and Deimos *(followed by Checkpoint 2 & Arena 2)*. |
| **5** | **Jupiter** | The largest planet in our Solar System (over 1,300 Earths could fit inside), famous for its giant, long-lasting Great Red Spot storm. |
| **6** | **Saturn** | Famous for its bright, extensive ring system made of billions of pieces of ice, rock, and dust *(followed by Checkpoint 3 & Arena 3)*. |
| **7** | **Uranus** | An ice giant colored blue-green by methane gas that rotates on its side with an axial tilt of nearly 98 degrees. |
| **8** | **Neptune** | The farthest major planet from the Sun, known for the strongest winds in the Solar System and discovered via mathematical prediction *(followed by the Final Summit)*. |

To evaluate player comprehension, the game includes **18 multiple-choice quiz questions** in `data/quiz_questions.json` (two regular 10-second questions per planet, plus two 15-second bonus questions after Earth and Jupiter):

| No. | Planet / Type | Quiz Question | Correct Answer |
| :---: | :--- | :--- | :--- |
| **1** | Mercury (1) | Which planet is closest to the Sun? | **B. Mercury** |
| **2** | Mercury (2) | Which of the following best describes Mercury? | **B. The smallest planet in the Solar System** |
| **3** | Venus (1) | Which is the hottest planet in our Solar System? | **B. Venus** |
| **4** | Venus (2) | Why is Venus the hottest planet in our Solar System? | **B. Its thick atmosphere traps heat** |
| **5** | Earth (1) | Which planet is known to have liquid water oceans on its surface and support life? | **C. Earth** |
| **6** | Earth (2) | Approximately how much of Earth's surface is covered by water? | **C. 71%** |
| **7** | Earth (Bonus, 15s) | Which of these courses is your favorite and feels the easiest to learn? | **B. 3D Computer Graphics and Animation** |
| **8** | Mars (1) | Which planet is known as the "Red Planet" because of iron oxide on its surface? | **A. Mars** |
| **9** | Mars (2) | How many natural moons does Mars have? | **B. Two** |
| **10** | Jupiter (1) | Which is the largest planet in our Solar System? | **C. Jupiter** |
| **11** | Jupiter (2) | What is the famous Great Red Spot on Jupiter? | **B. A giant, long-lasting storm** |
| **12** | Jupiter (Bonus, 15s) | Who is the GOAT in Lecture 1? | **C. Yarisunal** |
| **13** | Saturn (1) | Which planet is best known for its bright, extensive system of icy rings? | **D. Saturn** |
| **14** | Saturn (2) | What are Saturn's rings mainly made of? | **B. Ice and rocky particles** |
| **15** | Uranus (1) | Which planet rotates on its side, with an axial tilt of nearly 98 degrees? | **B. Uranus** |
| **16** | Uranus (2) | Which statement about Uranus is correct? | **B. It has an axial tilt of approximately 98 degrees** |
| **17** | Neptune (1) | Which planet is the farthest major planet from the Sun? | **C. Neptune** |
| **18** | Neptune (2) | What is Neptune particularly known for? | **A. Having the strongest winds in the Solar System** |

### 4.2 Game Flow Analysis (Winning and Losing Conditions)
The user interface architecture spans four UPBGE scenes: **`Menu`** (Welcome Screen → Story Video → Main Menu → Mission Briefing / How To Play / Game History), **`Game`** (HUD, Fact Panel, Quiz Panel, Pause Menu, 3 Challenge Arenas, Victory Cinematic), **`Win`**, and **`Game_Over`**.

- **Winning Condition:** Upon passing all eight planets and climbing the final summit beyond Neptune, pressing **`B`** triggers `Camera_Victory`. The astronaut plants the flag on the summit pedestal, detaches it so the flag waves proudly on the peak, and leaps in celebration (*"HORE! HORE! MISSION COMPLETED!"*) before transitioning to the **`Win`** scene displaying total score, game history, and High Score.
- **Losing Condition:** Falling into gaps or taking lethal hits from Arena 1 spikes deducts 1 life per event (reaching `0 / 5` triggers `Game_Over`). Additionally, **being caught by the Alien enemy** during the Checkpoint 3 chase triggers an **immediate `Game_Over`** regardless of remaining lives, saving the session score and offering **TRY AGAIN** or **MAIN MENU**.

### 4.3 Team Contributions

| Member Name | Team Role | Summary of Contributions |
| :--- | :--- | :--- |
| **Nur’ain Muzdalifah Saipi** (`001202500033`) | Programmer & System Integrator | Constructed the level blockout and extended arenas, implemented gameplay mechanics via Logic Nodes & `astrohop_runtime.py` (movement, sprint, jumping, orbit/victory/story cameras, Fact & Quiz UI, 5-star lives, checkpoints, 3 obstacle arenas, audio/music system, in-Blender Story Video player, and JSON score persistence), integrated all assets into `Main_Game.blend`, and compiled the final runtime. |
| **Oca Arya Darma** (`001202500176`) | 3D Modeler & Arena Decorator | Designed and modeled the original low-poly astronaut character and mission flag prop in T-pose, and built the modular platforms, starting station, starfield backdrop, and planets 5–8. |
| **Fina Maulida** (`001202500036`) | Rigger, Animator & UI Designer | Built the skeletal armatures (`Astronaut_Armature`, `Flag_Armature`) and weight painting, animated the core and supplementary cycles (`Idle`, `Walk`, `Run`, `Jump`, `Fall`, `Wave`, `Panting`, `Flag_Wave`, `Flag_Plant`), designed UI screens in Canva, and conducted playtesting. |
| **Rizkha Ramadhani Hafifah** (`001202500034`) | Planet Artist, Content & Documentation | Created 3D models for planets 1–4, authored scientific facts for all eight planets and the quiz question bank, prepared panel visuals, and compiled the final project documentation and presentation slides. |

### 4.4 Learning Outcomes
Through developing **ASTROHOP: Journey Through the Solar System**, the team achieved the following technical and collaborative learning outcomes:
1. **3D Asset Production & Rigging Workflow:** Gained practical proficiency in low-poly character modeling, armature rigging, weight painting, non-linear Action management (Fake User preservation), and bone-parented prop attachment (`Flag_Armature` on `Hand.L`).
2. **Real-Time Game Engine Architecture (UPBGE 0.50):** Learned how to combine visual **Logic Nodes** with modular **Python** runtime scripting (`uplogic.ui`, `bge.constraints`, `bge.texture.VideoFFmpeg`, and `aud` audio mixing) for responsive 2.5D/3D platforming, dynamic obstacle physics, and smooth multi-camera cinematography.
3. **Educational Game Design & UI/UX:** Applied color-managed rendering (`Standard` sRGB pipeline), consistent typography, audio-visual feedback (countdown red pulse, `+10 PTS` popups, button click SFX), and an interactive story-to-gameplay flow tailored to students aged 9–15.
4. **Team Collaboration & Version Control:** Coordinated parallel asset creation across four contributors using standardized naming conventions, scale rules, and structured backups.

### 4.5 Technical and Artistic Challenges
- **Technical Challenges:** Preventing animation data loss during cross-file appends by enabling Fake User on all Actions; resolving UPBGE `VideoFFmpeg` sRGB gamma lifting (`Gamma 2.2` shader compensation + `Standard` view transform); ensuring `music_game.mp3` resumes cleanly after Pause → Restart and Welcome → Mission Start; and synchronizing Logic Nodes with Python `ui_lock` states during panels and cinematics.
- **Artistic & Coordination Challenges:** Scaling the arena platforms, planet heights, and rolling boulders proportionally after increasing the astronaut's character scale; balancing dark cosmic lighting so foreground platforms and obstacles remain legible; and orchestrating multi-angle camera sweeps (`Camera_Story` and `Camera_Victory`) without clipping.

---

## CHAPTER V – CLOSING

### 5.1 Conclusion
The final project **ASTROHOP: Journey Through the Solar System** was successfully developed as an interactive 2.5D/3D educational platformer using **UPBGE 0.50**. All core deliverables—including an original rigged and animated astronaut with a left-hand mission flag, eight rotating Solar System planets, three distinct challenge arenas, an in-engine Story Video intro with voiceover, timed regular and bonus quizzes, 5-star life & checkpoint persistence, and complete technical documentation—were integrated into `Main_Game.blend` to deliver an engaging astronomy learning experience.

### 5.2 Recommendations for Future Development
Future iterations of AstroHop can be enhanced by:
1. Adding dedicated audio volume and custom keybind controls inside the **Settings** menu.
2. Expanding the question bank with randomized difficulty tiers and per-planet gravity variations.
3. Adding selectable astronaut suit colors and multiplayer/leaderboard cloud sync.

---

## APPENDIX – INTERFACE, STORY VIDEO, AND PROJECT ASSETS

### A. User Interface Screens (`uplogic.ui`)
- **Welcome Screen:** Fullscreen cosmic artwork (`bg_welcome.png`), **ASTROHOP** title, and **START EXPLORING** button leading directly into the Story Video.
- **In-Blender Story Video (`Story_Video_Plane`):** Plays `story/ASTROHOP_STORY_VIDEO.mp4` (`1920×1080`, 30fps, H.264 + AAC) directly inside UPBGE with English dubbing, `audiostory_0.07.mpeg` background music (starting from `0:07`), and a **SKIP STORY >** button (`Enter`/`Space`/`Esc`).
- **Main Menu:** Pill-style navigation supporting mouse and keyboard (`Up`/`Down`/`PgUp`/`PgDn` + `Enter`) with **CONTINUE EXPEDITION**, **NEW EXPEDITION**, **GAME HISTORY**, **HOW TO PLAY**, **SETTINGS**, and **STORY**.
- **In-Game HUD & Panels:** Top glass cards for **EXPEDITION PROGRESS (`X / 8`)**, **SCORE** (with animated `+10 PTS` popup), **LIVES (`5 ★`)**, **SHORTCUTS** legend, **15s Fact Panel**, **10s/15s Quiz Panel** (with 3s red warning pulse), **Pause Menu (`S`)**, and **Win / Game Over** summary screens.

### B. Key Project Files
- `Main_Game.blend` — Master UPBGE 0.50 project file (`Menu`, `Game`, `HUD`, `Win`, `Game_Over` scenes).
- `assets/characters/Enemy.blend` — Source 3D Alien enemy model (`Alien_low_poly`) rigged and integrated into `Main_Game.blend`.
- `scripts/astrohop_runtime.py` — Complete Python runtime controller.
- `data/quiz_questions.json` — 18-question Solar System & bonus quiz database.
- `story/ASTROHOP_STORY_VIDEO.mp4` — Rendered 55.5-second dubbed Story & Arena showcase video.
- `DOKUMENTASI_GAME_ASTROHOP.md` — Indonesian gameplay & rules reference.
- `backups/` — Consolidated `.blend` / `.blend1` project backups.
