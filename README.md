# Bot YouTube Shorts "Fakta Unik"

Video dibuat dalam **bahasa Inggris** (naskah, suara, judul, deskripsi) supaya penontonnya global. Pesan Telegram dan laporan tetap bahasa Indonesia.

Setiap hari pukul **12:00 WIB** GitHub Actions menjalankan 5 "karyawan AI". Video dikirim ke **Telegram** kamu dengan tombol **✅ Setujui / 🔁 Buat ulang / ⏭ Lewati**. Hanya video yang kamu setujui yang diunggah, dan tayang di jam ramai penonton Amerika: **13:00 New York = 01:00 WIB** (00:00 WIB saat musim panas AS, otomatis ikut pergantian jam).

## Alur persetujuan
1. 12:00 WIB: Rara, Nara, Sora, dan Edo membuat video. Pratinjaunya dikirim ke Telegram.
2. Tonton di HP, lalu:
   - **✅ Setujui**: dalam ±10 menit Uli mengunggah, dan video dijadwalkan tayang 13:00 New York berikutnya (01:00 WIB dini hari).
   - **🔁 Buat ulang**: tim membuat versi baru (topik berbeda). Mau arahan khusus? Ketik catatan di chat bot dulu (mis. "topiknya soal makanan" atau "pilihan kuisnya kurang menantang"), lalu tekan Buat ulang. Maksimal 3 versi per hari.
   - **⏭ Lewati**: hari itu tidak posting.
3. 18:00 WIB ada pengingat kalau belum dijawab. Lewat 23:00 tanpa persetujuan, video hari itu batal.

Tidak ada video yang terunggah tanpa persetujuanmu. Kalau suatu saat mau otomatis penuh, isi Variable `WAJIB_PERSETUJUAN` = `false`.

| Karyawan | File | Tugas |
|---|---|---|
| Rara (riset) | `bot/riset.py` | Memilih kategori acak (atau kategori favorit penonton), mencari 1 fakta unik dari hal sederhana, memverifikasi lewat web search, mencatat sumber. Topik lama tidak diulang (`data/history.json`). |
| Nara (naskah) | `bot/naskah.py` | Menulis naskah 65–85 detik (minimal 1 menit) yang dipecah jadi 12–16 adegan. Tiap adegan punya narasi + deskripsi gambar yang memperlihatkan isi narasinya. Juga judul, deskripsi, tag, hashtag. |
| Sora (suara) | `bot/suara.py` | Membacakan naskah dengan suara bahasa Inggris (`en-US-AndrewNeural`, Microsoft Edge TTS, gratis). Kecepatan dan nada suara bisa berubah sesuai pola yang dipelajari. |
| Edo (editor) | `bot/editor.py`, `bot/gambar.py` | Membuat 1 ilustrasi AI per adegan, menganimasikannya (zoom/geser pelan), menyambung dengan transisi halus, menambah teks narasi yang menyala kata per kata, progress bar, efek suara, musik latar opsional (`assets/music.mp3`). |
| Uli (upload) | `bot/upload.py` | Mengunggah lewat YouTube Data API v3, dijadwalkan tayang 13:00 waktu New York (01:00 WIB). |

Setiap langkah menulis `docs/status.json`, yang dibaca dashboard 3D di `docs/index.html` (GitHub Pages).

## Belajar harian dari Shorts yang lagi ramai (06:00 WIB)
Setiap pagi `bot/tren.py` mencari Shorts yang paling cepat naik dalam 48 jam terakhir (YouTube Data API, ±320 unit kuota),
lalu Claude membedah judul, durasi, deskripsi, komentar teratas, dan thumbnail-nya. Hasilnya **1 pola baru untuk tiap karyawan**:

| Karyawan | Contoh pola yang dipelajari | Cara dipakai |
|---|---|---|
| Rara | sudut topik yang lagi naik | masuk ke prompt riset |
| Nara | rumus hook, struktur cerita | masuk ke prompt naskah |
| Sora | tempo & energi suara | mengubah kecepatan (-10% s/d +25%) dan nada suara |
| Edo | gaya visual, warna, komposisi | arahan visual ke Nara + tambahan gaya gambar |
| Uli | format judul, deskripsi, hashtag | masuk ke prompt naskah (Nara yang menulis judul) |

Video jam 12:00 hari itu **wajib mencoba** pola baru tersebut. Tim hanya belajar **pola**, tidak pernah menyalin naskah, footage, suara, atau judul orang (itu bisa kena copyright strike dan ditandai "reused content"). Semua pola tersimpan di **buku pola** (`data/pola.json`, versi mudah dibaca `data/POLA.md`) dengan status 🆕 baru → 🧪 dicoba → ✅ terbukti / ❌ gagal. Sesi belajar mingguan menilai tiap pola dari retensi video kita sendiri: yang terbukti dipakai terus, yang gagal dibuang. Laporannya dikirim ke Telegram tiap pagi; ketik `/pola` untuk melihat buku pola.

Biaya tambahan: ±1 panggilan Claude per hari (±Rp 2–5 rb).

## Tim yang terus belajar
Rara dan Nara membaca **memori tim** (`data/pelajaran.json`, versi mudah dibaca: `data/PELAJARAN.md`) setiap kali membuat video. Memori ini diisi dari dua sumber:

1. **Kamu, lewat Telegram**
   - `/aturan <teks>`: aturan permanen yang langsung berlaku di semua video, misalnya `/aturan jangan bahas topik horor`.
   - `/aturan` untuk melihat daftar, `/hapus <nomor>` untuk menghapus, `/pelajaran` untuk melihat hasil belajar.
   - Setiap catatan revisi, Buat ulang, Lewati, dan Setujui dicatat (`data/masukan.json`) sebagai bahan belajar.
2. **Sesi belajar mingguan (Minggu 09:00 WIB)**: membaca data YouTube 30 video terakhir (views, berapa lama ditonton, persentase ditonton, subscriber baru, komentar teratas) plus masukanmu. Claude lalu merangkum apa yang berhasil dan apa yang kurang, memperbarui arahan untuk Rara dan Nara, dan menentukan kategori topik favorit penonton (Rara memilihnya ±50% dari waktu). Ringkasannya dikirim ke Telegram dan tampil di dashboard.

Semakin banyak video yang tayang dan semakin sering kamu memberi masukan, semakin tajam arahannya. Pada minggu-minggu awal datanya masih sedikit, jadi pelajarannya masih bersifat dugaan.

## Setup (sekali saja, ±30 menit)

### 1. Buat repo GitHub
Buat repo baru, lalu upload semua isi folder ini. Pilih **Public** kalau mau dashboard gratis di GitHub Pages (Pages untuk repo private butuh GitHub berbayar). Kunci API tetap aman karena disimpan di Secrets, bukan di kode.

### 2. Kunci API
| Secret | Dari mana | Biaya |
|---|---|---|
| `ANTHROPIC_API_KEY` | platform.claude.com → API Keys | ±Rp 4.000–6.000 per video (±Rp 150 rb/bulan) |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | Langkah 2b | Gratis |
| `REPLICATE_API_TOKEN` (opsional) | replicate.com, lalu isi Variable `IMAGE_PROVIDER` = `replicate`. Lebih stabil daripada versi gratis | ±Rp 700 per video |
| `PEXELS_API_KEY` | pexels.com/api (opsional, cadangan bila gambar AI gagal) | Gratis |
| `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN` | Langkah 3 | Gratis |

Masukkan di repo: **Settings → Secrets and variables → Actions → New repository secret**.

### 2b. Bot Telegram untuk persetujuan (3 menit)
1. Di Telegram, cari **@BotFather** → kirim `/newbot` → beri nama (mis. "Tim Shorts Abet") → salin **token**.
2. Buka bot barumu, tekan Start, kirim pesan "halo".
3. Di laptop: `pip install requests` lalu `python scripts/telegram_chat_id.py <TOKEN>` → salin angka **TELEGRAM_CHAT_ID**.

### 3. Akses YouTube
1. Buka console.cloud.google.com, buat project baru.
2. **APIs & Services → Library** → aktifkan **YouTube Data API v3** dan **YouTube Analytics API** (yang kedua untuk sesi belajar).
3. **OAuth consent screen** → External → isi nama aplikasi & email → tambahkan email kamu di **Test users**. Lalu klik **Publish app** (kalau tetap "Testing", token kedaluwarsa tiap 7 hari).
4. **Credentials → Create credentials → OAuth client ID → Desktop app** → unduh JSON, simpan sebagai `client_secret.json` di folder ini.
5. Di laptop: `pip install google-auth-oauthlib` lalu `python scripts/get_refresh_token.py`. Login dengan akun pemilik channel. Salin 3 nilai yang muncul ke GitHub Secrets. (Kalau kamu sudah pernah menjalankan skrip ini sebelum fitur belajar ditambahkan, jalankan sekali lagi supaya izin Analytics ikut masuk, lalu ganti `YT_REFRESH_TOKEN`. Tanpa itu bot tetap jalan, hanya sesi belajarnya memakai data views/likes/komentar saja.)

> **Penting:** project Google baru yang belum diaudit membuat semua video ter-upload sebagai **private** dan terkunci. Ajukan audit gratis di formulir "YouTube API Services - Audit and Quota Extension". Sampai lolos, video tetap terunggah tiap hari dan bisa kamu publikasikan manual dari YouTube Studio.

### 4. Nyalakan dashboard
**Settings → Pages → Deploy from a branch → `main` / `docs`**. Dashboard ada di `https://<user>.github.io/<repo>/`.

### 5. Uji coba
**Actions → Buat video harian → Run workflow**. Biarkan "Uji saja" tidak dicentang untuk mencoba alur lengkap: video akan masuk ke Telegram kamu. Centang "Uji saja" kalau hanya ingin mengecek video tanpa Telegram dan tanpa upload. Video hasilnya bisa diunduh dari bagian *Artifacts*.

## Gambar ilustrasi
Secara bawaan gambar dibuat gratis lewat **Pollinations** (tanpa kunci). Karena gratis, kadang lambat atau gagal. Kalau satu gambar gagal, Edo memakai foto stok Pexels untuk adegan itu, lalu latar warna polos bila Pexels juga gagal. Supaya lebih stabil, pakai Replicate (lihat tabel kunci). Gaya gambar bisa diubah lewat Variable `IMAGE_STYLE` (bahasa Inggris), bawaan: kartun vektor 2D ala video edukasi; contoh lain `vibrant 3D cartoon, animated movie style, no text`.

## Video AI bergerak (opsional, berbayar)

Bawaan: gambar diam + gerakan zoom/geser (gratis). Untuk animasi yang benar-benar bergerak,
tiap ilustrasi dihidupkan jadi klip ~5 detik lewat model image-to-video di Replicate.

1. Simpan secret `REPLICATE_API_TOKEN` (dari replicate.com > Account > API tokens, isi saldo dulu).
2. Tambah **Variable** (bukan secret) `VIDEO_MODE` = `ai`.
3. Opsional: `VIDEO_RESOLUSI` = `480p` (bawaan, termurah) atau `720p`; `VIDEO_AI_MAKS` = batas adegan per video;
   `VIDEO_MODEL` = model lain (bawaan `wan-video/wan-2.2-i2v-fast`).

Adegan yang gagal otomatis kembali ke gambar diam. Matikan lagi dengan menghapus `VIDEO_MODE`.

## Mengubah pengaturan
Di **Settings → Secrets and variables → Actions → Variables**:
- `YT_PUBLISH_TIME_AS` – jam tayang waktu New York (default `13:00`, siang di pantai timur AS dan 10:00 di pantai barat). Isi `YT_PUBLISH_TIME` (jam WIB, mis. `19:00`) hanya kalau mau kembali pakai jam WIB tetap; kalau terisi, nilai ini yang dipakai. Video dibuat jam 12:00 WIB (`cron` di `.github/workflows/buat-video.yml`, pakai UTC = WIB − 7).
- `TTS_VOICE` – bawaan `en-US-AndrewNeural` (pria). Alternatif: `en-US-BrianNeural`, `en-US-AvaNeural` (wanita), `en-GB-RyanNeural` (Inggris British). **Kalau dulu kamu sempat mengisi Variable ini dengan suara Indonesia, hapus atau ganti.**
- `YT_LANG` – bahasa video di metadata YouTube (bawaan `en`).

## Uji di komputer sendiri
```bash
pip install -r requirements.txt   # perlu ffmpeg terpasang
python -m bot.main --sample --dry-run --silent-audio   # tanpa API apa pun
python -m bot.main --dry-run                           # pakai Claude + TTS, tanpa upload
```

## Catatan
- Kuota YouTube API: 1 upload ≈ 1.600 dari 10.000 unit/hari, aman.
- Video ditandai "konten sintetis" (suara AI) sesuai kebijakan YouTube.
- Edge TTS adalah layanan tidak resmi; kalau suatu saat berhenti, `bot/suara.py` bisa diganti ke ElevenLabs atau Google TTS.
