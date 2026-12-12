"""C9 - Aplikasi Streamlit PaceMate AI.

Jalankan dari folder mana saja:   streamlit run "Paket E/app.py"

Empat bagian sesuai gambaran proyek:
  Profil & Data          form profil dan unggah file aktivitas
  Ringkasan Aktivitas    jarak, durasi, pace, detak jantung + grafik
  Analisis & Rekomendasi analisis performa dan rekomendasi target (dari Tool 1 / C6)
  Chatbot                agent Paket D (LLM + 2 tool + RAG + memori jangka panjang)

Ringkasan, analisis, dan rekomendasi memakai C6 langsung, jadi tetap jalan tanpa LLM.
Hanya Chatbot yang butuh LLM_MODEL dan kunci API di .env.
"""
import uuid

import pandas as pd
import streamlit as st

import e_backend as eb

st.set_page_config(page_title="PaceMate AI", page_icon="🏃", layout="wide")

NEW_USER = "➕ Pengguna baru"
SUGGESTIONS = [
    ("Analisis perkembanganku", "Bagaimana perkembangan performaku? Jelaskan dan beri target minggu depan."),
    ("Sesuai anjuran CDC?", "Apakah total durasi aktivitasku per minggu sudah sesuai anjuran CDC?"),
    ("Tips pemanasan", "Bagaimana cara pemanasan yang baik sebelum lari?"),
    ("Apa yang pernah kuceritakan?", "Apa saja yang pernah aku ceritakan tentang kebiasaan latihanku?"),
]


# --------------------------------------------------------------------------------------
# Bantuan tampilan
# --------------------------------------------------------------------------------------
def fmt_pace(p):
    if p is None or pd.isna(p):
        return "-"
    m, s = divmod(round(float(p) * 60), 60)
    return f"{int(m)}:{int(s):02d} /km"


def fmt_num(x, nd=1, unit=""):
    return "-" if x is None or pd.isna(x) else f"{x:.{nd}f}{unit}"


def new_session_id():
    return uuid.uuid4().hex[:8]   # format sama dengan PaceMateAgent.new_session_id()


@st.cache_resource(show_spinner=False)
def prepare_index():
    """Bangun vector database sekali (run pertama mengunduh model embedding sekitar 470 MB)."""
    return eb.ensure_index()


@st.cache_resource(show_spinner=False)
def get_agent():
    return eb.build_agent()


def flash(kind, text):
    st.session_state["_flash"] = (kind, text)


# --------------------------------------------------------------------------------------
# Awal: workspace, indeks, status
# --------------------------------------------------------------------------------------
ws = eb.Workspace().ensure().activate()
state = st.session_state
state.setdefault("sessions", {})    # user_id -> session_id percakapan aktif
state.setdefault("chats", {})       # "user_sid" -> daftar pesan
state.setdefault("import_reports", {})

index_error = None
with st.spinner("Menyiapkan vector database (pertama kali bisa beberapa menit)..."):
    try:
        prepare_index()
    except Exception as e:  # noqa: BLE001 - ditampilkan apa adanya ke pengguna
        index_error = e

if "_flash" in state:
    kind, text = state.pop("_flash")
    getattr(st, kind)(text)

# --------------------------------------------------------------------------------------
# Sidebar: pilih pengguna
# --------------------------------------------------------------------------------------
users = ws.users()
labels = {f"{r.user_id} · {r['name']}": r.user_id for _, r in users.iterrows()}
options = list(labels) + [NEW_USER]
if "_select_user" in state:   # dipakai setelah pengguna baru dibuat
    wanted = state.pop("_select_user")
    state["user_select"] = next(l for l, u in labels.items() if u == wanted)

with st.sidebar:
    st.title("🏃 PaceMate AI")
    st.caption("Pelatih lari dan jalan kaki berbasis RAG dan memori percakapan jangka panjang.")
    choice = st.selectbox("Pengguna", options, key="user_select")
    is_new = choice == NEW_USER
    uid = None if is_new else labels[choice]
    profile = None if is_new else ws.get_user(uid)

    if uid:
        sid = state.sessions.setdefault(uid, new_session_id())
        st.caption(f"Sesi chat: `{uid}_{sid}`")
        if st.button("💬 Percakapan baru", width="stretch",
                     help="Mulai sesi baru. Percakapan lama tetap tersimpan di memori."):
            state.sessions[uid] = new_session_id()
            st.rerun()

    st.divider()
    st.caption("Status")
    if index_error:
        st.error(f"Vector database gagal disiapkan: {index_error}")
    else:
        s = eb.index_status()
        st.success(f"Vector database siap (KB {s['kb']} chunk, memori {s['memory']} dokumen)")
    problem = eb.llm_config_problem()
    if problem:
        st.warning("LLM belum diatur: ringkasan dan analisis tetap jalan, chatbot belum.")
    else:
        st.success("LLM diatur")

    st.info("Saran PaceMate bersifat umum, **bukan nasihat medis**. Pedoman CDC yang dipakai "
            "berlaku untuk **dewasa**. Jika ada keluhan kesehatan, konsultasikan dengan dokter.")

    with st.expander("Data contoh"):
        st.caption("Kembalikan pengguna dan aktivitas ke data contoh Paket A. "
                   "Profil dan percakapan di vector database tidak dihapus.")
        if st.checkbox("Saya yakin", key="confirm_reset") and st.button("Reset data kerja"):
            eb.Workspace().reset().activate()
            state.import_reports.clear()
            state["confirm_reset"] = False
            flash("success", "Data kerja dikembalikan ke data contoh.")
            st.rerun()

tab_data, tab_sum, tab_ana, tab_chat = st.tabs(
    ["📁 Profil & Data", "📊 Ringkasan Aktivitas", "🧠 Analisis & Rekomendasi", "💬 Chatbot"])

# --------------------------------------------------------------------------------------
# Tab 1: profil dan unggah
# --------------------------------------------------------------------------------------
with tab_data:
    left, right = st.columns(2, gap="large")

    with left:
        st.subheader("Profil pengguna")
        form_uid = ws.next_user_id() if is_new else uid
        p = profile or {}
        with st.form(f"profil_{form_uid}"):
            name = st.text_input("Nama", value=p.get("name", ""))
            age = st.number_input("Usia (minimal 18 tahun)", min_value=10, max_value=100,
                                  value=int(p.get("age", 25)), step=1)
            level = st.selectbox("Level kebugaran", eb.FITNESS_LEVELS,
                                 index=eb.FITNESS_LEVELS.index(p.get("fitness_level", "beginner")))
            pref = st.selectbox("Aktivitas favorit", eb.ACTIVITY_PREFS,
                                index=eb.ACTIVITY_PREFS.index(p.get("preferred_activity", "running")),
                                format_func={"running": "Lari", "walking": "Jalan kaki",
                                             "both": "Lari dan jalan kaki"}.get)
            target = st.number_input("Target aktivitas per minggu (menit)", min_value=10, max_value=1000,
                                     value=int(p.get("weekly_target_minutes", 120)), step=10)
            goal = st.text_input("Tujuan pribadi", value=p.get("personal_goal", ""),
                                 placeholder="mis. meningkatkan stamina")
            submitted = st.form_submit_button("Simpan profil", type="primary")
        if submitted:
            try:
                if index_error:
                    raise RuntimeError(f"Vector database belum siap: {index_error}")
                saved = ws.save_user(form_uid, name, age, level, pref, target, goal)
                state["_select_user"] = saved
                flash("success", f"Profil {saved} tersimpan.")
                st.rerun()
            except (ValueError, RuntimeError) as e:
                st.error(str(e))
        if profile and int(profile["age"]) < eb.MIN_ADULT_AGE:
            st.warning("Usia di bawah 18 tahun: pedoman CDC di Knowledge Base berlaku untuk dewasa, "
                       "jadi angka anjuran tidak dipakai. Tanyakan pada dokter atau guru olahraga.")

    with right:
        st.subheader("Unggah file aktivitas")
        if is_new:
            st.info("Simpan profil dulu, baru unggah file aktivitas.")
        else:
            st.caption(f"File akan diproses sebagai milik **{uid}**. Kolom wajib: `date`, `activity_type` "
                       "(running/walking), `distance_km`, `duration_min`. Detak jantung boleh kosong. "
                       "Tanggal `YYYY-MM-DD` atau `DD/MM/YYYY`; durasi menit atau `mm:ss`.")
            up = st.file_uploader("CSV atau JSON", type=["csv", "json"], key=f"upload_{uid}")
            mode = st.radio("Jika sudah ada data", ["replace", "append"], horizontal=True,
                            format_func={"replace": "Ganti semua aktivitasku",
                                         "append": "Tambahkan ke yang ada"}.get)
            c1, c2 = st.columns(2)
            c1.download_button("Unduh contoh format CSV", eb.TEMPLATE_CSV, "contoh_aktivitas.csv",
                               "text/csv", width="stretch")
            if c2.button("Proses file", type="primary", disabled=up is None, width="stretch"):
                try:
                    with st.spinner("Memvalidasi dan membersihkan data..."):
                        rep = ws.import_activities(uid, up.getvalue(), up.name, mode)
                    state.import_reports[uid] = rep
                    st.success(f"{rep['rows_clean']} dari {rep['rows_in_file']} baris dipakai.")
                except ValueError as e:
                    st.error(str(e))

            rep = state.import_reports.get(uid)
            if rep:
                st.caption("Laporan pemrosesan terakhir")
                st.write(f"Dipakai: **{rep['rows_clean']}** · Ditolak: **{rep['rows_rejected']}** "
                         f"(dari {rep['rows_in_file']} baris di file)")
                if rep["fixes"]:
                    st.write("Perbaikan otomatis: " + ", ".join(f"{k} ×{v}" for k, v in rep["fixes"].items()))
                if rep["other_user_ids_overridden"]:
                    st.warning("File berisi user_id lain (" + ", ".join(rep["other_user_ids_overridden"])
                               + "); semua baris tetap dianggap milik " + uid + ".")
                if rep["rows_rejected"]:
                    with st.expander("Baris yang ditolak"):
                        st.dataframe(rep["rejected"], width="stretch", hide_index=True)

# --------------------------------------------------------------------------------------
# Data dashboard (dipakai tab 2 dan 3)
# --------------------------------------------------------------------------------------
dash = None if is_new else ws.dashboard(uid)

def need_data_notice():
    if is_new:
        st.info("Pilih pengguna atau simpan profil baru di tab **Profil & Data**.")
    else:
        st.info("Belum ada data aktivitas untuk pengguna ini. Unggah file di tab **Profil & Data**.")

# --------------------------------------------------------------------------------------
# Tab 2: Ringkasan Aktivitas
# --------------------------------------------------------------------------------------
with tab_sum:
    if not dash:
        need_data_notice()
    else:
        sm = dash["summary"]
        st.subheader(f"Ringkasan Aktivitas · {dash['name']}")
        m = st.columns(5)
        m[0].metric("Total sesi", sm["sessions"])
        m[1].metric("Total jarak", fmt_num(sm["distance_km"], 2, " km"))
        m[2].metric("Total durasi", fmt_num(sm["duration_min"], 0, " menit"))
        m[3].metric("Pace rata-rata", fmt_pace(sm["avg_pace"]))
        m[4].metric("Detak jantung", fmt_num(sm["avg_hr"], 0, " bpm"),
                    help=f"Rata-rata seluruh sesi. Maksimum tercatat {fmt_num(sm['max_hr'], 0)} bpm; "
                         f"{sm['sessions_without_hr']} sesi tanpa data detak jantung.")

        wk = dash["weekly"].copy()
        wk["Minggu"] = wk["week_start"].dt.strftime("%d %b")
        wk = wk.set_index("Minggu")
        g1, g2 = st.columns(2)
        with g1:
            st.markdown("**Jarak per minggu (km)**")
            st.bar_chart(wk[["total_distance_km"]].rename(columns={"total_distance_km": "Jarak (km)"}))
            st.markdown("**Pace rata-rata per minggu (menit/km, lebih kecil = lebih cepat)**")
            st.line_chart(wk[["avg_pace_min_per_km"]].rename(columns={"avg_pace_min_per_km": "Pace"}))
        with g2:
            st.markdown("**Durasi per minggu vs target (menit)**")
            st.line_chart(wk[["total_duration_min", "weekly_target_minutes"]].rename(
                columns={"total_duration_min": "Durasi", "weekly_target_minutes": "Target"}))
            st.markdown("**Detak jantung rata-rata per minggu (bpm)**")
            st.line_chart(wk[["avg_heart_rate"]].rename(columns={"avg_heart_rate": "Detak jantung"}))
        st.caption("Minggu tanpa aktivitas ditampilkan sebagai celah pada grafik garis.")

        with st.expander("Tabel aktivitas"):
            a = dash["activities"][["date", "activity_type", "distance_km", "duration_min", "pace_text",
                                    "avg_heart_rate", "max_heart_rate", "cleaning_notes"]]
            st.dataframe(a, width="stretch", hide_index=True)
        with st.expander("Ringkasan mingguan"):
            st.dataframe(dash["weekly"].drop(columns=["user_id"]), width="stretch", hide_index=True)

# --------------------------------------------------------------------------------------
# Tab 3: Analisis dan Rekomendasi
# --------------------------------------------------------------------------------------
with tab_ana:
    if not dash:
        need_data_notice()
    else:
        perf, rec = dash["performance"], dash["recommendation"]
        st.subheader("Analisis Performa")
        badge = {"membaik": "🟢", "stabil": "🟡", "menurun": "🔴"}.get(perf["trend"], "⚪")
        st.markdown(f"{badge} {dash['narrative']}")
        a1, a2, a3 = st.columns(3)
        a1.metric("Pace 3 minggu pertama", f"{perf['pace_first']:.2f} menit/km")
        a2.metric("Pace 3 minggu terakhir", f"{perf['pace_last']:.2f} menit/km",
                  f"{perf['pace_change_percent']:+.1f}%", delta_color="inverse")
        a3.metric("Target mingguan tercapai", f"{perf['weeks_target_met']} dari {perf['active_weeks']} minggu aktif")

        st.subheader("Rekomendasi Target Minggu Depan")
        r1, r2 = st.columns(2)
        r1.metric("Jarak", f"{rec['recommended_distance_km']:.1f} km")
        r2.metric("Durasi", f"{rec['recommended_duration_min']:.0f} menit")
        st.caption("Rekomendasi dihitung secara heuristik dari riwayat aktivitasmu, bukan saran medis. "
                   "Sesuaikan dengan kondisi tubuhmu dan jangan menaikkan beban secara drastis.")

        if st.button("💬 Minta PaceMate menjelaskan di chatbot"):
            state["pending_prompt"] = SUGGESTIONS[0][1]
            st.info("Pertanyaan dikirim. Jawabannya ada di tab **Chatbot**.")

# --------------------------------------------------------------------------------------
# Tab 4: Chatbot
# --------------------------------------------------------------------------------------
def render_meta(meta):
    if meta.get("health_flag"):
        st.warning("Pesanmu menyebut keluhan kesehatan. PaceMate menyarankan berkonsultasi dengan dokter "
                   "sebelum melanjutkan atau menambah latihan. Jika gejalanya berat (nyeri dada, pingsan, "
                   "sesak napas hebat), hentikan aktivitas dan segera cari pertolongan medis (IGD, 112/119).")
    tools = ", ".join(dict.fromkeys(meta.get("tools_used", []))) or "tanpa tool"
    mems = meta.get("memories_used", [])
    st.caption(f"🛠 Tool: {tools} · 🧠 Ingatan dipakai: {', '.join(mems) if mems else '-'}")
    if mems:
        with st.expander("Lihat ingatan yang dipakai"):
            try:
                for cid, text in eb.memory_texts(mems).items():
                    st.markdown(f"**{cid}**")
                    st.text(text)
            except Exception as e:  # noqa: BLE001
                st.caption(f"Ingatan tidak bisa ditampilkan: {e}")


with tab_chat:
    if is_new:
        need_data_notice()
    else:
        sid = state.sessions[uid]
        key = f"{uid}_{sid}"
        msgs = state.chats.setdefault(key, [])
        if int(profile["age"]) < eb.MIN_ADULT_AGE:
            st.warning("Pengguna ini di bawah 18 tahun; PaceMate tidak menerapkan angka anjuran CDC dewasa.")

        cols = st.columns(len(SUGGESTIONS))
        for i, (label, q) in enumerate(SUGGESTIONS):
            if cols[i].button(label, key=f"sug_{i}", width="stretch"):
                state["pending_prompt"] = q

        if not msgs:
            st.caption("Tanyakan soal riwayat aktivitasmu, panduan latihan (NHS, CDC), atau hal yang pernah "
                       "kamu ceritakan. Percakapan disimpan sebagai ingatan jangka panjang.")
        for m in msgs:
            with st.chat_message(m["role"]):
                st.markdown(m["content"])
                if m["role"] == "assistant":
                    render_meta(m["meta"])

        prompt = st.chat_input("Tanya PaceMate...") or state.pop("pending_prompt", None)
        if prompt:
            with st.chat_message("user"):
                st.markdown(prompt)
            try:
                if index_error:
                    raise RuntimeError(f"Vector database belum siap: {index_error}")
                agent = get_agent()
                with st.chat_message("assistant"):
                    with st.spinner("PaceMate sedang berpikir..."):
                        r = agent.chat(uid, prompt, sid)
                    st.markdown(r["reply"])
                    meta = {k: r[k] for k in ("tools_used", "memories_used", "health_flag")}
                    render_meta(meta)
                msgs.append({"role": "user", "content": prompt})
                msgs.append({"role": "assistant", "content": r["reply"], "meta": meta})
            except Exception as e:  # noqa: BLE001 - LLM belum diatur, kuota habis, jaringan, dll.
                st.error(f"Chatbot belum bisa menjawab: {e}")
