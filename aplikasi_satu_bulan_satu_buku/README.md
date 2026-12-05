# Satu Bulan Satu Buku

Sistem manajemen literasi sekolah (Flask + MySQL). Dua peran: **Admin (pembina/guru)** dan **Murid (siswa)**.
Dibuat oleh Kelompok 7: Nur Faradila Insania (G1F02510008), Ditha Natasya (G1F02510022), Sakinaturrosyida (G1F02510036).

## Struktur folder
```
aplikasi_satu_bulan_satu_buku/
├── app.py              # aplikasi Flask (semua route)
├── requirements.txt    # daftar library
├── .env.example        # contoh konfigurasi (salin jadi .env)
├── .gitignore
├── README.md
├── database/
│   ├── schema.sql      # pembuatan database + 8 tabel
│   └── seed.sql        # data contoh + akun demo
├── templates/          # halaman HTML (Jinja2): login, admin/, murid/
└── static/             # css/style.css, js/app.js
```

## Cara menjalankan
1. Pasang **Python 3.10+** dan **MySQL** (XAMPP / MySQL Server).
2. Buka folder ini di VS Code, lalu di terminal:
   ```
   python -m venv venv
   venv\Scripts\activate          (Windows)   |   source venv/bin/activate  (Mac/Linux)
   pip install -r requirements.txt
   ```
3. Buat database: buka MySQL (phpMyAdmin / Workbench / terminal) lalu jalankan berurutan
   `database/schema.sql` kemudian `database/seed.sql`. Lewat terminal:
   ```
   mysql -u root -p < database/schema.sql
   mysql -u root -p < database/seed.sql
   ```
4. Salin `.env.example` menjadi `.env`, isi `DB_USER`, `DB_PASSWORD`, dan `SECRET_KEY`.
5. Jalankan `python app.py` lalu buka http://127.0.0.1:5000

## Akun demo
| Peran | Nama pengguna | Kata sandi |
|---|---|---|
| Pembina / Guru | `ditha` | `admin123` |
| Murid / Siswa | `aisyah.putri` (juga `bima.sakti`, `citra.lestari`, ...) | `murid123` |

Ganti kata sandi demo sebelum dipakai sungguhan.

## Fitur
- **Login 2 peran**, lupa/reset kata sandi (tautan 30 menit; tampil di layar bila email belum diatur).
- **Admin**: dasbor, CRUD siswa & buku (cari, filter, paginasi), buka/tutup periode (resensi "Belum" otomatis dibuat untuk semua siswa aktif), pantau resensi, rekap per periode, laporan + ekspor **Excel/PDF**.
- **Murid**: dasbor, kegiatan saya, tulis resensi (simpan draf / kirim, rating 1-5), riwayat, detail, profil.

## Aturan bisnis
Satu periode = satu buku; hanya satu periode berstatus Aktif; satu siswa satu resensi per periode;
resensi yang sudah dikirim tidak dapat diubah; siswa/buku yang sudah punya data terkait dinonaktifkan, bukan dihapus.

## Keamanan
Kata sandi di-hash (Werkzeug), query memakai parameter (anti SQL injection), token CSRF di semua form POST,
Jinja2 meng-escape output otomatis, murid hanya bisa membuka resensinya sendiri.
