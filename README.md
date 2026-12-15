# AstroHop (UPBGE 0.50)

**AstroHop** adalah game edukasi *2.5D side-scrolling platformer* bertema pengenalan tata surya yang dibangun menggunakan **UPBGE 0.50** (Logic Nodes + Python).

Pemain mengendalikan seorang astronot pembawa bendera yang melintasi platform luar angkasa menuju 8 planet tata surya (Merkurius hingga Neptunus), mempelajari fakta tiap planet, menjawab pertanyaan pilihan ganda tentang planet sebelumnya, melewati checkpoint tiap 2 planet, dan menancapkan bendera di planet terakhir (Neptunus).

---

## Struktur Folder Proyek

```text
PROJECTBLENDER'KUATKUAT/
├── Main_Game.blend                 # File utama UPBGE 0.50 (Menu, Game, HUD, Win, Game_Over)
├── GAME_DESIGN_DOCUMENT.md         # Dokumen desain & keputusan resmi tim (Single Source of Truth)
├── README.md                       # Panduan struktur proyek, setup, dan build
├── BUILD_REPORT.md                 # Log integrasi & build versi
├── QA_REPORT.md                    # Hasil playtest & daftar bug
├── PLAY_GAME.bat                   # Launcher cepat menjalankan game via blenderplayer.exe
├── BENCHMARK_MY_LAPTOP.bat         # Cek spesifikasi/performa perangkat untuk laporan
│
├── assets/
│   ├── characters/                 # Model, rig, & animasi astronot + bendera
│   ├── environment/                # Draft & modul arena/platform luar angkasa
│   ├── planets/                    # File .blend planet final (1-4 & 5-8)
│   ├── textures/                   # Tekstur planet, latar bintang, dan logo AstroHop
│   ├── ui/                         # Desain UI Canva (PNG): Menu, Win, Game Over, HUD, Panel Info & Soal
│   └── audio/                      # (Bonus) SFX & musik latar
│
├── data/
│   ├── planets_data.json           # Fakta edukasi 8 planet (Merkurius - Neptunus)
│   ├── quiz_questions.json         # 7 pertanyaan pilihan ganda + kunci jawaban (planet 1-7)
│   └── game_config.json            # Konfigurasi skor, nyawa, checkpoint, kontrol, & palet warna
│
├── logic_nodes/                    # Dokumentasi & ekspor skrip Logic Nodes (nl_*.py)
├── scripts/                        # Skrip Python UPBGE (arena/world generator, gameplay, save/load skor)
├── saves/                          # Penyimpanan lokal riwayat permainan & high score (JSON)
├── story/                          # Latar cerita & narasi misi AstroHop
├── quests/                         # Alur progres 8 planet & checkpoint (2, 4, 6)
├── cinematic/                      # Sequence kamera & animasi kemenangan (Flag_Plant)
├── testing/                        # Skenario uji & checklist playtest (.blend dan .exe)
├── screenshots/                    # Dokumentasi gambar untuk laporan PDF & presentasi
└── documentation/                  # Laporan PDF, daftar lisensi aset, & refleksi anggota
```

---

## Cara Membuka & Menjalankan

1. Gunakan **UPBGE 0.50** (jangan menyimpan `Main_Game.blend` menggunakan Blender biasa karena data Logic Nodes dan BGE physics bisa hilang).
2. Buka `Main_Game.blend` melalui UPBGE 0.50, arahkan kursor ke viewport 3D, lalu tekan **`P`** untuk bermain.
3. Untuk menguji mode standalone tanpa editor, jalankan `PLAY_GAME.bat` (akan dibuat setelah scene utama siap).

---

## Aturan Kolaborasi Tim

- **Satu file satu pemilik:** Perubahan utama di `Main_Game.blend` dikoordinasikan agar tidak menimpa progres anggota lain.
- **Konvensi nama:** Bahasa Inggris, tanpa spasi, gunakan underscore (`Astronaut_Mesh`, `Astronaut_Armature`, `Planet_Mercury`, `Checkpoint_01`, `Flag_Wave`).
- **Arah & skala dunia:** Level memanjang ke `+X`, tinggi ke `+Z`, kamera melihat ke `+Y`. Tinggi acuan astronot `1.8` unit.
- **Sebelum kirim aset `.blend`:** Apply Scale & Rotation (`Ctrl+A`), Fake User pada semua Action, rapikan dalam 1 Collection, jalankan `Pack Resources`, dan simpan di posisi `(0, 0, 0)`.
