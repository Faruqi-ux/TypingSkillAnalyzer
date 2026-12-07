import os
from datetime import datetime


# ==========================================
# FUNGSI STANDALONE
# ==========================================
def format_summary_text(nama_user: str, hasil: dict) -> str:
    """Memformat ringkasan hasil tes menjadi satu baris teks log."""
    return (
        f"User '{nama_user}' selesai tes | "
        f"WPM: {hasil['wpm']} | Akurasi: {hasil['akurasi']}% | "
        f"Error: {hasil['jumlah_error']} | Waktu: {hasil['durasi_aktual']}s"
    )


# ==========================================
# KELAS TYPING ANALYZER (OOP & EXCEPTION HANDLING)
# ==========================================
class TypingAnalyzer:
    def __init__(self, db_manager):
        self.db = db_manager

    def analyze_typing(self, target_text: str, typed_text: str, elapsed_seconds: float) -> dict:
        """
        Menghitung WPM, akurasi karakter, dan jumlah kesalahan.
        Menerapkan exception handling untuk ZeroDivisionError dan ValueError.
        """
        try:
            elapsed = float(elapsed_seconds)
            if elapsed <= 0:
                raise ValueError("Durasi waktu harus lebih besar dari 0 detik.")

            if not target_text:
                raise ValueError("Teks target tidak boleh kosong.")

            duration_minutes = elapsed / 60.0
            typed_words = typed_text.strip().split()
            word_count = len(typed_words)
            wpm = round(word_count / duration_minutes, 1)

            correct_chars = 0
            errors = 0

            for i, char in enumerate(typed_text):
                if i < len(target_text) and char == target_text[i]:
                    correct_chars += 1
                else:
                    errors += 1

            # Akan memicu ZeroDivisionError jika pengguna langsung klik Selesai tanpa mengetik
            akurasi = round((correct_chars / len(typed_text)) * 100, 1)

            return {
                "wpm": wpm,
                "akurasi": akurasi,
                "jumlah_error": errors,
                "jumlah_kata": word_count,
                "durasi_aktual": round(elapsed, 1)
            }

        except ZeroDivisionError:
            return {
                "wpm": 0.0,
                "akurasi": 0.0,
                "jumlah_error": len(target_text),
                "jumlah_kata": 0,
                "durasi_aktual": round(max(float(elapsed_seconds), 0.1), 1)
            }
        except ValueError as ve:
            return {
                "wpm": 0.0,
                "akurasi": 0.0,
                "jumlah_error": len(target_text) if target_text else 0,
                "jumlah_kata": 0,
                "durasi_aktual": 1.0,
                "pesan_error": str(ve)
            }

    def check_and_grant_achievements(self, user_id: int, wpm: float, akurasi: float) -> list[str]:
        """Mengecek dan memberikan pencapaian baru berdasarkan performa."""
        newly_unlocked = []
        rules = [
            ("Langkah Pertama (Selesaikan 1 Tes)", True),
            ("Jari Kilat (Capai 50+ WPM)", wpm >= 50),
            ("Master Kecepatan (Capai 80+ WPM)", wpm >= 80),
            ("Super Teliti (Akurasi >= 95%)", akurasi >= 95),
            ("Sempurna Tanpa Cacat (Akurasi 100%)", akurasi == 100.0 and wpm > 0),
        ]

        for title, condition in rules:
            if condition and self.db.award_achievement(user_id, title):
                newly_unlocked.append(title)

        return newly_unlocked


# ==========================================
# KELAS FILE MANAGER (FILE HANDLING & EXCEPTION HANDLING)
# ==========================================
class FileManager:
    def __init__(self, log_file: str = "activity_log.txt"):
        self.log_file = log_file

    def write_log(self, aktivitas: str) -> bool:
        """Menulis log aktivitas ke file teks (mode append 'a')."""
        try:
            waktu = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            with open(self.log_file, "a", encoding="utf-8") as file:
                file.write(f"[{waktu}] {aktivitas}\n")
            return True
        except OSError:
            return False

    def read_logs(self, limit: int = 25) -> list[str]:
        """Membaca log aktivitas dari file teks (mode read 'r')."""
        try:
            with open(self.log_file, "r", encoding="utf-8") as file:
                lines = [line.strip() for line in file.readlines() if line.strip()]
            return lines[-limit:][::-1]
        except FileNotFoundError:
            return ["Belum ada file log aktivitas."]
        except OSError as e:
            return [f"Gagal membaca file log: {e}"]

    def export_report_txt(self, nama_user: str, df_results) -> tuple[bool, str, str]:
        """
        Menyimpan laporan riwayat tes ke file .txt (mode write 'w').
        Mengembalikan (status, nama_file/pesan_error, isi_laporan).
        """
        try:
            if df_results is None or df_results.empty:
                raise ValueError("Data riwayat kosong, tidak ada yang bisa diekspor.")

            safe_name = "".join(c if c.isalnum() else "_" for c in nama_user.lower())
            filename = f"laporan_{safe_name}.txt"

            lines = [
                "=============================================",
                "   LAPORAN HASIL LATIHAN MENGETIK (TYPI)",
                "=============================================",
                f"Nama Pengguna   : {nama_user}",
                f"Tanggal Cetak   : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
                f"Rekor WPM       : {df_results['wpm'].max()} WPM",
                f"Rata2 Akurasi   : {df_results['akurasi'].mean():.1f}%",
                f"Total Latihan   : {len(df_results)} kali",
                "---------------------------------------------",
                "RINCIAN RIWAYAT TES:",
            ]

            for idx, row in df_results.iterrows():
                lines.append(
                    f"{idx + 1}. [{row['tanggal_tes']}] {row['judul_teks']} "
                    f"({row['tingkat_kesulitan']}) | {row['wpm']} WPM | "
                    f"Akurasi {row['akurasi']}% | Error: {row['jumlah_error']}"
                )

            content = "\n".join(lines) + "\n"

            with open(filename, "w", encoding="utf-8") as file:
                file.write(content)

            return True, filename, content

        except ValueError as ve:
            return False, str(ve), ""
        except OSError as oe:
            return False, f"Gagal menulis file laporan: {oe}", ""