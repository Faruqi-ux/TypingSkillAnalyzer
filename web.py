import json
import html
import time
import streamlit as st
import streamlit.components.v1 as components
import plotly.express as px
from database import DatabaseManager
from analyzer import TypingAnalyzer, FileManager, format_summary_text

# Konfigurasi halaman
st.set_page_config(
    page_title="TYPI — Typing Skill Analyzer",
    page_icon="⌨️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ==========================================
# INISIALISASI OBJEK (OOP)
# ==========================================
db = DatabaseManager("typi_database.db")
analyzer = TypingAnalyzer(db)
file_mgr = FileManager("activity_log.txt")

try:
    db.init_db()
except RuntimeError as err:
    st.error(str(err))
    st.stop()

# Inisialisasi session state
if "user" not in st.session_state:
    st.session_state.user = None
if "test_active" not in st.session_state:
    st.session_state.test_active = False
if "start_time" not in st.session_state:
    st.session_state.start_time = None
if "last_result" not in st.session_state:
    st.session_state.last_result = None


# ==========================================
# CUSTOM CSS (UI/UX MODERN TEMA TYPI)
# ==========================================
def inject_custom_css():
    st.markdown(
        """
        <style>
        /* Latar belakang & tipografi utama */
        .block-container {
            padding-top: 1.8rem;
            padding-bottom: 2.5rem;
            max-width: 1150px;
        }

        /* Kartu Metric */
        div[data-testid="stMetric"] {
            background: linear-gradient(135deg, #FFFFFF 0%, #F8FAFC 100%);
            border: 1px solid #E2E8F0;
            border-left: 5px solid #0D9488;
            padding: 16px 20px;
            border-radius: 12px;
            box-shadow: 0 4px 12px rgba(15, 23, 42, 0.04);
        }
        div[data-testid="stMetricLabel"] {
            font-size: 0.9rem;
            color: #64748B;
            font-weight: 600;
        }
        div[data-testid="stMetricValue"] {
            font-size: 1.75rem;
            color: #0F172A;
            font-weight: 800;
        }

        /* Tombol Utama */
        .stButton > button[kind="primary"],
        div[data-testid="stFormSubmitButton"] > button[kind="primary"] {
            background: linear-gradient(90deg, #0F766E 0%, #0D9488 100%);
            color: #FFFFFF;
            border: none;
            border-radius: 10px;
            padding: 0.6rem 1.2rem;
            font-weight: 600;
            box-shadow: 0 4px 10px rgba(13, 148, 136, 0.25);
            transition: all 0.2s ease;
        }
        .stButton > button[kind="primary"]:hover,
        div[data-testid="stFormSubmitButton"] > button[kind="primary"]:hover {
            background: linear-gradient(90deg, #115E59 0%, #0F766E 100%);
            transform: translateY(-1px);
        }

        /* Kotak Teks Target */
        .target-box {
            background-color: #F8FAFC;
            color: #1E293B;
            padding: 22px 24px;
            border-radius: 14px;
            font-family: 'Consolas', 'Courier New', monospace;
            font-size: 19px;
            line-height: 1.8;
            letter-spacing: 0.3px;
            user-select: none;
            border: 1px solid #CBD5E1;
            border-left: 6px solid #0D9488;
            box-shadow: inset 0 1px 3px rgba(0, 0, 0, 0.04);
            margin-bottom: 14px;
        }

        /* Area Ketik */
        textarea {
            font-family: 'Consolas', 'Courier New', monospace !important;
            font-size: 18px !important;
            line-height: 1.6 !important;
            border-radius: 12px !important;
            border: 2px solid #CBD5E1 !important;
        }
        textarea:focus {
            border-color: #0D9488 !important;
            box-shadow: 0 0 0 3px rgba(13, 148, 136, 0.15) !important;
        }

        /* Sidebar Branding */
        .sidebar-brand {
            background: linear-gradient(135deg, #0F172A 0%, #1E293B 100%);
            color: #F8FAFC;
            padding: 18px;
            border-radius: 14px;
            margin-bottom: 14px;
            border-bottom: 4px solid #14B8A6;
        }
        .sidebar-brand h2 {
            margin: 0;
            font-size: 1.5rem;
            letter-spacing: 1px;
            color: #2DD4BF;
        }
        .sidebar-brand p {
            margin: 4px 0 0 0;
            font-size: 0.85rem;
            color: #CBD5E1;
        }
        </style>
        """,
        unsafe_allow_html=True
    )


def render_live_typing_hud(seconds: int, target_text: str):
    """
    HUD Real-Time berbasis JavaScript:
    1. Menghitung mundur waktu + progress bar secara presisi.
    2. Menghitung Live WPM & Live Akurasi saat user mengetik.
    3. Otomatis mengunci textarea dan menekan tombol 'Selesai' saat waktu habis (0 detik).
    """
    safe_target_json = json.dumps(target_text)
    hud_html = f"""
    <div id="typi-hud" style="font-family: 'Segoe UI', sans-serif; background: linear-gradient(135deg, #0F172A 0%, #1E293B 100%);
                color: #F8FAFC; padding: 16px 20px; border-radius: 14px; box-shadow: 0 6px 16px rgba(15, 23, 42, 0.18);">
        <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px;">
            <div>
                <div style="font-size: 12px; text-transform: uppercase; letter-spacing: 1px; color: #94A3B8;">⏱️ Sisa Waktu</div>
                <div id="hud-time" style="font-size: 26px; font-weight: 800; color: #2DD4BF;">{seconds}.0 dtk</div>
            </div>
            <div style="text-align: center;">
                <div style="font-size: 12px; text-transform: uppercase; letter-spacing: 1px; color: #94A3B8;">⚡ Kecepatan Live</div>
                <div id="hud-wpm" style="font-size: 26px; font-weight: 800; color: #38BDF8;">0.0 WPM</div>
            </div>
            <div style="text-align: right;">
                <div style="font-size: 12px; text-transform: uppercase; letter-spacing: 1px; color: #94A3B8;">🎯 Akurasi Live</div>
                <div id="hud-acc" style="font-size: 26px; font-weight: 800; color: #34D399;">100.0%</div>
            </div>
        </div>
        <div style="width: 100%; height: 8px; background-color: #334155; border-radius: 999px; margin-top: 12px; overflow: hidden;">
            <div id="hud-bar" style="width: 100%; height: 100%; background-color: #14B8A6; transition: width 0.1s linear, background-color 0.3s;"></div>
        </div>
        <div id="hud-status" style="margin-top: 8px; font-size: 12px; color: #94A3B8; text-align: right;">
            Ketik teks di bawah — tes otomatis berhenti & dinilai saat waktu habis.
        </div>
    </div>

    <script>
        (function() {{
            const duration = {seconds};
            const targetText = {safe_target_json};
            const startTime = Date.now();
            let autoSubmitted = false;
            let hasFocused = false;

            const timeEl = document.getElementById('hud-time');
            const wpmEl = document.getElementById('hud-wpm');
            const accEl = document.getElementById('hud-acc');
            const barEl = document.getElementById('hud-bar');
            const statusEl = document.getElementById('hud-status');

            function updateHUD() {{
                const elapsed = (Date.now() - startTime) / 1000.0;
                const remaining = Math.max(0, duration - elapsed);
                const pct = (remaining / duration) * 100;

                timeEl.textContent = remaining.toFixed(1) + " dtk";
                barEl.style.width = pct + "%";

                if (remaining <= 5) {{
                    timeEl.style.color = "#F87171";
                    barEl.style.backgroundColor = "#EF4444";
                }} else if (remaining <= 10) {{
                    timeEl.style.color = "#FBBF24";
                    barEl.style.backgroundColor = "#F59E0B";
                }}

                try {{
                    const parentDoc = window.parent.document;
                    const textarea = parentDoc.querySelector('textarea');

                    if (textarea) {{
                        // Auto-focus sekali saat tes dimulai agar user langsung bisa mengetik
                        if (!hasFocused) {{
                            textarea.focus();
                            hasFocused = true;
                        }}

                        // Hitung Live WPM & Akurasi
                        const val = textarea.value || "";
                        const safeElapsed = Math.max(elapsed, 0.5);
                        const words = val.trim().length > 0 ? val.trim().split(/\\s+/).length : 0;
                        const liveWpm = (words / (safeElapsed / 60.0)).toFixed(1);
                        wpmEl.textContent = liveWpm + " WPM";

                        if (val.length > 0) {{
                            let correct = 0;
                            for (let i = 0; i < val.length; i++) {{
                                if (i < targetText.length && val[i] === targetText[i]) {{
                                    correct++;
                                }}
                            }}
                            const liveAcc = ((correct / val.length) * 100).toFixed(1);
                            accEl.textContent = liveAcc + "%";
                        }} else {{
                            accEl.textContent = "100.0%";
                        }}
                    }}

                    // AUTO-STOP & AUTO-SUBMIT SAAT WAKTU HABIS
                    if (remaining <= 0 && !autoSubmitted) {{
                        autoSubmitted = true;
                        clearInterval(timerId);
                        timeEl.textContent = "0.0 dtk";
                        statusEl.textContent = "⏰ Waktu Habis! Mengunci ketikan & menghitung nilai...";
                        statusEl.style.color = "#FBBF24";

                        if (textarea) {{
                            textarea.readOnly = true;
                            textarea.style.opacity = "0.7";
                            textarea.style.backgroundColor = "#E2E8F0";
                        }}

                        setTimeout(function() {{
                            const buttons = Array.from(parentDoc.querySelectorAll('button'));
                            const finishBtn = buttons.find(b => b.innerText && b.innerText.includes('Selesai'));
                            if (finishBtn) {{
                                finishBtn.click();
                            }}
                        }}, 120);
                    }}
                }} catch (err) {{
                    if (remaining <= 0 && !autoSubmitted) {{
                        autoSubmitted = true;
                        clearInterval(timerId);
                        statusEl.textContent = "⏰ Waktu Habis! Klik tombol Selesai di bawah untuk melihat nilai.";
                    }}
                }}
            }}

            const timerId = setInterval(updateHUD, 100);
            updateHUD();
        }})();
    </script>
    """
    components.html(hud_html, height=135)


def render_character_diff(target_text: str, typed_text: str):
    """Menampilkan perbandingan visual huruf benar (hijau) dan salah (merah)."""
    if not typed_text:
        st.caption("Tidak ada karakter yang diketik pada percobaan ini.")
        return

    spans = []
    for i, char in enumerate(typed_text):
        safe_char = html.escape(char).replace(" ", " ")
        if i < len(target_text) and char == target_text[i]:
            spans.append(f"<span style='background:#DCFCE7; color:#166534; border-radius:3px;'>{safe_char}</span>")
        else:
            spans.append(f"<span style='background:#FEE2E2; color:#991B1B; text-decoration:underline; border-radius:3px;'>{safe_char}</span>")

    st.markdown(
        f"""
        <div style="background:#FFFFFF; border:1px solid #E2E8F0; border-radius:12px; padding:14px 18px;
                    font-family:'Consolas', monospace; font-size:16px; line-height:1.8; word-wrap:break-word;">
            {''.join(spans)}
        </div>
        """,
        unsafe_allow_html=True
    )


# ==========================================
# HALAMAN LOGIN & REGISTRASI
# ==========================================
def show_auth_page():
    col_left, col_center, col_right = st.columns([1, 1.4, 1])
    with col_center:
        st.markdown(
            """
            <div style="text-align:center; padding: 10px 0 20px 0;">
                <h1 style="margin-bottom:4px; color:#0F172A;">⌨️ TYPI</h1>
                <p style="color:#64748B; font-size:1.05rem;">Typing Skill Analyzer — Ukur Kecepatan & Akurasi Mengetik</p>
            </div>
            """,
            unsafe_allow_html=True
        )

        tab_login, tab_reg = st.tabs(["🔐 Masuk (Login)", "📝 Daftar Akun Baru"])

        with tab_login:
            with st.form("login_form"):
                email = st.text_input("Email", placeholder="nama@email.com")
                password = st.text_input("Password", type="password", placeholder="••••••••")
                submit = st.form_submit_button("Masuk ke Aplikasi", type="primary", use_container_width=True)

                if submit:
                    if not email or not password:
                        st.warning("Harap isi email dan password.")
                    else:
                        user = db.login_user(email, password)
                        if user:
                            st.session_state.user = user
                            file_mgr.write_log(f"Login berhasil: {user['nama']} ({user['email']})")
                            st.rerun()
                        else:
                            file_mgr.write_log(f"Percobaan login gagal untuk email: {email}")
                            st.error("Email atau password salah.")

        with tab_reg:
            with st.form("register_form"):
                nama = st.text_input("Nama Lengkap", placeholder="Contoh: Adlan Novianda")
                email = st.text_input("Email", placeholder="nama@email.com")
                password = st.text_input("Password (min. 6 karakter)", type="password", placeholder="Minimal 6 karakter")
                submit_reg = st.form_submit_button("Buat Akun", type="primary", use_container_width=True)

                if submit_reg:
                    ok, msg = db.register_user(nama, email, password)
                    if ok:
                        file_mgr.write_log(f"Registrasi akun baru: {nama} ({email})")
                        st.success(msg)
                    else:
                        st.error(msg)


# ==========================================
# HALAMAN 1: TES MENGETIK
# ==========================================
def show_typing_test_page():
    st.title("⌨️ Tes Mengetik")
    st.caption("Pilih teks dan durasi latihan. Waktu akan berjalan otomatis dan nilai langsung muncul saat waktu habis.")

    tests = db.get_all_tests()
    if not tests:
        st.warning("Belum ada teks tes. Minta Admin menambahkan teks terlebih dahulu.")
        return

    col1, col2 = st.columns([2, 1])
    with col1:
        test_options = {f"{t['judul_teks']} — [{t['tingkat_kesulitan']}]": t for t in tests}
        selected_label = st.selectbox(
            "📚 Pilih Teks Latihan",
            list(test_options.keys()),
            disabled=st.session_state.test_active
        )
        selected_test = test_options[selected_label]
    with col2:
        durasi = st.selectbox(
            "⏱️ Durasi Tes (detik)",
            [30, 60, 120],
            disabled=st.session_state.test_active
        )

    if not st.session_state.test_active:
        # Pratinjau teks sebelum mulai
        st.markdown(f"<div class='target-box'>{html.escape(selected_test['isi_teks'])}</div>", unsafe_allow_html=True)
        if st.button("🚀 Mulai Tes Sekarang", type="primary", use_container_width=True):
            st.session_state.test_active = True
            st.session_state.start_time = time.time()
            st.session_state.last_result = None
            st.rerun()
    else:
        # HUD Real-Time + Auto Stop saat waktu habis
        render_live_typing_hud(durasi, selected_test["isi_teks"])

        st.markdown(f"<div class='target-box'>{html.escape(selected_test['isi_teks'])}</div>", unsafe_allow_html=True)

        with st.form("typing_area_form"):
            typed_text = st.text_area(
                "Area Mengetik:",
                height=145,
                placeholder="Langsung ketik teks di atas di sini...",
                label_visibility="collapsed"
            )
            col_btn1, col_btn2 = st.columns([3, 1])
            with col_btn1:
                finish_btn = st.form_submit_button("✅ Selesai & Analisis Hasil", type="primary", use_container_width=True)
            with col_btn2:
                cancel_btn = st.form_submit_button("❌ Batal", use_container_width=True)

            if cancel_btn:
                st.session_state.test_active = False
                st.rerun()

            if finish_btn:
                try:
                    raw_elapsed = time.time() - st.session_state.start_time
                    # Jika selesai karena waktu habis (auto-submit), rapikan durasi aktual agar pas dengan durasi tes
                    elapsed = float(durasi) if raw_elapsed >= (durasi - 0.5) else raw_elapsed

                    hasil = analyzer.analyze_typing(selected_test["isi_teks"], typed_text, elapsed)
                    hasil["target_text"] = selected_test["isi_teks"]
                    hasil["typed_text"] = typed_text

                    db.save_result(
                        user_id=st.session_state.user["user_id"],
                        test_id=selected_test["test_id"],
                        wpm=hasil["wpm"],
                        akurasi=hasil["akurasi"],
                        error=hasil["jumlah_error"],
                        durasi=durasi
                    )

                    file_mgr.write_log(format_summary_text(st.session_state.user["nama"], hasil))

                    unlocked = analyzer.check_and_grant_achievements(
                        st.session_state.user["user_id"], hasil["wpm"], hasil["akurasi"]
                    )

                    st.session_state.last_result = (hasil, unlocked)
                    st.session_state.test_active = False
                    st.rerun()
                except RuntimeError as re:
                    st.error(str(re))

    # Tampilkan hasil nilai otomatis begitu tes berhenti
    if st.session_state.last_result:
        hasil, unlocked = st.session_state.last_result
        st.divider()
        st.subheader("📊 Hasil Analisis Tes Anda")
        st.success("Tes selesai! Skor otomatis dihitung dan disimpan ke riwayat.")

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Kecepatan", f"{hasil['wpm']} WPM")
        m2.metric("Akurasi", f"{hasil['akurasi']}%")
        m3.metric("Kesalahan", f"{hasil['jumlah_error']} huruf")
        m4.metric("Durasi", f"{hasil['durasi_aktual']} dtk")

        with st.expander("🔍 Lihat Detail Ketikan (Hijau = Benar, Merah = Salah)", expanded=True):
            render_character_diff(hasil.get("target_text", ""), hasil.get("typed_text", ""))

        for badge in unlocked:
            st.toast(f"🏆 Pencapaian Baru Terbuka: {badge}")


# ==========================================
# HALAMAN 2: RIWAYAT, GRAFIK, DELETE & EKSPOR FILE
# ==========================================
def show_progress_page():
    st.title("📈 Riwayat & Perkembangan")
    user = st.session_state.user
    df = db.get_user_results(user["user_id"])

    if df.empty:
        st.info("Belum ada riwayat tes. Yuk mulai tes mengetik pertama Anda di menu Tes Mengetik!")
        return

    c1, c2, c3 = st.columns(3)
    c1.metric("Rekor WPM Tertinggi", f"{df['wpm'].max()} WPM")
    c2.metric("Rata-rata Akurasi", f"{df['akurasi'].mean():.1f}%")
    c3.metric("Total Latihan", f"{len(df)} kali")

    st.divider()

    col_g1, col_g2 = st.columns(2)
    with col_g1:
        fig_wpm = px.line(
            df, x="tanggal_tes", y="wpm", markers=True,
            title="Tren Kecepatan Mengetik (WPM)",
            labels={"tanggal_tes": "Waktu Tes", "wpm": "WPM"},
            color_discrete_sequence=["#0D9488"]
        )
        fig_wpm.update_layout(plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig_wpm, use_container_width=True)

    with col_g2:
        fig_acc = px.line(
            df, x="tanggal_tes", y="akurasi", markers=True,
            title="Tren Tingkat Akurasi (%)",
            labels={"tanggal_tes": "Waktu Tes", "akurasi": "Akurasi (%)"},
            color_discrete_sequence=["#2563EB"]
        )
        fig_acc.update_layout(plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig_acc, use_container_width=True)

    st.subheader("📋 Daftar Riwayat Tes")
    st.dataframe(
        df[["result_id", "tanggal_tes", "judul_teks", "tingkat_kesulitan", "durasi", "wpm", "akurasi", "jumlah_error"]],
        use_container_width=True,
        hide_index=True
    )

    st.divider()
    col_act1, col_act2 = st.columns(2)

    with col_act1:
        st.subheader("📄 Ekspor Laporan (.txt)")
        if st.button("Simpan Laporan ke File (.txt)", type="primary", use_container_width=True):
            ok, info, content = file_mgr.export_report_txt(user["nama"], df)
            if ok:
                file_mgr.write_log(f"User '{user['nama']}' mengekspor laporan ke {info}")
                st.success(f"Laporan berhasil disimpan ke `{info}`")
                st.download_button(
                    label="⬇️ Download File Laporan (.txt)",
                    data=content,
                    file_name=info,
                    mime="text/plain",
                    use_container_width=True
                )
            else:
                st.error(info)

    with col_act2:
        st.subheader("🗑️ Hapus Riwayat Tes")
        opsi_hapus = {
            f"ID #{row['result_id']} — {row['judul_teks']} ({row['wpm']} WPM | {row['tanggal_tes']})": int(row["result_id"])
            for _, row in df.iterrows()
        }
        pilih_hapus = st.selectbox("Pilih riwayat yang ingin dihapus:", list(opsi_hapus.keys()))
        if st.button("Hapus Riwayat Terpilih", use_container_width=True):
            ok, msg = db.delete_result(opsi_hapus[pilih_hapus], user["user_id"])
            if ok:
                file_mgr.write_log(f"User '{user['nama']}' menghapus riwayat tes ID #{opsi_hapus[pilih_hapus]}")
                st.success(msg)
                st.rerun()
            else:
                st.error(msg)


# ==========================================
# HALAMAN 3: LEADERBOARD & ACHIEVEMENTS
# ==========================================
def show_gamification_page():
    st.title("🏆 Leaderboard & Pencapaian")

    col1, col2 = st.columns([3, 2])
    with col1:
        st.subheader("Top 10 Pengguna Tercepat")
        lb_df = db.get_leaderboard()
        if lb_df.empty:
            st.info("Belum ada data leaderboard.")
        else:
            lb_df.index = lb_df.index + 1
            st.dataframe(lb_df, use_container_width=True)

    with col2:
        st.subheader("🎖️ Pencapaian Anda")
        achievements = db.get_user_achievements(st.session_state.user["user_id"])
        if not achievements:
            st.info("Selesaikan tes mengetik untuk membuka pencapaian!")
        else:
            for a in achievements:
                st.success(f"**{a['nama_pencapaian']}**\n\nDiperoleh: {a['tanggal_diperoleh']}")


# ==========================================
# HALAMAN 4: PROFIL (UPDATE) & LOG AKTIVITAS
# ==========================================
def show_profile_and_logs_page():
    st.title("👤 Profil & Log Aktivitas")
    user = st.session_state.user

    col1, col2 = st.columns(2)
    with col1:
        st.subheader("✏️ Edit Profil")
        with st.form("edit_profile_form"):
            nama_baru = st.text_input("Nama Lengkap", value=user["nama"])
            st.text_input("Email", value=user["email"], disabled=True)
            if st.form_submit_button("Simpan Perubahan", type="primary", use_container_width=True):
                ok, msg = db.update_user_name(user["user_id"], nama_baru)
                if ok:
                    file_mgr.write_log(f"User mengubah nama dari '{user['nama']}' menjadi '{nama_baru.strip()}'")
                    st.session_state.user["nama"] = nama_baru.strip()
                    st.success(msg)
                    st.rerun()
                else:
                    st.error(msg)

    with col2:
        st.subheader("📜 Log Aktivitas Sistem (`activity_log.txt`)")
        logs = file_mgr.read_logs(limit=20)
        st.code("\n".join(logs), language="text")


# ==========================================
# HALAMAN 5: KELOLA TEKS TES — CRUD LENGKAP (ADMIN)
# ==========================================
def show_admin_page():
    st.title("🛠️ Panel Admin — Kelola Teks Tes")

    with st.form("add_test_form"):
        st.subheader("➕ Tambah Teks Tes Baru")
        judul = st.text_input("Judul Teks")
        kesulitan = st.selectbox("Tingkat Kesulitan", ["Mudah", "Sedang", "Sulit"])
        isi = st.text_area("Isi Teks Latihan", height=120)
        if st.form_submit_button("Simpan Teks", type="primary"):
            ok, msg = db.add_test_text(judul, isi, kesulitan)
            if ok:
                file_mgr.write_log(f"Admin menambah teks tes: '{judul}'")
                st.success(msg)
                st.rerun()
            else:
                st.error(msg)

    st.divider()
    st.subheader("📚 Daftar Teks Tersedia (Edit & Hapus)")

    daftar_kesulitan = ["Mudah", "Sedang", "Sulit"]
    for t in db.get_all_tests():
        with st.expander(f"[{t['tingkat_kesulitan']}] {t['judul_teks']} (ID: {t['test_id']})"):
            with st.form(f"edit_test_form_{t['test_id']}"):
                edit_judul = st.text_input("Judul Teks", value=t["judul_teks"])
                idx_kesulitan = daftar_kesulitan.index(t["tingkat_kesulitan"]) if t["tingkat_kesulitan"] in daftar_kesulitan else 0
                edit_kesulitan = st.selectbox("Tingkat Kesulitan", daftar_kesulitan, index=idx_kesulitan)
                edit_isi = st.text_area("Isi Teks", value=t["isi_teks"], height=110)

                if st.form_submit_button("💾 Simpan Perubahan", type="primary"):
                    ok, msg = db.update_test_text(t["test_id"], edit_judul, edit_isi, edit_kesulitan)
                    if ok:
                        file_mgr.write_log(f"Admin memperbarui teks ID #{t['test_id']} menjadi '{edit_judul}'")
                        st.success(msg)
                        st.rerun()
                    else:
                        st.error(msg)

            if st.button("🗑️ Hapus Teks", key=f"del_{t['test_id']}"):
                ok, msg = db.delete_test_text(t["test_id"])
                if ok:
                    file_mgr.write_log(f"Admin menghapus teks ID #{t['test_id']} ('{t['judul_teks']}')")
                    st.success(msg)
                    st.rerun()
                else:
                    st.error(msg)


# ==========================================
# ROUTING UTAMA APLIKASI
# ==========================================
inject_custom_css()

if st.session_state.user is None:
    show_auth_page()
else:
    user = st.session_state.user
    with st.sidebar:
        st.markdown(
            f"""
            <div class="sidebar-brand">
                <h2>⌨️ TYPI</h2>
                <p>Halo, <b>{html.escape(user['nama'])}</b></p>
                <p style="font-size:0.75rem; color:#2DD4BF; margin-top:4px;">● {user['role'].upper()}</p>
            </div>
            """,
            unsafe_allow_html=True
        )

        menu_options = [
            "⌨️ Tes Mengetik",
            "📈 Riwayat & Grafik",
            "🏆 Leaderboard & Badge",
            "👤 Profil & Log Aktivitas"
        ]
        if user["role"] == "admin":
            menu_options.append("🛠️ Kelola Teks (Admin)")

        menu = st.radio("Menu Navigasi", menu_options, label_visibility="collapsed")
        st.divider()

        if st.button("🚪 Keluar (Logout)", use_container_width=True):
            file_mgr.write_log(f"Logout: {user['nama']}")
            st.session_state.user = None
            st.session_state.test_active = False
            st.session_state.last_result = None
            st.rerun()

    if menu == "⌨️ Tes Mengetik":
        show_typing_test_page()
    elif menu == "📈 Riwayat & Grafik":
        show_progress_page()
    elif menu == "🏆 Leaderboard & Badge":
        show_gamification_page()
    elif menu == "👤 Profil & Log Aktivitas":
        show_profile_and_logs_page()
    elif menu == "🛠️ Kelola Teks (Admin)":
        show_admin_page()