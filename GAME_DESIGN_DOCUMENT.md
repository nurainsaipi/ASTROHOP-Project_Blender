# GAME DESIGN DOCUMENT — AstroHop

> **Status Dokumen:** Acuan resmi tim (*Single Source of Truth*)  
> **Judul Game:** AstroHop *(sebelumnya menggunakan nama kerja Astro Explorer)*  
> **Engine:** UPBGE 0.50 (Logic Nodes + Python)

---

## 1. Game Overview

- **Judul Game:** AstroHop
- **Game Engine:** UPBGE versi 0.50 (semua anggota memakai versi yang sama). Logika game dibuat dengan **Logic Nodes**, dibantu **Python** untuk penyimpanan riwayat skor JSON dan kontrol panel/logika kompleks yang terintegrasi.
- **Tema:** Scientific / Educational (pengenalan tata surya)
- **Genre:** 2.5D side-scrolling platformer edukasi (model dan lingkungan 3D, gerak pemain terkunci pada bidang X-Z dengan kamera dari samping).
- **Target Audiens:** Pelajar SD hingga SMP (sekitar 9–15 tahun) dan pemula yang ingin mengenal astronomi dasar.
- **Deskripsi Singkat:** Pemain mengendalikan seorang astronot pembawa bendera yang berjalan dan melompati platform melayang di luar angkasa untuk mengunjungi 8 planet tata surya. Setiap planet memberikan fakta edukasi (+10 poin), diikuti pertanyaan singkat tentang planet sebelumnya (+5 benar, -5 salah) setelah maju sedikit. Checkpoint aktif di planet ke-2, ke-4, dan ke-6. Di planet ke-8 (Neptunus), astronot menancapkan bendera sebagai penanda kemenangan.

---

## 2. Game Story / Background

- **Setting:** Jalur misi penjelajahan tata surya di luar angkasa pada masa depan.
- **Story:** Umat manusia ingin menandai pencapaian penjelajahan tata surya dengan menancapkan bendera di planet terjauh dalam rute misi. Seorang astronot ditugaskan menjalankan misi tersebut, namun data tiap planet harus dipelajari terlebih dahulu sebelum dapat melanjutkan ke sektor berikutnya.
- **Main Objective:** Kunjungi seluruh 8 planet dari Merkurius hingga Neptunus, pelajari informasinya, jawab pertanyaan tiap planet, dan tancapkan bendera di planet terakhir.

---

## 3. Characters, Prop & Environment

### 3.1 Main Character: Astronot
- **Gaya:** Low-poly kartun, desain orisinal kelompok (helm bervisor, badan, 2 lengan, 2 kaki, tangki oksigen).
- **Tinggi Acuan:** ~1,8 unit Blender, menghadap `+X`, rest pose `T-pose`.
- **Rigging:** `Astronaut_Armature` (`Root`, `Hips`, `Spine`, `Chest`, `Neck`, `Head`, `UpperArm/LowerArm/Hand.L/.R`, `Thigh/Shin/Foot.L/.R`).
- **Animasi:**
  - `Astronaut_Idle` (Wajib)
  - `Astronaut_Walk` (Wajib)
  - `Astronaut_Jump` (Sangat disarankan / Bonus)

### 3.2 Prop: Bendera
- **Bentuk:** Tiang silinder, ujung atas bulat/runcing, kain bendera berlogo AstroHop.
- **Rigging:** 2–3 tulang pada kain, di-parent ke tulang `Hand.R` astronot.
- **Animasi:** `Flag_Wave` (loop, wajib) dan `Flag_Plant` (saat menang di planet ke-8, wajib).

### 3.3 Planet & Panel
- **8 Planet (berurutan):** Merkurius, Venus, Bumi, Mars, Jupiter, Saturnus, Uranus, Neptunus (diameter acuan 3–5 unit).
- **Panel Info (8) & Panel Soal (7):** Didesain di Canva (`1600 x 800 px`, PNG `< 2 MB`), atau dirender lewat UI/overlay plane.
- **Rintangan:** Celah antarplatform (jatuh ke `kill_zone` mengurangi 1 nyawa). *[Bonus]* Asteroid bergerak.

### 3.4 Environment & Palet Visual
- **Sumbu Dunia:** Gerak pada bidang `X` (kanan/maju) dan `Z` (tinggi), kamera memandang ke `+Y`.
- **Palet Warna:**
  - Latar biru tua: `#0B1030`
  - Panel UI: `#14214A`
  - Aksen kuning: `#FFC857`
  - Hijau: `#1D9E75`
  - Putih: `#F4F6FA`
  - Platform abu-biru: `#5F6B7A`

---

## 4. Gameplay Mechanics & Scoring

### 4.1 Kontrol
| Input | Fungsi |
|---|---|
| `A` / `D` atau Panah Kiri / Kanan | Berjalan ke kiri dan kanan |
| `Space` | Melompat |
| Klik Kiri Mouse | Memilih tombol menu & jawaban pertanyaan |
| `Esc` | Pause / keluar |

### 4.2 Alur Inti & Penilaian
- Mulai dengan **3 nyawa**, **skor 0**, penghitung planet **0/8**.
- Menyentuh/mengaktifkan planet ke-N → Panel Info muncul, **+10 poin**, penghitung planet menjadi `N/8`.
- Maju sedikit setelah planet ke-N (`N >= 2`) → Panel Pertanyaan pilihan ganda tentang planet `N-1` muncul:
  - Benar: **+5 poin**
  - Salah: **-5 poin** (skor boleh negatif)
- **Skor Maksimal:** `8 x 10 + 8 x 5 = 120 poin` (setiap planet punya 1 kuis, muncul setelah 2 lompatan; Neptunus langsung setelah panel info).
- **Checkpoint:** Tersimpan setelah planet ke-2 (Venus), ke-4 (Mars), dan ke-6 (Saturnus).
- **Jatuh (`kill_zone`):** Nyawa `-1`, respawn ke checkpoint terakhir. Jika nyawa = `0` → masuk scene **Game Over**.
- **Menang:** Di planet ke-8 (Neptunus), panel info muncul (`+10`), animasi `Flag_Plant` diputar, lalu masuk scene **Win**.
- **Riwayat & High Score:** Disimpan oleh Python ke `saves/score_history.json` di samping game agar bertahan saat game ditutup dan diuji di versi `.exe`.

---

## 5. Pembagian Tugas Tim
- **en logic:** Logika game (Logic Nodes), Python riwayat skor, blockout arena & tata letak level, menu, penggabungan aset ke `Main_Game.blend`, export `.exe`, demo.
- **Oca:** Modeling astronot & bendera, material astronot, dekorasi arena, planet 5–8.
- **Fina:** Rigging & animasi astronot & bendera, desain layar UI di Canva (`1920 x 1080 px`), playtest.
- **Rizka:** Planet 1–4, panel info (8) & soal (7) (`1600 x 800 px`), isi fakta & soal, PDF, slide presentasi.

---

## 6. Keputusan & Hal Terbuka (Log Bagian 8)
- **[Diputuskan]** Judul resmi game: **AstroHop**.
- **[Diputuskan]** Pertanyaan membahas planet sebelumnya (planet ke-1 tidak ada pertanyaan).
- **[Diputuskan]** Nyawa hanya berkurang saat jatuh; jawaban salah mengurangi 5 poin; skor boleh negatif.
- **[Diputuskan]** Setelah 3 nyawa habis, permainan mengulang dari awal (via Game Over → Main Lagi / Menu).
- **[Diputuskan]** Riwayat skor disimpan menggunakan Python ke file JSON lokal (`saves/score_history.json`).
- **[Menunggu Keputusan]** Fungsi tombol `Esc` (pause menu vs langsung keluar), warna aksen final astronot, fitur bonus (animasi Jump, asteroid bergerak, pilihan warna, audio), dan detail spek laptop minimal.
