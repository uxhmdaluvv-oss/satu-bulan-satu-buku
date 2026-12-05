-- Satu Bulan Satu Buku - skema database MySQL (8 tabel, 7 foreign key)
CREATE DATABASE IF NOT EXISTS satu_bulan_satu_buku CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE satu_bulan_satu_buku;

DROP TABLE IF EXISTS reset_password;
DROP TABLE IF EXISTS resensi;
DROP TABLE IF EXISTS periode;
DROP TABLE IF EXISTS buku;
DROP TABLE IF EXISTS kategori_buku;
DROP TABLE IF EXISTS siswa;
DROP TABLE IF EXISTS kelas;
DROP TABLE IF EXISTS admin;

CREATE TABLE admin (
  id_admin INT AUTO_INCREMENT PRIMARY KEY,
  nama VARCHAR(100) NOT NULL,
  username VARCHAR(50) NOT NULL,
  email VARCHAR(100) NOT NULL,
  password_hash VARCHAR(255) NOT NULL,
  jabatan VARCHAR(50) NULL,
  level VARCHAR(20) NOT NULL DEFAULT 'admin',
  status_aktif TINYINT NOT NULL DEFAULT 1,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE (username),
  UNIQUE (email)
) ENGINE=InnoDB;

CREATE TABLE kelas (
  id_kelas INT AUTO_INCREMENT PRIMARY KEY,
  nama_kelas VARCHAR(20) NOT NULL,
  tingkat ENUM('X','XI','XII') NOT NULL,
  jurusan ENUM('IPA','IPS') NOT NULL,
  UNIQUE (nama_kelas)
) ENGINE=InnoDB;

CREATE TABLE siswa (
  id_siswa INT AUTO_INCREMENT PRIMARY KEY,
  id_kelas INT NOT NULL,
  nis VARCHAR(20) NOT NULL,
  nama_siswa VARCHAR(100) NOT NULL,
  username VARCHAR(50) NOT NULL,
  email VARCHAR(100) NULL,
  password_hash VARCHAR(255) NOT NULL,
  status_aktif TINYINT NOT NULL DEFAULT 1,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE (nis),
  UNIQUE (username),
  UNIQUE (email),
  FOREIGN KEY (id_kelas) REFERENCES kelas(id_kelas) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB;

CREATE TABLE kategori_buku (
  id_kategori INT AUTO_INCREMENT PRIMARY KEY,
  nama_kategori VARCHAR(50) NOT NULL,
  UNIQUE (nama_kategori)
) ENGINE=InnoDB;

CREATE TABLE buku (
  id_buku INT AUTO_INCREMENT PRIMARY KEY,
  id_kategori INT NOT NULL,
  judul VARCHAR(150) NOT NULL,
  penulis VARCHAR(100) NOT NULL,
  deskripsi TEXT NULL,
  status_aktif TINYINT NOT NULL DEFAULT 1,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE (judul, penulis),
  FOREIGN KEY (id_kategori) REFERENCES kategori_buku(id_kategori) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB;

CREATE TABLE periode (
  id_periode INT AUTO_INCREMENT PRIMARY KEY,
  id_buku INT NOT NULL,
  nama_periode VARCHAR(30) NOT NULL,
  tanggal_mulai DATE NOT NULL,
  tanggal_selesai DATE NOT NULL,
  status ENUM('Aktif','Selesai') NOT NULL DEFAULT 'Aktif',
  UNIQUE (nama_periode),
  FOREIGN KEY (id_buku) REFERENCES buku(id_buku) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB;

CREATE TABLE resensi (
  id_resensi INT AUTO_INCREMENT PRIMARY KEY,
  id_siswa INT NOT NULL,
  id_periode INT NOT NULL,
  judul_resensi VARCHAR(200) NULL,
  isi_resensi TEXT NULL,
  rating TINYINT NULL,
  status ENUM('Belum','Draf','Sudah') NOT NULL DEFAULT 'Belum',
  tanggal_kumpul DATETIME NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE (id_siswa, id_periode),
  FOREIGN KEY (id_siswa) REFERENCES siswa(id_siswa) ON DELETE RESTRICT ON UPDATE CASCADE,
  FOREIGN KEY (id_periode) REFERENCES periode(id_periode) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB;

CREATE TABLE reset_password (
  id_reset INT AUTO_INCREMENT PRIMARY KEY,
  id_admin INT NULL,
  id_siswa INT NULL,
  token_hash VARCHAR(255) NOT NULL,
  kedaluwarsa_pada DATETIME NOT NULL,
  sudah_dipakai TINYINT NOT NULL DEFAULT 0,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE (token_hash),
  FOREIGN KEY (id_admin) REFERENCES admin(id_admin) ON DELETE RESTRICT ON UPDATE CASCADE,
  FOREIGN KEY (id_siswa) REFERENCES siswa(id_siswa) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB;
