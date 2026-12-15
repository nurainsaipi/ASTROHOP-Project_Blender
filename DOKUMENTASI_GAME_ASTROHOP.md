# Dokumentasi Lengkap Game **AstroHop**

Dokumen ini merangkum seluruh aturan permainan, kontrol, alur scene, logika sistem (Logic Nodes + Python), rintangan arena, dan struktur file proyek **AstroHop** (UPBGE 0.50).

---

## 1. Gambaran Umum
- **Judul Game:** AstroHop
- **Engine:** UPBGE 0.50 (Blender 5.0.1)
- **Genre:** 2.5D / 3D Educational Space Platformer
- **Tema:** Eksplorasi Tata Surya (Merkurius hingga Neptunus)
- **File Utama:** `Main_Game.blend`
- **Logika Utama:** `scripts/astrohop_runtime.py` (dipanggil oleh loader text block di `.blend`)
- **Data Kuis:** `data/quiz_questions.json`

---

## 2. Alur Scene & Menu
Alur perpindahan scene di UPBGE:
`Menu` → `Game` → `Win` atau `Game_Over` → kembali ke `Menu` / `Play Again`

### Layar di Scene `Menu`
1. **Welcome Screen (`show_welcome_screen`)**:
   - Menampilkan latar penuh `assets/ui/bg_welcome.png`, judul **ASTROHOP**, dan tombol **START EXPLORING**.
2. **Main Menu (`show_main_menu`)**:
   - **CONTINUE EXPEDITION** *(otomatis terpilih pertama)* → langsung masuk ke scene `Game`
   - **NEW EXPEDITION** → membuka **Mission Briefing** (`START EXPEDITION` → `Game`)
   - **GAME HISTORY** → menampilkan daftar riwayat skor dan **High Score**
   - **HOW TO PLAY** → panduan kontrol & aturan main
   - **SETTINGS** → informasi status pengaturan
   - **EXIT GAME** → keluar dari game
3. **Navigasi Menu**:
   - Bisa menggunakan **Mouse** atau **Keyboard** (`Up` / `Down` / `PgUp` / `PgDn` untuk pindah pilihan, `Enter` untuk membuka, `Esc` untuk kembali).
   - Setiap klik tombol maupun perpindahan menu memutar efek suara `assets/audio/clickbuttom.mpeg`.

---

## 3. Kontrol Pemain (`Game` Scene)

| Tombol | Fungsi | Animasi / Efek |
| :--- | :--- | :--- |
| **`D` / `Panah Kanan`** | Berjalan maju (`+X`) | `Astronaut_Walk` (menghadap `+X`) |
| **`A` / `Panah Kiri`** | Berjalan mundur (`-X`) | `Astronaut_Walk` (badan berbalik ke `-X`) |
| **`Space` / `Shift`** | Berlari cepat (`Run`) | `Astronaut_Run` |
| **`W`** | Melompat (`Jump`, `jumpSpeed = 34.0`) | `Astronaut_Jump` + `sfx_jump.mp3` |
| **`Tab`** | Mengorbitkan kamera 360° mengitari astronot | Kamera bebas melihat dari segala sisi |
| **`E`** | Melambaikan tangan ke arah kamera | `Astronaut_Wave` |
| **`F`** | Animasi menancapkan bendera | `Flag_Plant` & `Flag_Plant_Prop` |
| **`Q`** | Animasi mengatur napas | `Astronaut_Panting` |
| **`S`** | Pause / Resume permainan | Membuka kartu `GAME PAUSED` |
| **`Enter`** | Menutup kartu Intro / Fact Panel | Lanjut ke gameplay / kuis |
| **`B`** | *(Khusus di puncak akhir)* Menancapkan bendera misi | Memicu sinematik kemenangan |

---

## 4. Peraturan Permainan, Poin, & Nyawa

### A. Nyawa (`MAX_LIVES = 5`)
- Pemain memulai permainan dengan **5 nyawa (`5 ★`)** yang ditampilkan di HUD atas.
- **Jatuh ke jurang** (`z` turun melewati batas jatuh di bawah checkpoint) atau **terkena batu lancip di Arena 1** mengurangi **1 nyawa** dan mengembalikan astronot ke **Checkpoint terakhir** (atau titik awal jika belum mencapai checkpoint).
- Jika seluruh nyawa habis (`0 / 5`), permainan berakhir dan pindah ke scene **`Game_Over`**.

### B. Sistem Skor & Planet (`Planet_Mercury` – `Planet_Neptune`)
- Seluruh 8 planet berotasi di tempat dan melayang naik-turun.
- Saat astronot melompat dan **menyentuh planet**:
  - Memutar animasi meraih (`Astronaut_Reach`) dan suara `MencapaiPlaner.mpeg`.
  - Menambah **+10 poin** (muncul animasi `+10 PTS` di bawah panel Score + suara `POINT.mpeg`).
  - Membuka **Fact Panel (*"DID YOU KNOW?"*)** selama **15 detik** (gerakan pemain & musik latar dijeda sementara, atau pemain dapat menekan `Enter` / klik tombol untuk lanjut).
- **Skor boleh bernilai negatif**, dan pada akhir permainan (Win maupun Game Over), total skor disimpan ke file JSON lokal sebagai riwayat permainan untuk mencatat **High Score**.

### C. Sistem Kuis (`Quiz`)
- Setelah Fact Panel ditutup, kuis akan muncul secara mendadak setelah pemain melakukan **4 kali lompatan**, berisi pertanyaan tentang planet yang dikunjungi.
- **Kuis Reguler (`10 detik`)**:
  - Jawaban benar: **+5 poin** (`sfx_correct.mp3`).
  - Jawaban salah atau waktu habis: **-5 poin** (`sfx_wrong.mp3`). Tidak mengurangi nyawa.
  - Pada **3 detik terakhir**, bingkai kartu berkedip merah disertai suara detak timer sebagai peringatan.
- **Kuis Random / Bonus (`15 detik`)**:
  - Muncul sebagai pertanyaan tambahan (termasuk pertanyaan *"Which of these courses is your favorite and feels the easiest to learn?"* dan *"Who is the GOAT in Lecture 1?"*).
  - Pemain **wajib memilih jawaban yang benar** untuk bisa lanjut; jika salah, kartu akan bergetar merah dan tetap menunggu sampai jawaban benar dipilih atau waktu habis.

---

## 5. Logika Arena & Rintangan (Per Checkpoint)

### Checkpoints
Terdapat 3 checkpoint utama di sepanjang level (setelah Planet 2, Planet 4, dan Planet 6) untuk menyimpan posisi respawn pemain.

### 1. Arena 1 — *Falling Spikes* (Setelah Checkpoint 1)
- **Desain:** Lintasan panjang (`Obs_CP1_Deck` – `Obs_CP1_Plat_8`) dengan **5 batu lancip besar** (`Obs_Spike_01` – `Obs_Spike_05`) yang menggantung sangat tinggi di atas layar (`z = 92.0`) agar tidak terlihat sebelum pemain mendekat.
- **Logika:** Saat astronot mendekati posisi X batu lancip (`< 9.5` unit), batu menyala merah dan bergetar singkat (`0.32` detik) disertai suara peringatan & gemuruh, lalu **jatuh cepat** (`68.0` unit/dtk) dengan efek kamera bergetar.
- **Konsekuensi:** Jika terkena batu lancip, skor berkurang **-10 poin**, nyawa berkurang **-1**, dan pemain respawn ke Checkpoint 1.

### 2. Arena 2 — *Rolling Asteroids* (Setelah Checkpoint 2)
- **Desain:** Lintasan datar panjang (`Obs_CP2_Plat_1` – `Obs_CP2_Plat_5`) dengan **6 asteroid menggelinding** (`Obs_RollAst_1` – `Obs_RollAst_6`) berukuran **kecil** (`6.0`–`7.0`), **sedang** (`11.0`–`12.5`), dan **raksasa** lebih besar dari tinggi astronot (`18.5`–`21.0`).
- **Logika:** Saat astronot melewati area ini, asteroid muncul dari ujung kanan lintasan dan menggelinding ke arah astronot (`-X`) sambil berputar.
- **Konsekuensi:** Jika tertabrak, kontrol terkunci sesaat (`0.65` detik) dan astronot **terseret mundur-samping** hingga terjatuh dari platform.

### 3. Arena 3 — *Moving Platforms (Hard)* (Setelah Checkpoint 3)
- **Desain:** Rangkaian platform existing (`Platform_Small_12..18`, `Platform_Asteroid_08..09`, `Platform_Walkway_02`, `Platform_Elevated_04..05`) yang bergerak dinamis secara horizontal (`X`), vertikal (`Z`), maupun kombinasi diagonal.
- **Logika:** Pemain harus mengatur timing lompatan untuk menyeberangi platform yang terus bergerak hingga mencapai area bukit menuju puncak akhir.

---

## 6. Puncak Akhir & Sinematik Kemenangan (`Tombol B`)
1. Setelah melewati Planet 8 (**Neptunus**) dan mendaki area puncak (`Obs_SummitPedestal`), muncul pesan:
   **`SUMMIT REACHED! PRESS [B] TO PLANT THE FLAG!`**
2. Saat pemain menekan **`B`**:
   - Kontrol pemain dikunci (`ui_lock = True`) dan kamera aktif berpindah ke **`Camera_Victory`**.
   - **Fase 1 (`0 – 1.5 detik`)**: Astronot menancapkan bendera ke puncak (`Flag_Plant` + `Flag_Plant_Prop`).
   - **Fase 2 (`1.5 detik+`)**: `Flag_Armature` dilepas dari tangan astronot agar bendera **tetap tertancap tegak dan berkibar** (`Flag_Wave`) di puncak, sementara **hanya astronot** yang melompat/terbang ke atas tanpa membawa bendera sambil melambai (`Astronaut_Wave`), disertai partikel selebrasi, musik/SFX kemenangan, dan pesan **`HORE! HORE! MISSION COMPLETED!`**.
   - **Gerakan Kamera**: `Camera_Victory` mengorbit mulus dari **Samping (`-90°`) → Depan (`0°`) → Samping Kanan (`+90°`) → Kembali ke Depan (`0°`)**.
   - Setelah sinematik selesai, permainan berpindah ke scene **`Win`**.

---

## 7. Audio & Menu Pause
- **Musik Menu (`music_menu.mp3`)**: Aktif di scene `Menu`, `Win`, dan `Game_Over`.
- **Musik Game (`music_game.mp3`)**: Langsung aktif sejak masuk scene `Game` (termasuk saat `START MISSION` dan setelah `RESTART` dari menu Pause), lalu dijeda otomatis saat Fact Panel, Quiz, atau Pause aktif.
- **Menu Pause (`S`)**: Berisi `RESUME`, `RESTART`, `SETTINGS`, dan `MAIN MENU`. Dapat dioperasikan via mouse maupun keyboard (`Up`/`Down`/`1-4` + `Enter`).

---

## 8. Struktur Folder Proyek
- `Main_Game.blend` — File utama UPBGE 0.50 (scene `Menu`, `Game`, `HUD`, `Win`, `Game_Over`).
- `scripts/astrohop_runtime.py` — Seluruh logika runtime game, HUD, UI, animasi, rintangan, audio, dan sinematik.
- `data/quiz_questions.json` — Daftar pertanyaan kuis reguler & kuis random/bonus.
- `assets/audio/` — Musik latar & seluruh efek suara (`clickbuttom.mpeg`, `POINT.mpeg`, `MencapaiPlaner.mpeg`, `challange_clear.mpeg`, dll).
- `assets/fonts/` — Font UI (`a-big-deal-font`, `AstroHop_Bold.ttf`, dll).
- `assets/ui/` & `imgFactsPlanet/` — Gambar latar menu dan foto planet.
- `backups/` — Kumpulan file backup `.blend` / `.blend1`.
