import sqlite3
import hashlib
import os
from datetime import datetime
import pandas as pd


# ==========================================
# FUNGSI STANDALONE (KEAMANAN PASSWORD)
# ==========================================
def hash_password(password: str, salt: bytes = None) -> str:
    """Mengenkripsi password menggunakan PBKDF2-HMAC-SHA256."""
    if not password or len(password) < 6:
        raise ValueError("Password minimal harus 6 karakter.")
    if salt is None:
        salt = os.urandom(16)
    pwd_hash = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 100000)
    return f"{salt.hex()}${pwd_hash.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Memverifikasi password terhadap hash tersimpan."""
    try:
        salt_hex, hash_hex = stored_hash.split("$")
        salt = bytes.fromhex(salt_hex)
        new_hash = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 100000).hex()
        return new_hash == hash_hex
    except (ValueError, AttributeError):
        return False


# ==========================================
# KELAS DATABASE MANAGER (OOP & CRUD)
# ==========================================
class DatabaseManager:
    def __init__(self, db_name: str = "typi_database.db"):
        self.db_name = db_name

    def get_connection(self):
        conn = sqlite3.connect(self.db_name)
        conn.row_factory = sqlite3.Row
        return conn

    def init_db(self):
        """Membuat tabel dan data awal (seeding) dengan exception handling."""
        try:
            with self.get_connection() as conn:
                cur = conn.cursor()

                # Tabel USERS
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS users (
                        user_id INTEGER PRIMARY KEY AUTOINCREMENT,
                        nama TEXT NOT NULL,
                        email TEXT UNIQUE NOT NULL,
                        password_hash TEXT NOT NULL,
                        role TEXT DEFAULT 'user',
                        tanggal_daftar TEXT NOT NULL
                    )
                """)

                # Tabel TESTS
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS tests (
                        test_id INTEGER PRIMARY KEY AUTOINCREMENT,
                        judul_teks TEXT NOT NULL,
                        isi_teks TEXT NOT NULL,
                        tingkat_kesulitan TEXT NOT NULL
                    )
                """)

                # Tabel RESULTS
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS results (
                        result_id INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_id INTEGER NOT NULL,
                        test_id INTEGER NOT NULL,
                        wpm REAL NOT NULL,
                        akurasi REAL NOT NULL,
                        jumlah_error INTEGER NOT NULL,
                        durasi INTEGER NOT NULL,
                        tanggal_tes TEXT NOT NULL,
                        FOREIGN KEY (user_id) REFERENCES users (user_id),
                        FOREIGN KEY (test_id) REFERENCES tests (test_id)
                    )
                """)

                # Tabel ACHIEVEMENTS
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS achievements (
                        achievement_id INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_id INTEGER NOT NULL,
                        nama_pencapaian TEXT NOT NULL,
                        tanggal_diperoleh TEXT NOT NULL,
                        UNIQUE(user_id, nama_pencapaian),
                        FOREIGN KEY (user_id) REFERENCES users (user_id)
                    )
                """)

                # Seed akun Admin default
                cur.execute("SELECT 1 FROM users WHERE email = ?", ("admin@typi.com",))
                if not cur.fetchone():
                    cur.execute(
                        "INSERT INTO users (nama, email, password_hash, role, tanggal_daftar) VALUES (?, ?, ?, ?, ?)",
                        (
                            "Admin TYPI",
                            "admin@typi.com",
                            hash_password("admin123"),
                            "admin",
                            datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                        )
                    )

                # Seed teks tes awal
                cur.execute("SELECT COUNT(*) FROM tests")
                if cur.fetchone()[0] == 0:
                    sample_tests = [
                        (
                            "Dasar Mengetik Cepat",
                            "Mengetik dengan sepuluh jari membantu mempercepat penyelesaian tugas kuliah dan pekerjaan kantor. Latihan rutin setiap hari akan meningkatkan kecepatan dan akurasi secara signifikan.",
                            "Mudah"
                        ),
                        (
                            "Teknologi dan Produktivitas",
                            "Perkembangan teknologi digital menuntut mahasiswa dan pekerja untuk mampu mengolah informasi dengan cepat. Aplikasi analisis mengetik memberikan data objektif berupa kecepatan kata per menit dan tingkat ketepatan.",
                            "Sedang"
                        ),
                        (
                            "Algoritma dan Struktur Data",
                            "Efisiensi sebuah perangkat lunak sangat bergantung pada pemilihan struktur data dan kompleksitas algoritma. Pengembang harus mempertimbangkan waktu eksekusi, penggunaan memori, serta keterbacaan kode program dalam jangka panjang.",
                            "Sulit"
                        )
                    ]
                    cur.executemany(
                        "INSERT INTO tests (judul_teks, isi_teks, tingkat_kesulitan) VALUES (?, ?, ?)",
                        sample_tests
                    )
                conn.commit()
        except sqlite3.Error as e:
            raise RuntimeError(f"Gagal menginisialisasi database: {e}")

    # --- CRUD USERS ---
    def register_user(self, nama: str, email: str, password: str) -> tuple[bool, str]:
        """CREATE user baru dengan penanganan ValueError & sqlite3.IntegrityError."""
        try:
            if not nama.strip() or not email.strip():
                raise ValueError("Nama dan email tidak boleh kosong.")
            if "@" not in email:
                raise ValueError("Format email tidak valid (harus mengandung '@').")

            pwd_hash = hash_password(password)
            with self.get_connection() as conn:
                conn.execute(
                    "INSERT INTO users (nama, email, password_hash, role, tanggal_daftar) VALUES (?, ?, ?, 'user', ?)",
                    (nama.strip(), email.strip().lower(), pwd_hash, datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
                )
                conn.commit()
            return True, "Registrasi berhasil! Silakan login."
        except ValueError as ve:
            return False, str(ve)
        except sqlite3.IntegrityError:
            return False, "Email sudah terdaftar. Gunakan email lain."
        except sqlite3.Error as se:
            return False, f"Kesalahan database: {se}"

    def login_user(self, email: str, password: str):
        """READ user untuk autentikasi."""
        try:
            with self.get_connection() as conn:
                user = conn.execute(
                    "SELECT * FROM users WHERE email = ?", (email.strip().lower(),)
                ).fetchone()
                if user and verify_password(password, user["password_hash"]):
                    return dict(user)
            return None
        except sqlite3.Error:
            return None

    def update_user_name(self, user_id: int, nama_baru: str) -> tuple[bool, str]:
        """UPDATE nama profil pengguna."""
        try:
            if not nama_baru.strip():
                raise ValueError("Nama baru tidak boleh kosong.")
            with self.get_connection() as conn:
                conn.execute(
                    "UPDATE users SET nama = ? WHERE user_id = ?",
                    (nama_baru.strip(), user_id)
                )
                conn.commit()
            return True, "Nama profil berhasil diperbarui."
        except ValueError as ve:
            return False, str(ve)
        except sqlite3.Error as se:
            return False, f"Gagal memperbarui profil: {se}"

    # --- CRUD TESTS (CREATE, READ, UPDATE, DELETE) ---
    def add_test_text(self, judul: str, isi: str, kesulitan: str) -> tuple[bool, str]:
        """CREATE teks tes baru."""
        try:
            if not judul.strip() or not isi.strip():
                raise ValueError("Judul dan isi teks wajib diisi.")
            with self.get_connection() as conn:
                conn.execute(
                    "INSERT INTO tests (judul_teks, isi_teks, tingkat_kesulitan) VALUES (?, ?, ?)",
                    (judul.strip(), isi.strip(), kesulitan)
                )
                conn.commit()
            return True, "Teks tes berhasil ditambahkan."
        except ValueError as ve:
            return False, str(ve)
        except sqlite3.Error as se:
            return False, f"Gagal menambah teks: {se}"

    def get_all_tests(self) -> list[dict]:
        """READ semua teks tes."""
        try:
            with self.get_connection() as conn:
                rows = conn.execute("SELECT * FROM tests ORDER BY test_id ASC").fetchall()
                return [dict(r) for r in rows]
        except sqlite3.Error:
            return []

    def update_test_text(self, test_id: int, judul: str, isi: str, kesulitan: str) -> tuple[bool, str]:
        """UPDATE teks tes yang sudah ada."""
        try:
            if not judul.strip() or not isi.strip():
                raise ValueError("Judul dan isi teks tidak boleh kosong.")
            with self.get_connection() as conn:
                conn.execute(
                    """UPDATE tests
                       SET judul_teks = ?, isi_teks = ?, tingkat_kesulitan = ?
                       WHERE test_id = ?""",
                    (judul.strip(), isi.strip(), kesulitan, test_id)
                )
                conn.commit()
            return True, "Teks tes berhasil diperbarui."
        except ValueError as ve:
            return False, str(ve)
        except sqlite3.Error as se:
            return False, f"Gagal memperbarui teks: {se}"

    def delete_test_text(self, test_id: int) -> tuple[bool, str]:
        """DELETE teks tes berdasarkan ID."""
        try:
            with self.get_connection() as conn:
                conn.execute("DELETE FROM tests WHERE test_id = ?", (test_id,))
                conn.commit()
            return True, "Teks tes berhasil dihapus."
        except sqlite3.Error as se:
            return False, f"Gagal menghapus teks: {se}"

    # --- CRUD RESULTS & LEADERBOARD ---
    def save_result(self, user_id: int, test_id: int, wpm: float, akurasi: float, error: int, durasi: int):
        """CREATE hasil tes ke database."""
        try:
            with self.get_connection() as conn:
                conn.execute(
                    """INSERT INTO results (user_id, test_id, wpm, akurasi, jumlah_error, durasi, tanggal_tes)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (user_id, test_id, wpm, akurasi, error, durasi, datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
                )
                conn.commit()
        except sqlite3.Error as se:
            raise RuntimeError(f"Gagal menyimpan hasil tes: {se}")

    def get_user_results(self, user_id: int) -> pd.DataFrame:
        """READ riwayat hasil tes pengguna."""
        try:
            with self.get_connection() as conn:
                query = """
                    SELECT r.result_id,
                           COALESCE(t.judul_teks, 'Teks Dihapus') AS judul_teks,
                           COALESCE(t.tingkat_kesulitan, '-') AS tingkat_kesulitan,
                           r.wpm, r.akurasi, r.jumlah_error, r.durasi, r.tanggal_tes
                    FROM results r
                    LEFT JOIN tests t ON r.test_id = t.test_id
                    WHERE r.user_id = ?
                    ORDER BY r.tanggal_tes ASC
                """
                return pd.read_sql_query(query, conn, params=(user_id,))
        except sqlite3.Error:
            return pd.DataFrame()

    def delete_result(self, result_id: int, user_id: int) -> tuple[bool, str]:
        """DELETE satu riwayat hasil tes milik pengguna."""
        try:
            with self.get_connection() as conn:
                conn.execute(
                    "DELETE FROM results WHERE result_id = ? AND user_id = ?",
                    (result_id, user_id)
                )
                conn.commit()
            return True, "Riwayat tes berhasil dihapus."
        except sqlite3.Error as se:
            return False, f"Gagal menghapus riwayat: {se}"

    def get_leaderboard(self) -> pd.DataFrame:
        """READ 10 besar pengguna dengan WPM tertinggi."""
        try:
            with self.get_connection() as conn:
                query = """
                    SELECT u.nama AS Pengguna,
                           ROUND(MAX(r.wpm), 1) AS 'WPM Terbaik',
                           ROUND(AVG(r.akurasi), 1) AS 'Rata-rata Akurasi (%)',
                           COUNT(r.result_id) AS 'Total Tes'
                    FROM results r
                    JOIN users u ON r.user_id = u.user_id
                    GROUP BY r.user_id
                    ORDER BY MAX(r.wpm) DESC
                    LIMIT 10
                """
                return pd.read_sql_query(query, conn)
        except sqlite3.Error:
            return pd.DataFrame()

    # --- ACHIEVEMENTS ---
    def award_achievement(self, user_id: int, nama_pencapaian: str) -> bool:
        try:
            with self.get_connection() as conn:
                conn.execute(
                    "INSERT INTO achievements (user_id, nama_pencapaian, tanggal_diperoleh) VALUES (?, ?, ?)",
                    (user_id, nama_pencapaian, datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
                )
                conn.commit()
            return True
        except sqlite3.IntegrityError:
            return False
        except sqlite3.Error:
            return False

    def get_user_achievements(self, user_id: int) -> list[dict]:
        try:
            with self.get_connection() as conn:
                rows = conn.execute(
                    "SELECT nama_pencapaian, tanggal_diperoleh FROM achievements WHERE user_id = ? ORDER BY tanggal_diperoleh DESC",
                    (user_id,)
                ).fetchall()
                return [dict(r) for r in rows]
        except sqlite3.Error:
            return []