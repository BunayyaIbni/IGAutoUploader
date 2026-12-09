⚠️ **PERHATIAN — BACA SEBELUM MENGGUNAKAN**

- Aplikasi ini menggunakan **profil Chrome asli** (`channel="chrome"`), **bukan** Chromium Playwright. Pastikan Google Chrome terinstal di Windows.
- Sesi login disimpan di **profil Chrome per akun** di folder `profiles/IG_<id>/`. Jangan hapus folder ini kalau ingin tetap login.
- **Jangan** simpan password, cookie, atau `sessionid` di file teks permanen. `sessionid` hanya dipakai sekali lewat stdin/dashboard lalu dibuang.
- Instagram **memblokir scheduled post** untuk akun private atau akun yang belum memenuhi syarat. Error ini batasan Instagram, bukan bug aplikasi.
- Server dashboard bind ke `127.0.0.1:8877` (hanya localhost). Jangan expose ke jaringan publik.
- Satu job upload aktif pada satu waktu. Profil Chrome dipakai bersama antar proses.
- Viewport Chrome **dikunci 1280×800**. Jangan resize/zoom jendela Chrome saat proses berjalan — akan memecah klik berbasis koordinat.
- Zona waktu lokal: **WIB (UTC+7)**. Semua jadwal di dashboard & CLI pakai WIB.
- Minimum lead time jadwal: **~20 menit** (script memvalidasi 22 menit agar aman).
- File di `uploads/` **tidak** otomatis dibersihkan. Bersihkan manual berkala.
- `accounts.json`, `scheduled.json`, `session.txt`, `profiles/`, `uploads/`, `*.log` sudah terdaftar di `.gitignore` — jangan commit.

---

# IGAutoUploader — Dashboard & CLI Upload/Schedule Instagram

Wrapper tipis Flask di atas `upload.py` (mesin upload yang sudah teruji). Mendukung:
- Kalender + jam dalam satu popup (dikunci bulan berjalan mengikuti Instagram)
- Multi-file upload via klik atau drag & drop
- Multi-account dengan profil Chrome terpisah per akun
- Login biasa + fallback `sessionid` sekali pakai (via stdin, tidak disimpan)
- Headless mode (toggle di dashboard)
- Kalender lokal untuk posting terjadwal (`scheduled.json`)
- Sidebar navigasi: Dashboard utama · Kalender lokal · Kalender Instagram
- Status badge berwarna: 🟢 siap/selesai · 🟡 berjalan · 🔴 gagal
- Log proses yang wrap & scroll di dalam kotak

---

## 1. Persiapan (Sebelum Install)

| Kebutuhan | Versi / Catatan |
|---|---|
| **Windows** | 10/11 (tested) |
| **Google Chrome** | Terinstal & bisa dibuka manual (bukan Chromium/Edge) |
| **Python** | **3.14+** — tidak diuji di versi lain |
| **Git** | Optional, untuk clone repo (AI agent akan clone otomatis, lihat bagian **Instalasi lewat AI agent**) |
| **Akun Instagram** | Sudah login di Chrome pribadi (untuk ambil `sessionid` kalau butuh fallback) |

> **Catatan lokasi:** Aplikasi ini **secara default diinstal di drive `D:`** (`D:\IGAutoUploader`), **bukan** `C:`. Semua path di README & CLI mengikuti konvensi ini. Kalau Anda ingin letak lain, ganti path di perintah manual — prompt AI agent di bawah bisa diedit sesuai kebutuhan.
>
> **Catatan:** Phantomwright akan mengunduh Playwright & browser-nya saat `pip install phantomwright` pertama kali. Biarkan selesai.

---

## 2. Instalasi

```cmd
:: 1. Masuk ke folder proyek
cd D:\IGAutoUploader

:: 2. Buat virtual environment (pakai 'venv', BUKAN '.venv')
python -m venv venv

:: 3. Aktifkan venv
venv\Scripts\activate

:: 4. Upgrade pip & install dependency
python -m pip install --upgrade pip
pip install -r requirements.txt
```

`requirements.txt` berisi:
```text
phantomwright
Pillow
flask
```

### 2b. Instalasi lewat AI agent (opsional)

Kalau instalasi manual error (atau malas jalankan perintah satu per satu), salin prompt ini ke agen AI/harness apa pun yang bisa menjalankan perintah di komputer Anda — Claude Code, Codex, Hermes, Antigravity, Cursor, dan sejenisnya. **AI agent yang akan clone repo**, Anda tidak perlu `git clone` manual.

```text
Instalasi IGAutoUploader.

1. Clone repo:
   git clone https://github.com/BunayyaIbni/IGAutoUploader.git D:\IGAutoUploader
   (Kalau folder sudah ada, skip clone dan pastikan remote-nya:
    git -C D:\IGAutoUploader remote -v)
2. Masuk ke D:\IGAutoUploader. JANGAN pakai folder C:\Users\<user> apapun — proyek ini wajib di D:\.
3. Cek versi Python: jalankan `py -3.14 -V` (atau `python -V`). Kalau bukan 3.14+, berhenti dan laporkan — jangan coba install dengan versi lain.
4. Buat venv: `python -m venv venv` di folder proyek (nama folder harus `venv`, bukan `.venv`). Kalau venv sudah ada, pakai yang ada.
5. Upgrade pip: `venv\Scripts\python.exe -m pip install --upgrade pip`.
6. Install: `venv\Scripts\python.exe -m pip install -r requirements.txt`.
7. Verifikasi: `venv\Scripts\python.exe -c "import flask, phantomwright; print('OK')"`.
8. Laporkan versi Python, versi paket yang terpasang, dan error lengkap bila ada. Jangan simpan password/cookie/sessionid ke file mana pun, dan jangan jalankan server.py.
```

Agent akan melakukan langkah yang sama seperti instalasi manual di atas, termasuk membaca error dan memperbaikinya (misalnya mengganti interpreter yang salah). Pastikan agen bekerja di `D:\IGAutoUploader` (langkah 2), bukan di workspace default-nya.

---

## 3. Menjalankan Dashboard

```cmd
cd D:\IGAutoUploader
venv\Scripts\python.exe server.py
```

Buka browser ke: **http://127.0.0.1:8877**

> Server hanya bind ke `127.0.0.1`. Jangan ganti ke `0.0.0.0` kecuali paham risikonya.

---

## 4. Alur Kerja Pertama Kali (Fresh Install)

### 4.1 Tambah Akun
1. Di sidebar klik **Dashboard utama** (sudah aktif).
2. Klik tombol **Tambah akun** (ikon `+`) di panel akun.
3. Isi:
   - **Label akun**: nama internal (huruf/angka/`_`/`-`, max 40 char), mis. `contoh_akun`
   - **Username Instagram**: tanpa `@`, mis. `contoh.username`
4. Klik **Simpan**. Akun muncul di dropdown.

### 4.2 Login / Buat Sesi
Pilih akun di dropdown, lalu pilih salah satu:

#### A. Login Biasa (Rekomendasi)
1. Klik **Login dengan Chrome** → terbuka jendela Chrome asli dengan profil `profiles/IG_<label>/`.
2. Login manual di Instagram (masukkan user/pass, approval 2FA di ponsel, dll).
3. Tunggu log berisi `✅ Login terdeteksi — profil tersimpan, browser ditutup...`.
4. Tes reuse otomatis jalan; kalau berhasil: `✅ Reuse OK`.

#### B. Fallback Manual Session (Kalau Login Gagal / Approval Ponsel Macet)
1. Buka Chrome/Edge pribadi → https://www.instagram.com (pastikan sudah login).
2. F12 → **Application** → **Cookies** → `https://www.instagram.com`.
3. Cari baris `sessionid` → **copy Value-nya** (string panjang).
4. Di dashboard: klik **Masukkan sessionid manual** → tempel `sessionid` → klik **Verifikasi & simpan sesi**.
5. Proses import jalan, `sessionid` dibaca dari stdin, **tidak disimpan ke file**.
6. Verifikasi reuse: `✅ Reuse OK`.

> **Penting:** `sessionid` adalah kredensial. Jangan simpan di file, chat, atau Git. Dashboard hanya memakainya sekali lalu membuang.

### 4.3 Upload / Jadwal (Dashboard)
1. Pilih akun yang sudah login (badge `🟢 siap`).
2. **File**: klik area drop zone **atau** drag & drop file (foto/video, multi-file carousel).
   - Daftar file muncul di bawah; bisa hapus per file.
3. **Caption**: isi kotak teks (string mentah, jangan path file).
4. **Rasio crop**: pilih `Original` / `1:1` / `9:16` / `16:9` / `4:5` (default `Original`).
5. **Jadwal (opsional)**: klik tombol kalender → pilih tanggal (bulan berjalan) + jam 12-jam (AM/PM) → **Pakai**.
   - Validasi minimal 22 menit dari sekarang (WIB).
   - Kosongkan = upload langsung.
6. **Headless**: centang kalau mau Chrome jalan tanpa jendela.
7. Klik **Upload / Jadwalkan**.
8. Log live muncul di kotak (wrap & scroll). Badge berubah 🟡 `berjalan` → 🟢 `selesai` / 🔴 `gagal`.

### 4.4 Kalender Lokal
- Sidebar → **Kalender lokal** (`/scheduled`).
- Menampilkan bulan berjalan + daftar postingan terjadwal yang **belum lewat**.
- Jadwal yang sudah lewat **otomatis dihapus** saat buka halaman / akses API / loop ~60 detik.
- Klik item untuk lihat detail (waktu, akun, caption, file).

### 4.5 Kalender Instagram Resmi
- Sidebar → **Kalender Instagram**.
- Membuka **jendela Chrome baru** dengan profil akun yang dipilih, langsung ke `https://www.instagram.com/scheduled_content/`.
- Bukan tab baru di browser dashboard — proses terpisah, tidak ganggu upload.

---

## 5. CLI (Tanpa Dashboard)

Semua perintah dari folder proyek dengan venv aktif:

```cmd
:: Login akun
venv\Scripts\python.exe login.py --account contoh_akun

:: Import sessionid sekali pakai (stdin, tidak buat file)
echo <sessionid> | venv\Scripts\python.exe import_session.py --account contoh_akun --session-stdin

:: Upload langsung
venv\Scripts\python.exe upload.py foto.jpg video.mp4 "caption" --account contoh_akun

:: Upload carousel + jadwal
venv\Scripts\python.exe upload.py f1.jpg f2.jpg f3.mp4 "caption carousel" --schedule "2026-12-20 14:30" --ratio Original --account contoh_akun

:: Headless
venv\Scripts\python.exe upload.py test.mp4 "caption" --headless --account contoh_akun
```

Argumen `upload.py`:
| Argumen | Deskripsi |
|---|---|
| `paths` (positional, 1+) | File media; argumen terakhir **bukan file** → caption |
| `--schedule "YYYY-MM-DD HH:MM"` | Jadwal WIB (min 22 menit dari sekarang) |
| `--ratio Original\|1:1\|9:16\|16:9\|4:5` | Default `Original` |
| `--account <label>` | Label dari `accounts.json` (default `contoh_akun`) |
| `--headless` | Jalankan Chrome tanpa jendela |

---

## 6. Manajemen Sesi & Akun

| Aksi | Cara |
|---|---|
| **Hapus akun & sesi** | Dashboard → pilih akun → **Hapus akun & sesi** → konfirmasi. Menghapus folder `profiles/IG_<id>/`, entry di `accounts.json`, **dan record jadwal lokal di `scheduled.json`** untuk akun itu. Akun hilang dari daftar; untuk dipakai lagi harus ditambah ulang. |
| **Ganti akun aktif** | Pilih dropdown akun lain di dashboard. `localStorage` menyimpan pilihan. |
| **Cek apakah sesi masih valid** | Status akun div dari cookie `sessionid` di DB Chrome, bukan sekadar keberadaan file profil — "Profil tersimpan" hanya muncul setelah login benar-benar selesai. |

---

## 7. Struktur Folder Penting

```text
D:\IGAutoUploader\
├── server.py              # Flask dashboard (port 8877)
├── upload.py              # Engine upload/jadwal (CLI + dipanggil dashboard)
├── login.py               # Login manual per akun
├── import_session.py      # Import sessionid sekali pakai
├── open_scheduled.py      # Buka kalender Instagram dengan profil akun
├── account_store.py       # Registry akun (accounts.json) & path profil
├── requirements.txt
├── .gitignore
├── accounts.json          # Daftar akun (id + username) — AUTO GENERATED
├── scheduled.json         # Jadwal lokal masa depan — AUTO GENERATED
├── profiles/
│   └── IG_contoh_akun/   # Profil Chrome persisten per akun
├── uploads/
│   └── <job_id>/          # File upload + log.txt per job
└── venv/                  # Virtual environment (gitignore)
```

---

## 8. Troubleshooting Cepat

| Gejala | Penyebab Umum | Solusi |
|---|---|---|
| `Login terdeteksi` tapi reuse gagal | Cookie `sessionid` kadaluarsa / Instagram minta verifikasi ulang | Hapus sesi → login ulang / import session baru |
| `Tombol rasio crop tidak ditemukan` | Layout Instagram berubah / viewport bukan 1280×800 | Pastikan Chrome tidak di-resize/zoom; restart proses |
| `Kalender tidak bisa navigasi ke <bulan>` | Instagram menonaktifkan tombol bulan berikutnya | Dashboard sengaja dikunci bulan berjalan (mengikuti IG) |
| `Jadwal harus minimal 20 menit` | Waktu terlalu dekat dengan sekarang (WIB) | Pilih jam ≥ 22 menit dari sekarang |
| `Akun belum memiliki sesi` | Belum login / sesi dihapus | Login atau import session |
| `Job lain masih berjalan` | Hanya 1 job upload aktif pada satu waktu | Tunggu job selesai / kill proses lama |
| Upload gagal di akun private | Instagram tidak izinkan scheduled post untuk akun private | Gunakan upload langsung (tanpa `--schedule`) / ganti akun |
| Log meluber / tidak rapi | Sudah diperbaiki: `<pre>` pakai `white-space:pre-wrap` + `overflow:auto` | Update ke versi terbaru |

---

## 9. Keamanan & Privasi

- **Tidak ada** password, cookie, `sessionid`, token di `accounts.json`, `scheduled.json`, atau file plaintext permanen.
- `sessionid` hanya lewat **stdin** saat import manual → **tidak** tertulis ke `session.txt`.
- Profil Chrome di `profiles/IG_<id>/` berisi database cookie terenkripsi Chrome (`Local State` + `Cookies`). Jangan copy ke mesin lain tanpa `Local State`-nya.
- Server **hanya** bind `127.0.0.1:8877`. Tidak ada autentikasi HTTP — jangan expose ke LAN/internet.
- `.gitignore` sudah melindungi folder sensitif. Jangan `git add -A` sembarangan.

---

## 10. Lisensi & Kontribusi

Proyek pribadi, tidak untuk distribusi komersial. Gunakan pada risiko sendiri. Instagram bisa ubah UI kapan saja — heuristic klik berbasis koordinat bisa putus.

---

## 11. Changelog Ringkas

| Versi | Perubahan Utama |
|---|---|
| 2026-12-08 | Sidebar kiri, status badge warna, popup kalender+jam, drag&drop multi-file, headless toggle, open_scheduled.py (Kalender Instagram jendela terpisah), scheduled.json + kalender lokal, wrap log, login reuse friendly error |
| 2026-12-03 | Dashboard awal, caption fix, file picker, headless, multi-account, account_store, import_session, visual UI, scheduled calendar |

---

**Siap pakai.** Jalankan `venv\Scripts\python.exe server.py` lalu buka http://127.0.0.1:8877