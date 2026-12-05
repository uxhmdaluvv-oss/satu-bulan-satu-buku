-- Data awal / contoh. Akun demo: admin -> ditha / admin123 ; murid -> aisyah.putri / murid123
USE satu_bulan_satu_buku;
INSERT INTO kategori_buku (nama_kategori) VALUES ('Novel'),('Non Fiksi');
INSERT INTO admin (nama,username,email,password_hash,jabatan) VALUES ('Ditha','ditha','ditha@sekolah.id','scrypt:32768:8:1$tX4DDYZTt0ouqg6m$9b06c32b83a836a0cba9524af0746468542e9f7bdfa0f5f254c882db77db8ed8f7c47b68fa87a4b95e1214cda95db7205feb75f6e2b7bb15f8ff02a3c49cc411','Pembina Literasi');
INSERT INTO kelas (nama_kelas,tingkat,jurusan) VALUES ('X IPA 1','X','IPA'),('XI IPA 1','XI','IPA'),('XI IPS 2','XI','IPS'),('XI IPS 3','XI','IPS'),('XII IPA 1','XII','IPA'),('XII IPS 2','XII','IPS');
INSERT INTO siswa (id_kelas,nis,nama_siswa,username,email,password_hash) VALUES
(2,'20260101','Aisyah Putri','aisyah.putri','aisyah.putri@sekolah.id','scrypt:32768:8:1$nM7cJ20fd1r5rS0V$ce5a63cd32e7bfc2f0b84ad79d10af423cb9621b3468f577dd6c11f3e14db9e64dd0637fb878eb3a18472dbe1f32ebb03f1e7896548fd0842ebf969839ff085f'),
(3,'20260102','Bima Sakti','bima.sakti','bima.sakti@sekolah.id','scrypt:32768:8:1$nM7cJ20fd1r5rS0V$ce5a63cd32e7bfc2f0b84ad79d10af423cb9621b3468f577dd6c11f3e14db9e64dd0637fb878eb3a18472dbe1f32ebb03f1e7896548fd0842ebf969839ff085f'),
(5,'20260103','Citra Lestari','citra.lestari',NULL,'scrypt:32768:8:1$nM7cJ20fd1r5rS0V$ce5a63cd32e7bfc2f0b84ad79d10af423cb9621b3468f577dd6c11f3e14db9e64dd0637fb878eb3a18472dbe1f32ebb03f1e7896548fd0842ebf969839ff085f'),
(6,'20260104','Dafa Pratama','dafa.pratama',NULL,'scrypt:32768:8:1$nM7cJ20fd1r5rS0V$ce5a63cd32e7bfc2f0b84ad79d10af423cb9621b3468f577dd6c11f3e14db9e64dd0637fb878eb3a18472dbe1f32ebb03f1e7896548fd0842ebf969839ff085f'),
(4,'20260105','Elisa Nur','elisa.nur',NULL,'scrypt:32768:8:1$nM7cJ20fd1r5rS0V$ce5a63cd32e7bfc2f0b84ad79d10af423cb9621b3468f577dd6c11f3e14db9e64dd0637fb878eb3a18472dbe1f32ebb03f1e7896548fd0842ebf969839ff085f'),
(1,'20260106','Farhan Akbar','farhan.akbar',NULL,'scrypt:32768:8:1$nM7cJ20fd1r5rS0V$ce5a63cd32e7bfc2f0b84ad79d10af423cb9621b3468f577dd6c11f3e14db9e64dd0637fb878eb3a18472dbe1f32ebb03f1e7896548fd0842ebf969839ff085f');
INSERT INTO buku (id_kategori,judul,penulis,deskripsi) VALUES
(1,'Laut Bercerita','Leila S. Chudori','Novel tentang aktivis mahasiswa pada masa Orde Baru.'),
(2,'Filosofi Teras','Henry Manampiring','Pengantar filosofi Stoa untuk kehidupan modern.'),
(2,'Atomic Habits','James Clear','Cara membangun kebiasaan kecil yang berdampak besar.'),
(1,'Pulang','Leila S. Chudori','Novel tentang eksil politik Indonesia di Paris.'),
(2,'Kisah Tanah Jawa','Simpleman','Kumpulan kisah dan cerita rakyat tanah Jawa.');
INSERT INTO periode (id_buku,nama_periode,tanggal_mulai,tanggal_selesai,status) VALUES
(4,'Juli 2026','2026-07-01','2026-07-31','Selesai'),
(2,'Agustus 2026','2026-08-01','2026-08-31','Selesai'),
(1,'September 2026','2026-09-01','2026-09-30','Aktif');
INSERT INTO resensi (id_siswa,id_periode,judul_resensi,isi_resensi,rating,status,tanggal_kumpul) VALUES
(1,1,'Pulang yang tak pernah selesai','Novel ini menggambarkan kerinduan para eksil pada tanah air dengan bahasa yang indah dan mengharukan.',5,'Sudah','2026-07-18 10:00:00'),
(1,2,'Filosofi Teras untuk hidup sehari-hari','Buku ini mengajarkan cara menghadapi hal di luar kendali dengan tenang dan fokus pada hal yang bisa diubah.',4,'Sudah','2026-08-20 09:30:00'),
(1,3,NULL,NULL,NULL,'Belum',NULL),
(2,3,'Hilang dan harapan','Laut Bercerita membuat saya memahami harga sebuah kebebasan dan pentingnya mengingat sejarah.',5,'Sudah','2026-09-07 08:15:00'),
(3,3,'Cerita yang membekas','Penulis menggambarkan persahabatan, keluarga, dan keberanian dengan sangat menyentuh bagi pembaca muda.',4,'Sudah','2026-09-10 13:20:00'),
(4,3,'Sebuah kesaksian','Buku ini layak dibaca generasi muda agar memahami sejarah Indonesia dan menghargai kebebasan.',5,'Sudah','2026-09-12 16:45:00'),
(5,3,NULL,NULL,NULL,'Belum',NULL),
(6,3,NULL,NULL,NULL,'Belum',NULL);
