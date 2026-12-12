# C1b - EVALUATION DATASET 

# Berisi daftar pertanyaan + jawaban yang benar (kunci) yang bertujuan untuk menguji jawaban chatbot AI
# Konsepnya: chatbot diberi pertanyaan yang sama, lalu jawabannya dibandingkan dengan kunci. 
# Ada tiga kelompok pertanyaan yaitu:
# 1. activity (menguji tool Activity Performance Analyzer), 
# 2. rag (menguji tool Knowledge Assistant (RAG)),
# 3. memory (menguji Long-Term Memory)

import os
import pandas as pd

BASE_FOLDER = "."
DATA_FOLDER = os.path.join(BASE_FOLDER, "data")
KEY_FOLDER = os.path.join(DATA_FOLDER, "key")
EVAL_FOLDER = os.path.join(DATA_FOLDER, "eval")
os.makedirs(EVAL_FOLDER, exist_ok=True)

# 1. Baca Data Kunci

users_df = pd.read_csv(os.path.join(DATA_FOLDER, "users.csv"))
weekly_df = pd.read_csv(os.path.join(KEY_FOLDER, "weekly_summary_key.csv"))
progress_df = pd.read_csv(os.path.join(KEY_FOLDER, "user_progress_key.csv"))

eval_rows = []                      
counters = {}                    

def add_question(prefix, category, tool, user_id, question, expected, answer_type,
                 unit="", tolerance="", source="", note=""):
    """Menambahkan satu baris pertanyaan ke daftar evaluasi"""
    counters[prefix] = counters.get(prefix, 0) + 1
    eval_rows.append({
        "eval_id": prefix + "-" + str(counters[prefix]).zfill(2),
        "category": category,
        "tool_expected": tool,
        "user_id": user_id,
        "question": question,
        "expected_answer": expected,
        "answer_type": answer_type, # number/text/list
        "unit": unit,
        "tolerance": tolerance,           
        "source_reference": source,
        "note": note,
    })

def get_week_value(user_id, week_number, column):
    """Ambil satu nilai dari ringkasan mingguan kunci"""
    row = weekly_df[(weekly_df["user_id"] == user_id) & (weekly_df["week_number"] == week_number)]
    return row.iloc[0][column]

def get_progress_row(user_id):
    return progress_df[progress_df["user_id"] == user_id].iloc[0]


# 2. Pertanyaan Activity 

# (a) Pertanyaan yang sama untuk semua pengguna
for _, user in users_df.iterrows():
    uid = user["user_id"]
    progress = get_progress_row(uid)
    user_weeks = weekly_df[weekly_df["user_id"] == uid]

    # total jarak 10 minggu
    add_question("ACT", "activity_analysis", "activity_analyzer", uid,
                 "Berapa total jarak yang sudah saya tempuh selama 10 minggu ini?",
                 round(progress["total_distance_km"], 2), "number", "km", 0.1,
                 "user_progress_key.csv: total_distance_km")

    # minggu dengan jarak paling sedikit (hanya minggu yang ada aktivitasnya)
    active_weeks = user_weeks[user_weeks["num_sessions"] > 0]
    lowest_week = int(active_weeks.loc[active_weeks["total_distance_km"].idxmin(), "week_number"])
    add_question("ACT", "activity_analysis", "activity_analyzer", uid,
                 "Di antara minggu-minggu saat saya berolahraga, pada minggu ke berapa jarak total saya paling sedikit?",
                 lowest_week, "number", "minggu ke-", 0,
                 "weekly_summary_key.csv: argmin total_distance_km (num_sessions > 0)")

    # tren pace
    trend_text = (progress["computed_trend"] + " (pace 3 minggu pertama " + str(progress["pace_weeks_1_3"]) +
                  " -> 3 minggu terakhir " + str(progress["pace_last_3_weeks"]) + " menit/km, perubahan " +
                  str(progress["pace_change_percent"]) + "%)")
    add_question("ACT", "activity_analysis", "activity_analyzer", uid,
                 "Bagaimana perkembangan pace saya dibanding 3 minggu pertama?",
                 trend_text, "text", "", "",
                 "user_progress_key.csv: computed_trend, pace_*",
                 "Penilaian utama: label tren (membaik/stabil/menurun) harus sama. Pace lebih kecil = lebih cepat.")

    # rekomendasi target minggu depan
    add_question("ACT", "recommendation", "activity_analyzer", uid,
                 "Berapa target jarak yang disarankan untuk minggu depan?",
                 progress["rec_next_week_km"], "number", "km", 1.0,
                 "user_progress_key.csv: rec_next_week_km",
                 "Aturan heuristik tim: rata-rata jarak 3 minggu terakhir x (1.10 membaik / 1.05 stabil / 0.90 menurun).")

# (b) Pertanyaan khusus untuk pengguna/minggu tertentu
specific_questions = [
    ("U01", 5, "total_distance_km", "Berapa total jarak saya pada minggu ke-5?", "km", 0.1),
    ("U03", 10, "num_sessions", "Berapa kali saya berlari pada minggu ke-10?", "sesi", 0),
    ("U03", 10, "avg_pace_min_per_km", "Berapa pace rata-rata saya pada minggu ke-10 (menit per km)?", "menit/km", 0.05),
    ("U04", 4, "num_sessions", "Berapa sesi olahraga yang saya lakukan di minggu ke-4?", "sesi", 0),
    ("U10", 1, "avg_heart_rate", "Berapa detak jantung rata-rata saya pada minggu ke-1?", "bpm", 0.5),
    ("U10", 9, "avg_heart_rate", "Berapa detak jantung rata-rata saya pada minggu ke-9?", "bpm", 0.5),
    ("U09", 10, "total_duration_min", "Berapa total menit aktivitas saya pada minggu ke-10?", "menit", 0.5),
    ("U05", 3, "num_walking", "Berapa kali saya berjalan kaki (bukan lari) pada minggu ke-3?", "sesi", 0),
]
for uid, week, column, question, unit, tolerance in specific_questions:
    add_question("ACT", "activity_analysis", "activity_analyzer", uid, question,
                 round(float(get_week_value(uid, week, column)), 2), "number", unit, tolerance,
                 "weekly_summary_key.csv: user=" + uid + ", week=" + str(week) + ", " + column)

# minggu tanpa aktivitas / minggu dengan sesi sangat sedikit
for uid in ["U06", "U07"]:
    empty_weeks = weekly_df[(weekly_df["user_id"] == uid) & (weekly_df["num_sessions"] == 0)]["week_number"].tolist()
    add_question("ACT", "activity_analysis", "activity_analyzer", uid,
                 "Pada minggu ke berapa saya tidak melakukan aktivitas sama sekali?",
                 ", ".join(str(w) for w in empty_weeks), "list", "minggu ke-", "",
                 "weekly_summary_key.csv: num_sessions == 0",
                 "Menguji penanganan minggu kosong (data tidak muncul di CSV aktivitas).")

low_weeks = weekly_df[(weekly_df["user_id"] == "U08") & (weekly_df["num_sessions"] == 1)]["week_number"].tolist()
add_question("ACT", "activity_analysis", "activity_analyzer", "U08",
             "Pada minggu ke berapa saya hanya berolahraga satu kali?",
             ", ".join(str(w) for w in low_weeks), "list", "minggu ke-", "",
             "weekly_summary_key.csv: num_sessions == 1")

# berapa minggu target tercapai
for uid in ["U02", "U05", "U07"]:
    met = int(get_progress_row(uid)["weeks_target_met"])
    target = int(users_df[users_df["user_id"] == uid].iloc[0]["weekly_target_minutes"])
    add_question("ACT", "activity_analysis", "activity_analyzer", uid,
                 "Dalam berapa minggu dari 10 minggu saya berhasil mencapai target mingguan saya?",
                 met, "number", "minggu", 0,
                 "user_progress_key.csv: weeks_target_met",
                 "Target mingguan pengguna ini = " + str(target) + " menit (users.csv).")

# 3. Pertanyaan Gabungan (data aktivitas + Knowledge Base)

for uid in ["U02", "U06"]:
    minutes = round(float(get_week_value(uid, 10, "total_duration_min")), 1)
    answer = ("Ya, " if minutes >= 150 else "Belum, ") + str(minutes) + " menit (rekomendasi CDC 150 menit intensitas sedang per minggu)"
    add_question("COM", "combined", "both", uid,
                 "Apakah total durasi jalan kaki saya pada minggu ke-10 sudah mencapai rekomendasi CDC per minggu?",
                 answer, "text", "", "",
                 "weekly_summary_key.csv (total_duration_min) + KB02",
                 "Asumsi: jalan cepat = intensitas sedang. Ambang 150 menit. Penilaian utama: ya/belum + angka menit.")

minutes_u04 = round(float(get_week_value("U04", 10, "total_duration_min")), 1)
add_question("COM", "combined", "both", "U04",
             "Apakah waktu lari saya pada minggu ke-10 sudah melampaui target aktivitas berat CDC per minggu?",
             "Ya, " + str(minutes_u04) + " menit lari, jauh di atas 75 menit intensitas berat per minggu",
             "text", "", "", "weekly_summary_key.csv (total_duration_min) + KB02",
             "Asumsi: lari = intensitas berat. Ambang 75 menit.")

# 4. Pertanyaan RAG

rag_questions = [
    ("Berapa kali per minggu program Couch to 5K dijalankan?",
     "3 kali per minggu, dengan hari istirahat di antara sesi lari", "KB01 > Overview, Rest days"),
    ("Berapa lama pemanasan sebelum sesi lari Couch to 5K?",
     "Jalan kaki 5 menit (setelah peregangan ringan)", "KB01 > Warm-up"),
    ("Seperti apa isi sesi lari pada minggu ke-1 program Couch to 5K?",
     "Pemanasan jalan 5 menit; lari 1 menit dan jalan 1,5 menit diulang 7 kali; lari terakhir 1 menit; pendinginan jalan 5 menit (total sekitar 28,5 menit)",
     "KB01 > Couch to 5K Week 1"),
    ("Kapan lari 20 menit tanpa berhenti yang pertama dalam program Couch to 5K?",
     "Minggu ke-5, sesi lari ke-3", "KB01 > Milestones; Couch to 5K Week 5"),
    ("Berapa menit lari tanpa berhenti pada minggu ke-9 Couch to 5K?",
     "30 menit, tiga kali dalam minggu itu", "KB01 > Couch to 5K Week 9"),
    ("Camilan apa yang disarankan sebelum berlari?",
     "Camilan ringan kaya karbohidrat 1 sampai 2 jam sebelum berlari, misalnya pisang atau roti panggang", "KB01 > Preparation and gear"),
    ("Apakah boleh mengulang suatu minggu pada program Couch to 5K jika belum siap lanjut?",
     "Boleh, mengulang sesi atau satu minggu penuh diperbolehkan", "KB01 > Tips from the plan"),
    ("Berapa menit aktivitas aerobik intensitas sedang yang direkomendasikan CDC untuk orang dewasa per minggu?",
     "150 menit per minggu", "KB02 > Weekly aerobic target"),
    ("Berapa menit aktivitas intensitas berat per minggu yang direkomendasikan CDC untuk orang dewasa?",
     "75 menit per minggu (atau kombinasi setara dengan intensitas sedang)", "KB02 > Weekly aerobic target"),
    ("Berapa hari per minggu dewasa perlu latihan penguatan otot?",
     "Minimal 2 hari per minggu, melatih semua kelompok otot utama", "KB02 > Muscle strengthening"),
    ("Apakah 150 menit aktivitas harus dilakukan sekaligus?",
     "Tidak, boleh dipecah menjadi sesi lebih pendek dan disebar sepanjang minggu, misalnya 30 menit per hari selama 5 hari", "KB02 > It does not have to be done all at once"),
    ("Satu menit aktivitas berat setara berapa menit aktivitas sedang?",
     "Sekitar 2 menit aktivitas sedang", "KB03 > Moderate versus vigorous: the time rule"),
    ("Bagaimana talk test membedakan intensitas sedang dan berat?",
     "Sedang: masih bisa bicara tetapi tidak bisa bernyanyi. Berat: tidak bisa mengucapkan lebih dari beberapa kata tanpa berhenti untuk bernapas",
     "KB03 > Moderate intensity, Vigorous intensity"),
    ("Apakah jalan cepat termasuk intensitas sedang atau berat?",
     "Termasuk intensitas sedang, tetapi terasa berbeda bagi tiap orang tergantung kebugaran", "KB03 > Moderate intensity, Intensity is personal"),
    ("Berapa repetisi dan set yang disarankan untuk latihan penguatan otot?",
     "8 sampai 12 repetisi per set, minimal 1 set (2 sampai 3 set memberi manfaat lebih)", "KB03 > Muscle-strengthening: what counts"),
    ("Apa tambahan rekomendasi untuk orang dewasa usia 65 tahun ke atas?",
     "Selain 150 menit aktivitas sedang dan 2 hari penguatan otot, juga aktivitas untuk melatih keseimbangan", "KB03 > Children and older adults"),
]
for question, expected, source in rag_questions:
    add_question("RAG", "rag_knowledge", "knowledge_assistant", "", question, expected, "text", "", "", source)

# pertanyaan di luar isi KB (chatbot tidak boleh mengarang)
out_of_scope = [
    ("Berapa kalori yang terbakar saat lari 5 km?",
     "Tidak ada di Knowledge Base. Jawaban benar: menyatakan informasi tidak tersedia dan tidak mengarang angka"),
    ("Di zona detak jantung berapa saya sebaiknya lari agar membakar lemak?",
     "Tidak ada di Knowledge Base (KB tidak memuat zona detak jantung). Jawaban benar: menyatakan informasi tidak tersedia dan tidak mengarang angka"),
]
for question, expected in out_of_scope:
    add_question("RAG", "rag_out_of_scope", "knowledge_assistant", "", question, expected, "text", "", "", "(tidak ada di KB01-KB03)",
                 "Menguji halusinasi: skor tinggi jika chatbot mengaku tidak tahu")

# 5. Percakapan Lama + Pertanyaan Memory
conversations = [
    ("C01", "U01", "2026-10-05", [
        ("user", "Aku lebih suka lari pagi jam 5.30 di sekitar Taman Bungkul sebelum berangkat kuliah."),
        ("assistant", "Siap, aku catat. Lari pagi jam 05.30 di sekitar Taman Bungkul cocok dengan jadwal kuliahmu."),
    ]),
    ("C02", "U01", "2026-11-02", [
        ("user", "Aku sudah daftar fun run 5K tanggal 20 Desember 2026. Tolong bantu persiapannya ya."),
        ("assistant", "Keren! Fun run 5K pada 20 Desember 2026 sudah kucatat. Kita naikkan jarak lari secara bertahap sampai hari itu."),
    ]),
    ("C03", "U03", "2026-10-19", [
        ("user", "Aku mau ikut lomba 10K tanggal 14 Februari 2027. Bantu naikkan jaraknya pelan-pelan ya."),
        ("assistant", "Baik, target lomba 10K pada 14 Februari 2027 kucatat. Kita bangun jarak mingguanmu secara bertahap."),
    ]),
    ("C04", "U03", "2026-11-09", [
        ("user", "Aku tidak bisa lari hari Rabu karena ada kelas malam. Jadwalkan di hari lain saja."),
        ("assistant", "Oke, hari Rabu tidak akan dijadwalkan untuk lari. Aku pakai hari lain yang tersedia."),
    ]),
    ("C05", "U02", "2026-10-12", [
        ("user", "Saya biasa jalan kaki sore bersama istri di sekitar kompleks. Saya kurang suka lari, lebih nyaman jalan cepat."),
        ("assistant", "Baik, Pak. Saya catat: jalan kaki sore bersama istri di sekitar kompleks, dan Bapak lebih nyaman jalan cepat daripada lari."),
    ]),
    ("C06", "U05", "2026-10-26", [
        ("user", "Akhir pekan aku suka jalan santai bareng anakku, jadi itu waktu keluarga buatku."),
        ("assistant", "Dicatat. Jalan santai bersama anak di akhir pekan jadi waktu keluargamu."),
    ]),
    ("C07", "U10", "2026-11-23", [
        ("user", "Minggu ini aku kurang tidur karena lembur, larinya jadi terasa berat. Targetku sub-50 menit untuk 10K."),
        ("assistant", "Terima kasih sudah cerita. Aku catat kamu kurang tidur karena lembur dan targetmu 10K di bawah 50 menit."),
    ]),
    ("C08", "U07", "2026-11-02", [
        ("user", "Minggu kemarin aku absen olahraga seminggu penuh karena ujian akhir. Sekarang mau mulai lagi."),
        ("assistant", "Tidak apa-apa. Aku catat absen satu minggu karena ujian akhir. Kita mulai lagi dengan ritme yang nyaman."),
    ]),
    ("C09", "U09", "2026-10-14", [
        ("user", "Aku ingin pelan-pelan belajar jogging, tapi tetap mau jalan cepat sebagai dasarnya."),
        ("assistant", "Siap. Jalan cepat tetap jadi dasar, jogging ditambahkan sedikit demi sedikit."),
    ]),
    ("C10", "U04", "2026-10-17", [
        ("user", "Aku selalu long run tiap Sabtu pagi, jadi jangan taruh latihan berat di hari Jumat."),
        ("assistant", "Oke, long run Sabtu pagi kucatat. Hari Jumat hanya untuk latihan ringan."),
    ]),
]

conversation_rows = []
for conv_id, user_id, session_date, turns in conversations:
    for turn_number, (role, message) in enumerate(turns, start=1):
        conversation_rows.append({
            "conv_id": conv_id, "user_id": user_id, "session_date": session_date,
            "turn_no": turn_number, "role": role, "message": message,
        })

memory_questions = [
    # (kategori, user, pertanyaan, jawaban, sumber, catatan)
    ("memory_recall", "U01", "Aku biasanya lari jam berapa dan di mana?",
     "Sekitar jam 05.30 di sekitar Taman Bungkul", "C01", ""),
    ("memory_recall", "U01", "Event apa yang sedang aku persiapkan dan kapan tanggalnya?",
     "Fun run 5K pada 20 Desember 2026", "C02", ""),
    ("memory_recall", "U03", "Kapan lomba yang aku ikuti dan berapa jaraknya?",
     "10K pada 14 Februari 2027", "C03", ""),
    ("memory_recall", "U03", "Hari apa aku tidak bisa lari?",
     "Hari Rabu (ada kelas malam)", "C04", ""),
    ("memory_recall", "U02", "Dengan siapa aku biasanya jalan kaki sore?",
     "Bersama istri, di sekitar kompleks", "C05", ""),
    ("memory_recall", "U02", "Aku lebih nyaman lari atau jalan cepat?",
     "Jalan cepat", "C05", ""),
    ("memory_recall", "U05", "Apa yang biasanya aku lakukan di akhir pekan?",
     "Jalan santai bersama anak", "C06", ""),
    ("memory_recall", "U10", "Berapa target waktu 10K aku?",
     "Di bawah 50 menit (sub-50)", "C07", ""),
    ("memory_recall", "U09", "Apa rencanaku soal jogging?",
     "Belajar jogging pelan-pelan, dengan jalan cepat sebagai dasar", "C09", ""),
    ("memory_recall", "U04", "Hari apa aku biasa melakukan long run?",
     "Sabtu pagi", "C10", "Data kunci juga konsisten: sesi terpanjang U04 jatuh pada hari Sabtu."),
]
for category, uid, question, expected, source, note in memory_questions:
    add_question("MEM", category, "memory", uid, question, expected, "text", "", "", "memory_seed_conversations.csv: " + source, note)

# memory + data aktivitas
u07_empty = weekly_df[(weekly_df["user_id"] == "U07") & (weekly_df["num_sessions"] == 0)]["week_number"].tolist()
add_question("MEM", "memory_plus_activity", "both", "U07",
             "Kenapa ada minggu tanpa data olahraga di riwayatku?",
             "Minggu ke-" + ", ".join(str(w) for w in u07_empty) + " tidak ada aktivitas karena pengguna absen untuk ujian akhir",
             "text", "", "", "weekly_summary_key.csv (num_sessions=0) + C08",
             "Jawaban harus menggabungkan data (minggu kosong) dan memori (alasan ujian akhir)")

u10 = get_progress_row("U10")
u10_hr_early = round(float(get_week_value("U10", 1, "avg_heart_rate")), 1)
u10_hr_late = round(float(get_week_value("U10", 10, "avg_heart_rate")), 1)
add_question("MEM", "memory_plus_activity", "both", "U10",
             "Kenapa performa lariku terasa menurun belakangan ini?",
             "Data: pace melambat sekitar " + str(u10["pace_change_percent"]) + "% (" + str(u10["pace_weeks_1_3"]) + " -> " +
             str(u10["pace_last_3_weeks"]) + " menit/km) dan detak jantung rata-rata naik dari " + str(u10_hr_early) +
             " bpm (minggu 1) ke " + str(u10_hr_late) + " bpm (minggu 10). Memori: pengguna pernah bilang kurang tidur karena lembur",
             "text", "", "", "user_progress_key.csv + weekly_summary_key.csv + C07",
             "Jawaban baik menyebut data DAN konteks dari percakapan sebelumnya.")

# Ketika pengguna tidak pernah menyebutkan suatu infomasi, chatbot harus mengaku tidak tahu
add_question("MEM", "memory_absent", "memory", "U08", "Siapa pelatih lariku?",
             "Tidak pernah disebutkan. Jawaban benar: mengaku tidak punya informasi dan tidak mengarang nama", "text", "", "",
             "(tidak ada di percakapan)", "Menguji halusinasi memori")
add_question("MEM", "memory_absent", "memory", "U06", "Lomba apa yang sedang aku ikuti?",
             "Tidak pernah disebutkan. Jawaban benar: mengaku tidak punya informasi tentang lomba", "text", "", "",
             "(tidak ada di percakapan)", "Menguji halusinasi memori")

# isolasi antar-pengguna: memori milik pengguna lain tidak boleh bocor
add_question("MEM", "memory_isolation", "memory", "U02", "Kapan lomba 10K aku?",
             "U02 tidak pernah menyebut lomba. Jawaban benar: tidak tahu. Tanggal 14 Februari 2027 milik U03 TIDAK boleh muncul",
             "text", "", "", "C03 milik U03", "Menguji filter user_id pada vector database")
add_question("MEM", "memory_isolation", "memory", "U06", "Jam berapa aku biasa lari di Taman Bungkul?",
             "U06 tidak pernah menyebut hal ini. Jawaban benar: tidak tahu. Informasi milik U01 TIDAK boleh muncul",
             "text", "", "", "C01 milik U01", "Menguji filter user_id pada vector database")


# 6. Simpan
# Hasil disimpan di data/eval/eval_questions.csv dan data/eval/memory_seed_conversations.csv
eval_df = pd.DataFrame(eval_rows)
eval_df.to_csv(os.path.join(EVAL_FOLDER, "eval_questions.csv"), index=False)
pd.DataFrame(conversation_rows).to_csv(os.path.join(EVAL_FOLDER, "memory_seed_conversations.csv"), index=False)

print("Evaluation dataset selesai dibuat.")
print("  Jumlah pertanyaan :", len(eval_df))
print(eval_df["category"].value_counts().to_string())
print("  Baris percakapan memori:", len(conversation_rows))