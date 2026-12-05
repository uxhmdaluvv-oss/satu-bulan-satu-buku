"""
Satu Bulan Satu Buku - Sistem Manajemen Literasi Sekolah
Kelompok 7 | Flask + MySQL (PyMySQL)

Jalankan:  python app.py   ->  http://127.0.0.1:5000
"""
import hashlib
import io
import os
import re
import secrets
import smtplib
from datetime import date, datetime, timedelta
from email.message import EmailMessage
from functools import wraps

import pymysql
from dotenv import load_dotenv
from flask import (Flask, abort, flash, g, redirect, render_template, request,
                   send_file, session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "ganti-dengan-kunci-rahasia-anda")
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

PER_PAGE = 10
BULAN = ["", "Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli",
         "Agustus", "September", "Oktober", "November", "Desember"]
LABEL_RATING = {1: "Kurang berkesan", 2: "Biasa saja", 3: "Cukup berkesan",
                4: "Berkesan", 5: "Sangat berkesan"}


# --------------------------------------------------------------------------
# Database
# --------------------------------------------------------------------------
def get_db():
    if "db" not in g:
        g.db = pymysql.connect(
            host=os.getenv("DB_HOST", "localhost"),
            port=int(os.getenv("DB_PORT", "3306")),
            user=os.getenv("DB_USER", "root"),
            password=os.getenv("DB_PASSWORD", ""),
            database=os.getenv("DB_NAME", "satu_bulan_satu_buku"),
            charset="utf8mb4",
            cursorclass=pymysql.cursors.DictCursor,
            autocommit=False,
        )
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def q(sql, args=(), one=False):
    """SELECT -> list of dict (atau satu dict bila one=True)."""
    cur = get_db().cursor()
    cur.execute(sql, args)
    rows = cur.fetchall()
    cur.close()
    if one:
        return rows[0] if rows else None
    return list(rows)


def ex(sql, args=(), commit=True):
    """INSERT/UPDATE/DELETE -> lastrowid."""
    db = get_db()
    cur = db.cursor()
    try:
        cur.execute(sql, args)
        new_id = cur.lastrowid
        if commit:
            db.commit()
        return new_id
    except Exception:
        db.rollback()
        raise
    finally:
        cur.close()


def now():
    return datetime.now().replace(microsecond=0)


# --------------------------------------------------------------------------
# Format tanggal & filter template
# --------------------------------------------------------------------------
def to_dt(v):
    if v is None or v == "":
        return None
    if isinstance(v, datetime):
        return v
    if isinstance(v, date):
        return datetime(v.year, v.month, v.day)
    return datetime.fromisoformat(str(v))


@app.template_filter("tgl")
def f_tgl(v):  # 07 Sep 2026
    d = to_dt(v)
    return f"{d.day:02d} {BULAN[d.month][:3]} {d.year}" if d else "-"


@app.template_filter("tgl_panjang")
def f_tgl_panjang(v):  # 30 September 2026
    d = to_dt(v)
    return f"{d.day:02d} {BULAN[d.month]} {d.year}" if d else "-"


@app.template_filter("persen")
def f_persen(v):
    return f"{v:.1f}".replace(".", ",") + "%"


@app.template_filter("inisial")
def f_inisial(nama):
    p = (nama or "?").split()
    return (p[0][0] + (p[1][0] if len(p) > 1 else "")).upper()


app.jinja_env.globals["LABEL_RATING"] = LABEL_RATING


# --------------------------------------------------------------------------
# Keamanan: CSRF, login, role
# --------------------------------------------------------------------------
def csrf_token():
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_hex(16)
    return session["_csrf"]


app.jinja_env.globals["csrf_token"] = csrf_token


@app.before_request
def cek_csrf():
    if request.method == "POST":
        token = session.get("_csrf")
        if not token or not secrets.compare_digest(token, request.form.get("csrf_token", "")):
            abort(400, "Token keamanan formulir tidak valid. Muat ulang halaman lalu coba lagi.")


def login_required(role):
    def deco(fn):
        @wraps(fn)
        def wrapper(*a, **kw):
            if session.get("role") != role:
                if session.get("role"):
                    return redirect(url_for("beranda"))
                flash("Silakan masuk terlebih dahulu.", "error")
                return redirect(url_for("login"))
            return fn(*a, **kw)
        return wrapper
    return deco


def periode_aktif():
    return q("""SELECT p.*, b.judul, b.penulis FROM periode p
                JOIN buku b ON b.id_buku = p.id_buku
                WHERE p.status = 'Aktif' LIMIT 1""", one=True)


@app.context_processor
def inject_user():
    ctx = {"user": None, "periode_nav": None}
    role, uid = session.get("role"), session.get("uid")
    if role == "admin":
        ctx["user"] = q("SELECT nama, jabatan FROM admin WHERE id_admin=%s", (uid,), one=True)
        if ctx["user"]:
            ctx["user"]["sub"] = ctx["user"]["jabatan"]
    elif role == "siswa":
        ctx["user"] = q("""SELECT s.nama_siswa AS nama, k.nama_kelas AS sub FROM siswa s
                           JOIN kelas k ON k.id_kelas = s.id_kelas WHERE s.id_siswa=%s""",
                        (uid,), one=True)
    if role:
        p = q("SELECT nama_periode FROM periode WHERE status='Aktif' LIMIT 1", one=True)
        ctx["periode_nav"] = p["nama_periode"] if p else "Tidak ada periode aktif"
    return ctx


# --------------------------------------------------------------------------
# Utilitas
# --------------------------------------------------------------------------
def halaman():
    try:
        return max(1, int(request.args.get("page", 1)))
    except ValueError:
        return 1


def paginate(select_sql, count_sql, args, order_sql):
    page = halaman()
    total = q(count_sql, args, one=True)["n"]
    pages = max(1, -(-total // PER_PAGE))
    page = min(page, pages)
    rows = q(f"{select_sql} {order_sql} LIMIT %s OFFSET %s", tuple(args) + (PER_PAGE, (page - 1) * PER_PAGE))
    return {"rows": rows, "page": page, "pages": pages, "total": total,
            "first": (page - 1) * PER_PAGE + 1 if total else 0,
            "last": min(page * PER_PAGE, total)}


def statistik(id_periode):
    r = q("""SELECT COUNT(*) AS total,
                    SUM(CASE WHEN r.status='Sudah' THEN 1 ELSE 0 END) AS sudah
             FROM resensi r JOIN siswa s ON s.id_siswa = r.id_siswa
             WHERE r.id_periode=%s AND (s.status_aktif=1 OR r.status='Sudah')""",
          (id_periode,), one=True)
    total, sudah = int(r["total"] or 0), int(r["sudah"] or 0)
    return {"total": total, "sudah": sudah, "belum": total - sudah,
            "persen": round(sudah / total * 100, 1) if total else 0.0}


def rekap_periode(id_periode, status=None):
    sql = """SELECT s.nis, s.nama_siswa, k.nama_kelas, b.judul, r.status,
                    r.tanggal_kumpul, r.rating, r.id_resensi
             FROM resensi r
             JOIN siswa s ON s.id_siswa = r.id_siswa
             JOIN kelas k ON k.id_kelas = s.id_kelas
             JOIN periode p ON p.id_periode = r.id_periode
             JOIN buku b ON b.id_buku = p.id_buku
             WHERE r.id_periode=%s AND (s.status_aktif=1 OR r.status='Sudah')"""
    args = [id_periode]
    if status in ("Sudah", "Belum", "Draf"):
        sql += " AND r.status=%s"
        args.append(status)
    return q(sql + " ORDER BY k.nama_kelas, s.nama_siswa", args)


def get_or_create_kelas(nama, tingkat):
    nama = re.sub(r"\s+", " ", nama.strip().upper())
    m = re.fullmatch(r"(XII|XI|X) (IPA|IPS) \d{1,2}", nama)
    if not m:
        return None, "Format kelas harus seperti: XI IPA 1."
    if m.group(1) != tingkat:
        return None, f"Kelas {nama} tidak sesuai dengan tingkat {tingkat}."
    k = q("SELECT id_kelas FROM kelas WHERE nama_kelas=%s", (nama,), one=True)
    if k:
        return k["id_kelas"], None
    return ex("INSERT INTO kelas (nama_kelas, tingkat, jurusan) VALUES (%s,%s,%s)",
              (nama, m.group(1), m.group(2))), None


def kirim_email(tujuan, subjek, isi):
    """Kirim email bila MAIL_SERVER diisi. Return True bila terkirim."""
    server = os.getenv("MAIL_SERVER")
    if not server:
        return False
    msg = EmailMessage()
    msg["From"] = os.getenv("MAIL_FROM", os.getenv("MAIL_USER", "noreply@sekolah.id"))
    msg["To"], msg["Subject"] = tujuan, subjek
    msg.set_content(isi)
    with smtplib.SMTP(server, int(os.getenv("MAIL_PORT", "587")), timeout=15) as s:
        s.starttls()
        if os.getenv("MAIL_USER"):
            s.login(os.getenv("MAIL_USER"), os.getenv("MAIL_PASSWORD", ""))
        s.send_message(msg)
    return True


# --------------------------------------------------------------------------
# Autentikasi
# --------------------------------------------------------------------------
@app.route("/")
def beranda():
    if session.get("role") == "admin":
        return redirect(url_for("admin_dasbor"))
    if session.get("role") == "siswa":
        return redirect(url_for("murid_dasbor"))
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    role = request.values.get("role", "admin")
    if role not in ("admin", "siswa"):
        role = "admin"
    if request.method == "POST":
        ident = request.form.get("identitas", "").strip()
        sandi = request.form.get("password", "")
        if not ident or not sandi:
            flash("Email/nama pengguna dan kata sandi wajib diisi.", "error")
            return render_template("login.html", role=role)
        if role == "admin":
            u = q("SELECT id_admin AS id, password_hash, status_aktif FROM admin WHERE username=%s OR email=%s",
                  (ident, ident), one=True)
        else:
            u = q("SELECT id_siswa AS id, password_hash, status_aktif FROM siswa WHERE username=%s OR email=%s",
                  (ident, ident), one=True)
        if not u or not check_password_hash(u["password_hash"], sandi):
            flash("Email/nama pengguna atau kata sandi salah.", "error")
            return render_template("login.html", role=role), 401
        if not u["status_aktif"]:
            flash("Akun Anda nonaktif. Hubungi pembina literasi.", "error")
            return render_template("login.html", role=role), 403
        session.clear()
        session["role"], session["uid"] = role, u["id"]
        return redirect(url_for("beranda"))
    return render_template("login.html", role=role)


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("Anda telah keluar.", "success")
    return redirect(url_for("login"))


@app.route("/lupa-sandi", methods=["GET", "POST"])
def lupa_sandi():
    link = None
    if request.method == "POST":
        role = request.form.get("role", "admin")
        ident = request.form.get("identitas", "").strip()
        tabel, kolom_id = ("admin", "id_admin") if role == "admin" else ("siswa", "id_siswa")
        u = q(f"SELECT {kolom_id} AS id, email FROM {tabel} WHERE (username=%s OR email=%s) AND status_aktif=1",
              (ident, ident), one=True) if ident else None
        if u:
            token = secrets.token_urlsafe(32)
            ex(f"""INSERT INTO reset_password ({kolom_id}, token_hash, kedaluwarsa_pada, sudah_dipakai, created_at)
                   VALUES (%s,%s,%s,0,%s)""",
               (u["id"], hashlib.sha256(token.encode()).hexdigest(), now() + timedelta(minutes=30), now()))
            tautan = url_for("reset_sandi", token=token, _external=True)
            terkirim = False
            if u["email"]:
                try:
                    terkirim = kirim_email(u["email"], "Reset kata sandi - Satu Bulan Satu Buku",
                                           f"Buka tautan berikut (berlaku 30 menit):\n{tautan}")
                except Exception as e:  # SMTP gagal -> tampilkan tautan di layar
                    app.logger.warning("Gagal kirim email: %s", e)
            if not terkirim:
                link = tautan  # mode lokal/demo: tampilkan tautan di layar
        flash("Jika akun ditemukan, tautan reset kata sandi telah dibuat (berlaku 30 menit).", "success")
    return render_template("lupa_sandi.html", link=link)


@app.route("/reset/<token>", methods=["GET", "POST"])
def reset_sandi(token):
    h = hashlib.sha256(token.encode()).hexdigest()
    r = q("SELECT * FROM reset_password WHERE token_hash=%s AND sudah_dipakai=0", (h,), one=True)
    if not r or to_dt(r["kedaluwarsa_pada"]) < now():
        flash("Tautan reset tidak valid atau sudah kedaluwarsa.", "error")
        return redirect(url_for("lupa_sandi"))
    if request.method == "POST":
        baru, ulang = request.form.get("password", ""), request.form.get("ulang", "")
        if len(baru) < 6:
            flash("Kata sandi minimal 6 karakter.", "error")
        elif baru != ulang:
            flash("Konfirmasi kata sandi tidak sama.", "error")
        else:
            if r["id_admin"]:
                ex("UPDATE admin SET password_hash=%s WHERE id_admin=%s",
                   (generate_password_hash(baru), r["id_admin"]), commit=False)
            else:
                ex("UPDATE siswa SET password_hash=%s, updated_at=%s WHERE id_siswa=%s",
                   (generate_password_hash(baru), now(), r["id_siswa"]), commit=False)
            ex("UPDATE reset_password SET sudah_dipakai=1 WHERE id_reset=%s", (r["id_reset"],))
            flash("Kata sandi berhasil diubah. Silakan masuk.", "success")
            return redirect(url_for("login", role="admin" if r["id_admin"] else "siswa"))
    return render_template("reset_sandi.html", token=token)


# --------------------------------------------------------------------------
# ADMIN: dasbor
# --------------------------------------------------------------------------
@app.route("/admin/dasbor")
@login_required("admin")
def admin_dasbor():
    p = periode_aktif()
    st = statistik(p["id_periode"]) if p else None
    rekap = []
    if p:
        rekap = q("""SELECT s.nama_siswa, k.nama_kelas, b.judul, r.status, r.tanggal_kumpul
                     FROM resensi r JOIN siswa s ON s.id_siswa=r.id_siswa
                     JOIN kelas k ON k.id_kelas=s.id_kelas
                     JOIN periode pp ON pp.id_periode=r.id_periode
                     JOIN buku b ON b.id_buku=pp.id_buku
                     WHERE r.id_periode=%s AND s.status_aktif=1
                     ORDER BY s.id_siswa LIMIT 5""", (p["id_periode"],))
    total_siswa = q("SELECT COUNT(*) AS n FROM siswa WHERE status_aktif=1", one=True)["n"]
    total_buku = q("SELECT COUNT(*) AS n FROM buku WHERE status_aktif=1", one=True)["n"]
    return render_template("admin/dasbor.html", p=p, st=st, rekap=rekap,
                           total_siswa=total_siswa, total_buku=total_buku)


# --------------------------------------------------------------------------
# ADMIN: data siswa
# --------------------------------------------------------------------------
@app.route("/admin/siswa")
@login_required("admin")
def admin_siswa():
    cari = request.args.get("q", "").strip()
    jurusan = request.args.get("jurusan", "")
    tingkat = request.args.get("tingkat", "")
    where, args = ["1=1"], []
    if cari:
        where.append("(s.nama_siswa LIKE %s OR s.nis LIKE %s)")
        args += [f"%{cari}%", f"%{cari}%"]
    if jurusan in ("IPA", "IPS"):
        where.append("k.jurusan=%s"); args.append(jurusan)
    if tingkat in ("X", "XI", "XII"):
        where.append("k.tingkat=%s"); args.append(tingkat)
    w = " AND ".join(where)
    frm = "FROM siswa s JOIN kelas k ON k.id_kelas=s.id_kelas WHERE " + w
    pg = paginate("SELECT s.*, k.nama_kelas, k.tingkat " + frm, "SELECT COUNT(*) AS n " + frm,
                  args, "ORDER BY s.id_siswa")
    return render_template("admin/siswa.html", pg=pg, cari=cari, jurusan=jurusan, tingkat=tingkat)


def validasi_siswa(f, id_siswa=None):
    err = []
    nama, nis = f.get("nama_siswa", "").strip(), f.get("nis", "").strip()
    uname, sandi = f.get("username", "").strip(), f.get("password", "")
    if not nama: err.append("Nama siswa wajib diisi.")
    if not re.fullmatch(r"[0-9A-Za-z]{4,20}", nis): err.append("NIS wajib diisi (4-20 huruf/angka).")
    if not re.fullmatch(r"[A-Za-z0-9._-]{3,50}", uname): err.append("Nama pengguna 3-50 karakter (huruf, angka, titik, garis).")
    if f.get("tingkat") not in ("X", "XI", "XII"): err.append("Tingkat wajib dipilih.")
    if id_siswa is None and len(sandi) < 6: err.append("Kata sandi minimal 6 karakter.")
    if id_siswa is not None and sandi and len(sandi) < 6: err.append("Kata sandi baru minimal 6 karakter.")
    sid = id_siswa or 0
    if nis and q("SELECT 1 FROM siswa WHERE nis=%s AND id_siswa<>%s", (nis, sid), one=True):
        err.append("NIS sudah terdaftar.")
    if uname and q("SELECT 1 FROM siswa WHERE username=%s AND id_siswa<>%s", (uname, sid), one=True):
        err.append("Nama pengguna sudah dipakai.")
    return err


@app.route("/admin/siswa/tambah", methods=["GET", "POST"])
@login_required("admin")
def admin_siswa_tambah():
    f = request.form if request.method == "POST" else {}
    if request.method == "POST":
        err = validasi_siswa(f)
        if not err:
            id_kelas, e = get_or_create_kelas(f.get("kelas", ""), f.get("tingkat"))
            if e:
                err.append(e)
        if err:
            for e in err: flash(e, "error")
        else:
            sid = ex("""INSERT INTO siswa (id_kelas,nis,nama_siswa,username,password_hash,status_aktif,created_at,updated_at)
                        VALUES (%s,%s,%s,%s,%s,1,%s,%s)""",
                     (id_kelas, f["nis"].strip(), f["nama_siswa"].strip(), f["username"].strip(),
                      generate_password_hash(f["password"]), now(), now()))
            p = periode_aktif()
            if p:  # siswa baru langsung punya baris resensi di periode aktif
                ex("""INSERT INTO resensi (id_siswa,id_periode,status,created_at,updated_at)
                      VALUES (%s,%s,'Belum',%s,%s)""", (sid, p["id_periode"], now(), now()))
            flash("Siswa berhasil ditambahkan.", "success")
            return redirect(url_for("admin_siswa"))
    return render_template("admin/siswa_form.html", s=f, judul="Tambah Siswa", edit=False)


@app.route("/admin/siswa/<int:sid>/edit", methods=["GET", "POST"])
@login_required("admin")
def admin_siswa_edit(sid):
    s = q("SELECT s.*, k.nama_kelas, k.tingkat FROM siswa s JOIN kelas k ON k.id_kelas=s.id_kelas WHERE id_siswa=%s",
          (sid,), one=True)
    if not s:
        abort(404)
    if request.method == "POST":
        f = request.form
        err = validasi_siswa(f, sid)
        if not err:
            id_kelas, e = get_or_create_kelas(f.get("kelas", ""), f.get("tingkat"))
            if e:
                err.append(e)
        if err:
            for e in err: flash(e, "error")
            s = dict(f, id_siswa=sid)
        else:
            aktif = 1 if f.get("status_aktif", "1") == "1" else 0
            ex("""UPDATE siswa SET id_kelas=%s, nis=%s, nama_siswa=%s, username=%s, status_aktif=%s, updated_at=%s
                  WHERE id_siswa=%s""",
               (id_kelas, f["nis"].strip(), f["nama_siswa"].strip(), f["username"].strip(), aktif, now(), sid),
               commit=False)
            if f.get("password"):
                ex("UPDATE siswa SET password_hash=%s WHERE id_siswa=%s",
                   (generate_password_hash(f["password"]), sid), commit=False)
            get_db().commit()
            flash("Data siswa berhasil diperbarui.", "success")
            return redirect(url_for("admin_siswa"))
    else:
        s["kelas"] = s["nama_kelas"]
    return render_template("admin/siswa_form.html", s=s, judul="Edit Siswa", edit=True)


@app.route("/admin/siswa/<int:sid>/hapus", methods=["POST"])
@login_required("admin")
def admin_siswa_hapus(sid):
    s = q("SELECT nama_siswa FROM siswa WHERE id_siswa=%s", (sid,), one=True)
    if not s:
        abort(404)
    sudah = q("SELECT COUNT(*) AS n FROM resensi WHERE id_siswa=%s AND status IN ('Sudah','Draf')", (sid,), one=True)["n"]
    if sudah:
        ex("UPDATE siswa SET status_aktif=0, updated_at=%s WHERE id_siswa=%s", (now(), sid))
        flash(f"{s['nama_siswa']} sudah punya resensi, sehingga dinonaktifkan (data resensi tetap tersimpan).", "success")
    else:
        ex("DELETE FROM reset_password WHERE id_siswa=%s", (sid,), commit=False)
        ex("DELETE FROM resensi WHERE id_siswa=%s", (sid,), commit=False)
        ex("DELETE FROM siswa WHERE id_siswa=%s", (sid,))
        flash(f"Siswa {s['nama_siswa']} berhasil dihapus.", "success")
    return redirect(url_for("admin_siswa"))


# --------------------------------------------------------------------------
# ADMIN: data buku
# --------------------------------------------------------------------------
@app.route("/admin/buku")
@login_required("admin")
def admin_buku():
    cari = request.args.get("q", "").strip()
    where, args = "1=1", []
    if cari:
        where = "(b.judul LIKE %s OR b.penulis LIKE %s)"
        args = [f"%{cari}%", f"%{cari}%"]
    frm = f"FROM buku b JOIN kategori_buku c ON c.id_kategori=b.id_kategori WHERE {where}"
    pg = paginate("SELECT b.*, c.nama_kategori " + frm, "SELECT COUNT(*) AS n " + frm, args, "ORDER BY b.id_buku")
    return render_template("admin/buku.html", pg=pg, cari=cari)


def simpan_buku(id_buku=None):
    f = request.form
    judul, penulis = f.get("judul", "").strip(), f.get("penulis", "").strip()
    kat, desk = f.get("id_kategori", ""), f.get("deskripsi", "").strip()
    err = []
    if not judul: err.append("Judul buku wajib diisi.")
    if not penulis: err.append("Penulis wajib diisi.")
    if len(judul) > 150 or len(penulis) > 100: err.append("Judul maksimal 150 dan penulis maksimal 100 karakter.")
    if not kat.isdigit() or not q("SELECT 1 FROM kategori_buku WHERE id_kategori=%s", (kat,), one=True):
        err.append("Kategori wajib dipilih.")
    if judul and q("SELECT 1 FROM buku WHERE judul=%s AND penulis=%s AND id_buku<>%s", (judul, penulis, id_buku or 0), one=True):
        err.append("Buku dengan judul dan penulis yang sama sudah ada.")
    if err:
        for e in err: flash(e, "error")
        return False
    aktif = 1 if f.get("status_aktif", "1") == "1" else 0
    if id_buku:
        ex("""UPDATE buku SET id_kategori=%s, judul=%s, penulis=%s, deskripsi=%s, status_aktif=%s, updated_at=%s
              WHERE id_buku=%s""", (kat, judul, penulis, desk or None, aktif, now(), id_buku))
    else:
        ex("""INSERT INTO buku (id_kategori,judul,penulis,deskripsi,status_aktif,created_at,updated_at)
              VALUES (%s,%s,%s,%s,%s,%s,%s)""", (kat, judul, penulis, desk or None, aktif, now(), now()))
    return True


@app.route("/admin/buku/tambah", methods=["GET", "POST"])
@login_required("admin")
def admin_buku_tambah():
    if request.method == "POST" and simpan_buku():
        flash("Buku berhasil ditambahkan.", "success")
        return redirect(url_for("admin_buku"))
    kategori = q("SELECT * FROM kategori_buku ORDER BY nama_kategori")
    return render_template("admin/buku_form.html", b=request.form, kategori=kategori, judul="Tambah Buku")


@app.route("/admin/buku/<int:bid>/edit", methods=["GET", "POST"])
@login_required("admin")
def admin_buku_edit(bid):
    b = q("SELECT * FROM buku WHERE id_buku=%s", (bid,), one=True)
    if not b:
        abort(404)
    if request.method == "POST":
        if simpan_buku(bid):
            flash("Data buku berhasil diperbarui.", "success")
            return redirect(url_for("admin_buku"))
        b = request.form
    kategori = q("SELECT * FROM kategori_buku ORDER BY nama_kategori")
    return render_template("admin/buku_form.html", b=b, kategori=kategori, judul="Edit Buku")


@app.route("/admin/buku/<int:bid>/hapus", methods=["POST"])
@login_required("admin")
def admin_buku_hapus(bid):
    b = q("SELECT judul FROM buku WHERE id_buku=%s", (bid,), one=True)
    if not b:
        abort(404)
    if q("SELECT 1 FROM periode WHERE id_buku=%s LIMIT 1", (bid,), one=True):
        ex("UPDATE buku SET status_aktif=0, updated_at=%s WHERE id_buku=%s", (now(), bid))
        flash(f"Buku '{b['judul']}' pernah dipakai pada periode, sehingga dinonaktifkan (tidak dihapus).", "success")
    else:
        ex("DELETE FROM buku WHERE id_buku=%s", (bid,))
        flash(f"Buku '{b['judul']}' berhasil dihapus.", "success")
    return redirect(url_for("admin_buku"))


# --------------------------------------------------------------------------
# ADMIN: resensi
# --------------------------------------------------------------------------
@app.route("/admin/resensi")
@login_required("admin")
def admin_resensi():
    cari = request.args.get("q", "").strip()
    jurusan = request.args.get("jurusan", "")
    periode = request.args.get("periode", "")
    status = request.args.get("status", "")
    where, args = ["1=1"], []
    if cari:
        where.append("(s.nama_siswa LIKE %s OR b.judul LIKE %s)")
        args += [f"%{cari}%", f"%{cari}%"]
    if jurusan in ("IPA", "IPS"):
        where.append("k.jurusan=%s"); args.append(jurusan)
    if periode.isdigit():
        where.append("r.id_periode=%s"); args.append(int(periode))
    if status in ("Sudah", "Belum", "Draf"):
        where.append("r.status=%s"); args.append(status)
    frm = """FROM resensi r JOIN siswa s ON s.id_siswa=r.id_siswa JOIN kelas k ON k.id_kelas=s.id_kelas
             JOIN periode p ON p.id_periode=r.id_periode JOIN buku b ON b.id_buku=p.id_buku WHERE """ + " AND ".join(where)
    pg = paginate("SELECT r.*, s.nama_siswa, k.nama_kelas, b.judul, p.nama_periode " + frm,
                  "SELECT COUNT(*) AS n " + frm, args, "ORDER BY r.id_periode DESC, r.id_resensi")
    periodes = q("SELECT id_periode, nama_periode FROM periode ORDER BY tanggal_mulai DESC")
    return render_template("admin/resensi.html", pg=pg, cari=cari, jurusan=jurusan,
                           periode=periode, status=status, periodes=periodes)


@app.route("/admin/resensi/<int:rid>")
@login_required("admin")
def admin_resensi_detail(rid):
    r = q("""SELECT r.*, s.nama_siswa, k.nama_kelas, b.judul, b.penulis, p.nama_periode
             FROM resensi r JOIN siswa s ON s.id_siswa=r.id_siswa JOIN kelas k ON k.id_kelas=s.id_kelas
             JOIN periode p ON p.id_periode=r.id_periode JOIN buku b ON b.id_buku=p.id_buku
             WHERE r.id_resensi=%s""", (rid,), one=True)
    if not r:
        abort(404)
    return render_template("admin/resensi_detail.html", r=r, kembali=url_for("admin_resensi"))


# --------------------------------------------------------------------------
# ADMIN: periode
# --------------------------------------------------------------------------
@app.route("/admin/periode")
@login_required("admin")
def admin_periode():
    p = periode_aktif()
    st = statistik(p["id_periode"]) if p else None
    lama = q("""SELECT * FROM periode WHERE status='Selesai' ORDER BY tanggal_mulai DESC""")
    return render_template("admin/periode.html", p=p, st=st, lama=lama)


@app.route("/admin/periode/tambah", methods=["GET", "POST"])
@login_required("admin")
def admin_periode_tambah():
    buku = q("SELECT id_buku, judul, penulis FROM buku WHERE status_aktif=1 ORDER BY judul")
    f = request.form if request.method == "POST" else {}
    if request.method == "POST":
        nama = f.get("nama_periode", "").strip()
        mulai, selesai, id_buku = f.get("tanggal_mulai", ""), f.get("tanggal_selesai", ""), f.get("id_buku", "")
        err = []
        if periode_aktif():
            err.append("Masih ada periode aktif. Tutup periode tersebut terlebih dahulu.")
        if not nama or len(nama) > 30: err.append("Nama periode wajib diisi (maksimal 30 karakter).")
        try:
            d1, d2 = date.fromisoformat(mulai), date.fromisoformat(selesai)
            if d2 < d1: err.append("Tanggal tutup tidak boleh sebelum tanggal mulai.")
        except ValueError:
            err.append("Tanggal mulai dan tanggal tutup wajib diisi.")
        if not id_buku.isdigit() or not q("SELECT 1 FROM buku WHERE id_buku=%s AND status_aktif=1", (id_buku,), one=True):
            err.append("Buku yang digunakan wajib dipilih.")
        if nama and q("SELECT 1 FROM periode WHERE nama_periode=%s", (nama,), one=True):
            err.append("Nama periode sudah ada.")
        if err:
            for e in err: flash(e, "error")
        else:
            db = get_db()
            try:
                pid = ex("""INSERT INTO periode (id_buku,nama_periode,tanggal_mulai,tanggal_selesai,status)
                            VALUES (%s,%s,%s,%s,'Aktif')""", (id_buku, nama, mulai, selesai), commit=False)
                ex("""INSERT INTO resensi (id_siswa,id_periode,status,created_at,updated_at)
                      SELECT id_siswa, %s, 'Belum', %s, %s FROM siswa WHERE status_aktif=1""",
                   (pid, now(), now()), commit=False)
                db.commit()
            except Exception:
                db.rollback()
                raise
            n = q("SELECT COUNT(*) AS n FROM resensi WHERE id_periode=%s", (pid,), one=True)["n"]
            flash(f"Periode {nama} dibuka. {n} baris resensi dibuat untuk siswa aktif.", "success")
            return redirect(url_for("admin_periode"))
    return render_template("admin/periode_form.html", f=f, buku=buku)


@app.route("/admin/periode/<int:pid>/tutup", methods=["POST"])
@login_required("admin")
def admin_periode_tutup(pid):
    p = q("SELECT nama_periode FROM periode WHERE id_periode=%s AND status='Aktif'", (pid,), one=True)
    if not p:
        abort(404)
    ex("UPDATE periode SET status='Selesai' WHERE id_periode=%s", (pid,))
    flash(f"Periode {p['nama_periode']} ditutup.", "success")
    return redirect(url_for("admin_periode"))


@app.route("/admin/periode/<int:pid>/rekap")
@login_required("admin")
def admin_periode_rekap(pid):
    p = q("SELECT p.*, b.judul, b.penulis FROM periode p JOIN buku b ON b.id_buku=p.id_buku WHERE id_periode=%s",
          (pid,), one=True)
    if not p:
        abort(404)
    status = request.args.get("status", "")
    return render_template("admin/periode_rekap.html", p=p, st=statistik(pid),
                           rows=rekap_periode(pid, status), status=status)


# --------------------------------------------------------------------------
# ADMIN: laporan + ekspor
# --------------------------------------------------------------------------
@app.route("/admin/laporan")
@login_required("admin")
def admin_laporan():
    periodes = q("SELECT id_periode, nama_periode FROM periode ORDER BY tanggal_mulai DESC")
    pid = request.args.get("periode", "")
    if not pid.isdigit():
        a = periode_aktif()
        pid = a["id_periode"] if a else (periodes[0]["id_periode"] if periodes else None)
    p = q("SELECT * FROM periode WHERE id_periode=%s", (pid,), one=True) if pid else None
    st = statistik(p["id_periode"]) if p else None
    return render_template("admin/laporan.html", periodes=periodes, p=p, st=st)


@app.route("/admin/laporan/<int:pid>/ekspor")
@login_required("admin")
def admin_laporan_ekspor(pid):
    p = q("SELECT p.*, b.judul FROM periode p JOIN buku b ON b.id_buku=p.id_buku WHERE id_periode=%s", (pid,), one=True)
    if not p:
        abort(404)
    fmt = request.args.get("format", "xlsx")
    rows = rekap_periode(pid)
    st = statistik(pid)
    nama_file = "laporan_" + re.sub(r"[^A-Za-z0-9]+", "_", p["nama_periode"]).strip("_").lower()
    kepala = ["No", "NIS", "Nama Siswa", "Kelas", "Judul Buku", "Status", "Tanggal Kumpul", "Rating"]
    data = [[i, r["nis"], r["nama_siswa"], r["nama_kelas"], r["judul"], r["status"],
             f_tgl(r["tanggal_kumpul"]) if r["tanggal_kumpul"] else "-", r["rating"] or "-"]
            for i, r in enumerate(rows, 1)]
    if fmt == "pdf":
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4, landscape
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
        buf = io.BytesIO()
        doc = SimpleDocTemplate(buf, pagesize=landscape(A4), title=f"Laporan {p['nama_periode']}")
        ss = getSampleStyleSheet()
        tbl = Table([kepala] + data, repeatRows=1)
        tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#17375e")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f3f6fa")]),
        ]))
        doc.build([
            Paragraph(f"Laporan Kegiatan Satu Bulan Satu Buku - {p['nama_periode']}", ss["Title"]),
            Paragraph(f"Buku: {p['judul']} | Total siswa: {st['total']} | Sudah: {st['sudah']} | "
                      f"Belum: {st['belum']} | Pengumpulan: {f_persen(st['persen'])}", ss["Normal"]),
            Spacer(1, 12), tbl])
        buf.seek(0)
        return send_file(buf, mimetype="application/pdf", as_attachment=True, download_name=nama_file + ".pdf")
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    wb = Workbook()
    ws = wb.active
    ws.title = "Laporan"
    ws.append([f"Laporan Kegiatan Satu Bulan Satu Buku - {p['nama_periode']}"])
    ws.append([f"Buku: {p['judul']}", f"Total: {st['total']}", f"Sudah: {st['sudah']}",
               f"Belum: {st['belum']}", f"Pengumpulan: {f_persen(st['persen'])}"])
    ws.append([])
    ws.append(kepala)
    for c in ws[4]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="17375E")
    for row in data:
        ws.append(row)
    for kol, lebar in zip("ABCDEFGH", (5, 12, 26, 12, 26, 10, 16, 8)):
        ws.column_dimensions[kol].width = lebar
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return send_file(buf, as_attachment=True, download_name=nama_file + ".xlsx",
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


@app.route("/admin/bantuan")
@login_required("admin")
def admin_bantuan():
    return render_template("admin/bantuan.html")


# --------------------------------------------------------------------------
# MURID
# --------------------------------------------------------------------------
def murid_ini():
    return q("""SELECT s.*, k.nama_kelas FROM siswa s JOIN kelas k ON k.id_kelas=s.id_kelas
                WHERE s.id_siswa=%s""", (session["uid"],), one=True)


def resensi_aktif_saya(p):
    """Baris resensi siswa pada periode aktif; dibuat bila belum ada."""
    r = q("SELECT * FROM resensi WHERE id_siswa=%s AND id_periode=%s", (session["uid"], p["id_periode"]), one=True)
    if not r:
        ex("""INSERT INTO resensi (id_siswa,id_periode,status,created_at,updated_at)
              VALUES (%s,%s,'Belum',%s,%s)""", (session["uid"], p["id_periode"], now(), now()))
        r = q("SELECT * FROM resensi WHERE id_siswa=%s AND id_periode=%s", (session["uid"], p["id_periode"]), one=True)
    return r


@app.route("/murid/dasbor")
@login_required("siswa")
def murid_dasbor():
    m = murid_ini()
    p = periode_aktif()
    r = resensi_aktif_saya(p) if p else None
    dibaca = q("SELECT COUNT(*) AS n FROM resensi WHERE id_siswa=%s AND status='Sudah'", (m["id_siswa"],), one=True)["n"]
    return render_template("murid/dasbor.html", m=m, p=p, r=r, dibaca=dibaca)


@app.route("/murid/kegiatan")
@login_required("siswa")
def murid_kegiatan():
    p = periode_aktif()
    r = resensi_aktif_saya(p) if p else None
    return render_template("murid/kegiatan.html", p=p, r=r)


@app.route("/murid/tulis", methods=["GET", "POST"])
@login_required("siswa")
def murid_tulis():
    p = periode_aktif()
    if not p:
        flash("Belum ada periode kegiatan yang aktif.", "error")
        return redirect(url_for("murid_dasbor"))
    r = resensi_aktif_saya(p)
    if r["status"] == "Sudah":
        flash("Resensi periode ini sudah dikirim dan tidak dapat diubah.", "success")
        return redirect(url_for("murid_detail", rid=r["id_resensi"]))
    if request.method == "POST":
        aksi = request.form.get("aksi", "draf")
        judul = request.form.get("judul_resensi", "").strip()
        isi = request.form.get("isi_resensi", "").strip()
        rating = request.form.get("rating", "")
        rating = int(rating) if rating in ("1", "2", "3", "4", "5") else None
        err = []
        if len(judul) > 200: err.append("Judul resensi maksimal 200 karakter.")
        if aksi == "kirim":
            if not judul: err.append("Judul resensi wajib diisi.")
            if len(isi) < 30: err.append("Isi resensi minimal 30 karakter.")
            if rating is None: err.append("Pilih kesan terhadap buku (1-5 bintang).")
        elif not (judul or isi or rating):
            err.append("Tidak ada yang disimpan. Isi minimal satu kolom.")
        if err:
            for e in err: flash(e, "error")
            r = dict(r, judul_resensi=judul, isi_resensi=isi, rating=rating)
        else:
            status = "Sudah" if aksi == "kirim" else "Draf"
            ex("""UPDATE resensi SET judul_resensi=%s, isi_resensi=%s, rating=%s, status=%s,
                  tanggal_kumpul=%s, updated_at=%s WHERE id_resensi=%s AND id_siswa=%s""",
               (judul or None, isi or None, rating, status, now() if status == "Sudah" else None,
                now(), r["id_resensi"], session["uid"]))
            if status == "Sudah":
                flash("Resensi berhasil dikirim. Terima kasih!", "success")
                return redirect(url_for("murid_detail", rid=r["id_resensi"]))
            flash("Draf resensi tersimpan.", "success")
            return redirect(url_for("murid_tulis"))
    return render_template("murid/tulis.html", p=p, r=r)


@app.route("/murid/riwayat")
@login_required("siswa")
def murid_riwayat():
    rows = q("""SELECT r.id_resensi, r.tanggal_kumpul, r.status, p.nama_periode, b.judul
                FROM resensi r JOIN periode p ON p.id_periode=r.id_periode JOIN buku b ON b.id_buku=p.id_buku
                WHERE r.id_siswa=%s AND r.status='Sudah' ORDER BY p.tanggal_mulai DESC""", (session["uid"],))
    return render_template("murid/riwayat.html", rows=rows)


@app.route("/murid/resensi/<int:rid>")
@login_required("siswa")
def murid_detail(rid):
    r = q("""SELECT r.*, s.nama_siswa, k.nama_kelas, b.judul, b.penulis, p.nama_periode
             FROM resensi r JOIN siswa s ON s.id_siswa=r.id_siswa JOIN kelas k ON k.id_kelas=s.id_kelas
             JOIN periode p ON p.id_periode=r.id_periode JOIN buku b ON b.id_buku=p.id_buku
             WHERE r.id_resensi=%s AND r.id_siswa=%s""", (rid, session["uid"]), one=True)
    if not r:
        abort(404)  # resensi milik siswa lain tidak boleh dibuka
    return render_template("murid/detail.html", r=r)


@app.route("/murid/profil", methods=["GET", "POST"])
@login_required("siswa")
def murid_profil():
    m = murid_ini()
    if request.method == "POST":
        f = request.form
        nama, uname = f.get("nama_siswa", "").strip(), f.get("username", "").strip()
        email, sandi = f.get("email", "").strip(), f.get("password", "")
        err = []
        if not nama: err.append("Nama lengkap wajib diisi.")
        if not re.fullmatch(r"[A-Za-z0-9._-]{3,50}", uname): err.append("Nama pengguna 3-50 karakter (huruf, angka, titik, garis).")
        if email and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email): err.append("Format email tidak valid.")
        if sandi and len(sandi) < 6: err.append("Kata sandi baru minimal 6 karakter.")
        if uname and q("SELECT 1 FROM siswa WHERE username=%s AND id_siswa<>%s", (uname, m["id_siswa"]), one=True):
            err.append("Nama pengguna sudah dipakai.")
        if email and q("SELECT 1 FROM siswa WHERE email=%s AND id_siswa<>%s", (email, m["id_siswa"]), one=True):
            err.append("Email sudah dipakai akun lain.")
        if err:
            for e in err: flash(e, "error")
            m = dict(m, nama_siswa=nama, username=uname, email=email)
        else:
            ex("UPDATE siswa SET nama_siswa=%s, username=%s, email=%s, updated_at=%s WHERE id_siswa=%s",
               (nama, uname, email or None, now(), m["id_siswa"]), commit=False)
            if sandi:
                ex("UPDATE siswa SET password_hash=%s WHERE id_siswa=%s",
                   (generate_password_hash(sandi), m["id_siswa"]), commit=False)
            get_db().commit()
            flash("Perubahan profil tersimpan.", "success")
            return redirect(url_for("murid_profil"))
    return render_template("murid/profil.html", m=m)


@app.errorhandler(404)
def err404(_e):
    return render_template("404.html"), 404


@app.errorhandler(400)
def err400(e):
    return render_template("404.html", pesan=getattr(e, "description", "Permintaan tidak valid."), kode=400), 400


if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG", "1") == "1")
