# C1 - GENERATOR DATA AKTIVITAS SINTETIS CHATBOT AI

import os
import random
from datetime import date, timedelta
import pandas as pd
random.seed(1227)  

BASE_FOLDER = "."                       
DATA_FOLDER = os.path.join(BASE_FOLDER, "data")
KEY_FOLDER = os.path.join(DATA_FOLDER, "key")

START_DATE = date(2026, 9, 28)          
NUMBER_OF_WEEKS = 10                    
TREND_LIMIT_PERCENT = 2.0 # Batas perubahan pace (dalam persen) untuk menentukan label tren

os.makedirs(DATA_FOLDER, exist_ok=True)
os.makedirs(KEY_FOLDER, exist_ok=True)

# 1. Definisi 10 persona
# Penjelasan kolom penting:
# - usual_days        : hari latihan yang biasa dipakai (0=Senin ... 6=Minggu)
# - session_pattern   : urutan jenis sesi dalam seminggu (diulang berputar)
# - run / walk        : (nilai minggu-1, nilai minggu-10) untuk jarak (km),
#                       pace (menit/km) dan detak jantung rata-rata (bpm)
# - long_day_factor   : pengali jarak untuk hari Sabtu (long run)
# - sessions_override : {minggu: jumlah sesi} untuk minggu "bolong"
# - pace_adjust       : {minggu: tambahan pace} -> membuat performa turun
# - hr_adjust         : {minggu: tambahan bpm}
# - feeling_base      : skor perasaan dasar (1-5) untuk weekly check-in

PERSONAS = [
    {
        "user_id": "U01", "name": "Rina Aprilia", "age": 22, "fitness_level": "beginner",
        "preferred_activity": "running", "weekly_target_minutes": 70,
        "personal_goal": "meningkatkan stamina",
        "persona_trend": "membaik",
        "description": "Pemula lari, 3x seminggu, jarak dan pace membaik stabil",
        "sessions_per_week": 3, "usual_days": [0, 2, 5], "session_pattern": ["run"],
        "run": {"dist": (2.0, 4.5), "pace": (8.9, 7.7), "hr": (168, 156)},
        "long_day_factor": 1.0, "feeling_base": 4,
    },
    {
        "user_id": "U02", "name": "Budi Santoso", "age": 54, "fitness_level": "intermediate",
        "preferred_activity": "walking", "weekly_target_minutes": 150,
        "personal_goal": "menjaga kebugaran",
        "persona_trend": "stabil",
        "description": "Jalan kaki rutin 5x seminggu, performa konsisten (stabil)",
        "sessions_per_week": 5, "usual_days": [0, 1, 3, 4, 6], "session_pattern": ["walk"],
        "walk": {"dist": (3.6, 3.7), "pace": (10.7, 10.7), "hr": (112, 111)},
        "long_day_factor": 1.0, "feeling_base": 4,
    },
    {
        "user_id": "U03", "name": "Sari Wulandari", "age": 17, "fitness_level": "intermediate",
        "preferred_activity": "running", "weekly_target_minutes": 160,
        "personal_goal": "meningkatkan jarak tempuh",
        "persona_trend": "membaik",
        "description": "Pelari menengah, jarak naik, ada long run hari Sabtu",
        "sessions_per_week": 4, "usual_days": [1, 3, 4, 5], "session_pattern": ["run"],
        "run": {"dist": (5.0, 8.0), "pace": (6.2, 5.6), "hr": (160, 154)},
        "long_day_factor": 1.4, "feeling_base": 4,
    },
    {
        "user_id": "U04", "name": "Dimas Prakoso", "age": 35, "fitness_level": "advanced",
        "preferred_activity": "running", "weekly_target_minutes": 240,
        "personal_goal": "meningkatkan stamina",
        "persona_trend": "stabil",
        "description": "Pelari mahir 5x seminggu, performa tinggi dan stabil",
        "sessions_per_week": 5, "usual_days": [0, 1, 3, 4, 5], "session_pattern": ["run"],
        "run": {"dist": (9.0, 9.2), "pace": (4.9, 4.9), "hr": (152, 152)},
        "long_day_factor": 1.5, "feeling_base": 4,
    },
    {
        "user_id": "U05", "name": "Ayu Lestari", "age": 31, "fitness_level": "beginner",
        "preferred_activity": "both", "weekly_target_minutes": 100,
        "personal_goal": "menjaga kebugaran",
        "persona_trend": "membaik",
        "description": "Pemula, bergantian lari dan jalan, performa naik",
        "sessions_per_week": 4, "usual_days": [0, 2, 4, 6], "session_pattern": ["run", "walk"],
        "run": {"dist": (2.0, 3.5), "pace": (8.8, 7.9), "hr": (162, 155)},
        "walk": {"dist": (3.0, 3.5), "pace": (11.0, 10.2), "hr": (118, 112)},
        "long_day_factor": 1.0, "feeling_base": 4,
    },
    {
        "user_id": "U06", "name": "Hendra Wijaya", "age": 61, "fitness_level": "beginner",
        "preferred_activity": "walking", "weekly_target_minutes": 120,
        "personal_goal": "menjaga kebugaran",
        "persona_trend": "stabil",
        "description": "Jalan kaki santai, stabil, tidak aktif sama sekali di minggu ke-6",
        "sessions_per_week": 4, "usual_days": [0, 2, 4, 5], "session_pattern": ["walk"],
        "walk": {"dist": (2.9, 2.9), "pace": (12.3, 12.3), "hr": (104, 104)},
        "long_day_factor": 1.0, "sessions_override": {6: 0}, "feeling_base": 3,
        "checkin_override": {6: (3, "Tidak olahraga minggu ini karena ada acara keluarga")},
    },
    {
        "user_id": "U07", "name": "Tiara Maharani", "age": 25, "fitness_level": "intermediate",
        "preferred_activity": "both", "weekly_target_minutes": 100,
        "personal_goal": "meningkatkan stamina",
        "persona_trend": "stabil",
        "description": "Menengah, campuran lari dan jalan, plateau, absen minggu ke-5",
        "sessions_per_week": 4, "usual_days": [1, 2, 4, 6], "session_pattern": ["run", "run", "walk"],
        "run": {"dist": (4.0, 4.1), "pace": (6.6, 6.6), "hr": (158, 158)},
        "walk": {"dist": (3.0, 3.0), "pace": (10.0, 10.0), "hr": (115, 115)},
        "long_day_factor": 1.0, "sessions_override": {5: 0}, "feeling_base": 3,
        "checkin_override": {5: (2, "Minggu ujian akhir, tidak sempat olahraga")},
    },
    {
        "user_id": "U08", "name": "Fajar Nugroho", "age": 40, "fitness_level": "beginner",
        "preferred_activity": "running", "weekly_target_minutes": 60,
        "personal_goal": "meningkatkan jarak tempuh",
        "persona_trend": "membaik",
        "description": "Pemula lari, membaik, tapi hanya 1 sesi pada minggu ke-5 dan ke-6",
        "sessions_per_week": 3, "usual_days": [1, 3, 5], "session_pattern": ["run"],
        "run": {"dist": (1.8, 4.0), "pace": (9.6, 8.3), "hr": (172, 160)},
        "long_day_factor": 1.0, "sessions_override": {5: 1, 6: 1}, "feeling_base": 4,
        "checkin_override": {5: (2, "Lembur kerja, hanya sempat olahraga sekali"),
                             6: (3, "Masih padat, olahraga sekali saja")},
    },
    {
        "user_id": "U09", "name": "Maya Kusuma", "age": 45, "fitness_level": "intermediate",
        "preferred_activity": "both", "weekly_target_minutes": 150,
        "personal_goal": "menjaga kebugaran",
        "persona_trend": "membaik",
        "description": "Dominan jalan cepat, sesekali jogging, performa membaik",
        "sessions_per_week": 5, "usual_days": [0, 1, 3, 4, 6], "session_pattern": ["walk", "walk", "run"],
        "run": {"dist": (3.0, 4.0), "pace": (7.6, 7.0), "hr": (160, 152)},
        "walk": {"dist": (4.0, 4.5), "pace": (9.9, 9.2), "hr": (126, 120)},
        "long_day_factor": 1.0, "feeling_base": 4,
    },
    {
        "user_id": "U10", "name": "Eko Prasetyo", "age": 38, "fitness_level": "advanced",
        "preferred_activity": "running", "weekly_target_minutes": 250,
        "personal_goal": "meningkatkan jarak tempuh",
        "persona_trend": "menurun",
        "description": "Pelari mahir; minggu 8-10 pace melambat dan detak jantung naik",
        "sessions_per_week": 5, "usual_days": [0, 1, 3, 4, 5], "session_pattern": ["run"],
        "run": {"dist": (10.0, 10.5), "pace": (4.95, 4.9), "hr": (150, 150)},
        "long_day_factor": 1.4, "feeling_base": 4,
        "pace_adjust": {8: 0.15, 9: 0.35, 10: 0.60},
        "hr_adjust": {8: 3, 9: 6, 10: 10},
        "checkin_override": {8: (2, "Kurang tidur karena lembur, kaki terasa berat"),
                             9: (2, "Larinya terasa berat dan napas cepat habis"),
                             10: (1, "Sangat lelah minggu ini")},
    },
]

# Catatan weekly check-in (dipilih acak sesuai skor perasaan)
CHECKIN_NOTES = {
    5: ["Merasa segar dan bersemangat", "Latihan terasa ringan minggu ini"],
    4: ["Cukup baik, mulai terbiasa", "Napas terasa lebih teratur"],
    3: ["Biasa saja, kadang malas", "Lumayan, jadwal agak padat"],
    2: ["Badan terasa berat", "Kurang tidur dan mudah lelah"],
    1: ["Sangat lelah minggu ini"],
}

# 2. Buat fungsi bantu

def interpolate(start_value, end_value, week_number):
    """Nilai di minggu tertentu, naik/turun linear dari minggu 1 sampai minggu 10"""
    progress = (week_number - 1) / (NUMBER_OF_WEEKS - 1)   
    return start_value + (end_value - start_value) * progress

def make_one_session(persona, week_number, day_offset, activity_type):
    """Membuat satu sesi aktivitas (dictionary) berdasarkan parameter persona"""
    params = persona["run"] if activity_type == "run" else persona["walk"]

    # jarak = nilai tren + variasi acak + -10% 
    base_distance = interpolate(params["dist"][0], params["dist"][1], week_number)
    distance_km = base_distance * random.uniform(0.90, 1.10)
    if day_offset == 5 and activity_type == "run":          
        distance_km = distance_km * persona["long_day_factor"]
    distance_km = round(distance_km, 2)

    # pace = nilai tren + penyesuaian minggu tertentu + variasi acak + -2% 
    base_pace = interpolate(params["pace"][0], params["pace"][1], week_number)
    base_pace = base_pace + persona.get("pace_adjust", {}).get(week_number, 0)
    pace = base_pace * random.uniform(0.98, 1.02)

    # durasi dihitung dalam detik diubah ke menit  
    duration_sec = int(round(distance_km * pace * 60))
    duration_min = round(duration_sec / 60, 2)

    # detak jantung 
    base_hr = interpolate(params["hr"][0], params["hr"][1], week_number)
    base_hr = base_hr + persona.get("hr_adjust", {}).get(week_number, 0)
    avg_hr = int(round(base_hr + random.gauss(0, 2.5)))
    max_hr = avg_hr + random.randint(10, 20)

    session_date = START_DATE + timedelta(days=(week_number - 1) * 7 + day_offset)
    return {
        "user_id": persona["user_id"],
        "date": session_date.strftime("%Y-%m-%d"),
        "week_number": week_number,
        "activity_type": "running" if activity_type == "run" else "walking",
        "distance_km": distance_km,
        "duration_sec": duration_sec,     
        "duration_min": duration_min,
        "avg_heart_rate": avg_hr,
        "max_heart_rate": max_hr,
    }

def make_clean_activities():
    """Membuat semua aktivitas BERSIH untuk 10 persona x 10 minggu"""
    all_sessions = []

    for persona in PERSONAS:
        for week_number in range(1, NUMBER_OF_WEEKS + 1):
            if week_number in persona.get("sessions_override", {}):
                number_of_sessions = persona["sessions_override"][week_number]
            else:
                number_of_sessions = persona["sessions_per_week"] + random.choice([-1, 0, 0, 0, 1])
            number_of_sessions = max(0, min(number_of_sessions, len(persona["usual_days"])))

            # pilih hari-hari latihan secara acak lalu urutkan
            chosen_days = sorted(random.sample(persona["usual_days"], number_of_sessions))
            for session_index, day_offset in enumerate(chosen_days):
                pattern = persona["session_pattern"]
                activity_type = pattern[session_index % len(pattern)]   # "run" atau "walk"
                all_sessions.append(make_one_session(persona, week_number, day_offset, activity_type))

    # urutkan per pengguna lalu tanggal, kemudian beri activity_id berurutan
    all_sessions.sort(key=lambda s: (s["user_id"], s["date"]))
    for number, session in enumerate(all_sessions, start=1):
        session["activity_id"] = "A" + str(number).zfill(4)
    return all_sessions

def make_users_table():
    """Tabel profil pengguna"""
    rows = []
    for persona in PERSONAS:
        rows.append({
            "user_id": persona["user_id"],
            "name": persona["name"],
            "age": persona["age"],
            "fitness_level": persona["fitness_level"],
            "preferred_activity": persona["preferred_activity"],
            "weekly_target_minutes": persona["weekly_target_minutes"],
            "personal_goal": persona["personal_goal"],
        })
    return pd.DataFrame(rows)

def make_weekly_checkins():
    """Catatan singkat per minggu (perasaan 1-5 + catatan teks) untuk uji memori chatbot"""
    rows = []
    for persona in PERSONAS:
        for week_number in range(1, NUMBER_OF_WEEKS + 1):
            overrides = persona.get("checkin_override", {})
            if week_number in overrides:
                feeling, note = overrides[week_number]
            else:
                feeling = persona["feeling_base"] + random.choice([-1, 0, 0, 1])
                feeling = max(1, min(5, feeling))            
                note = random.choice(CHECKIN_NOTES[feeling])
            rows.append({"user_id": persona["user_id"], "week_number": week_number,
                         "feeling_score": feeling, "note": note})
    return pd.DataFrame(rows)

# 3. Mengotori data secara sengaja untuk proses pre-processing

RUN_LABELS = ["Run", "RUNNING", "lari", "Lari ", " run"]
WALK_LABELS = ["Walk", "WALKING", "jalan kaki", "Jalan ", " walk"]

# Jumlah baris yang dikotori untuk tiap jenis masalah
HOW_MANY = {
    "duplicate_row": 6,
    "missing_hr": 7,
    "distance_in_meters": 5,
    "duration_mmss": 6,
    "hr_outlier": 5,
    "negative_distance": 3,
    "activity_type_label": 10,
    "date_format_dmy": 7,
}

def make_dirty_data(clean_sessions):
    """ Mengembalikan: raw_rows (data kotor), expected_rows (data bersih yang 
    diharapkan), dan issue_log (daftar semua masalah yang disisipkan)"""
    raw_rows = []
    expected_rows = []
    for session in clean_sessions:
        raw_rows.append(dict(session))
        expected_rows.append(dict(session))

    issue_log = []
    index_pool = list(range(len(raw_rows)))
    random.shuffle(index_pool)

    def take_indexes(how_many):
        chosen = index_pool[:how_many]
        del index_pool[:how_many]         
        return chosen

    def add_log(row, issue_type, column, raw_value, expected_value, action):
        issue_log.append({
            "activity_id": row["activity_id"], "issue_type": issue_type, "column": column,
            "raw_value": raw_value, "expected_clean_value": expected_value,
            "expected_action": action,
        })

    #(a) detak jantung kosong (alat HR tidak terpasang) 
    for i in take_indexes(HOW_MANY["missing_hr"]):
        row = raw_rows[i]
        add_log(row, "missing_hr", "avg_heart_rate;max_heart_rate", "(kosong)", "(kosong/NaN)", "hr_missing")
        row["avg_heart_rate"] = None
        row["max_heart_rate"] = None
        expected_rows[i]["avg_heart_rate"] = None
        expected_rows[i]["max_heart_rate"] = None

    #(b) detak jantung tidak masuk akal (di luar 40-220 bpm) 
    for i in take_indexes(HOW_MANY["hr_outlier"]):
        row = raw_rows[i]
        bad_value = random.choice([250, 0, 25, 280])
        add_log(row, "hr_outlier", "avg_heart_rate", bad_value, "(kosong/NaN)", "hr_invalid_to_nan")
        row["avg_heart_rate"] = bad_value
        expected_rows[i]["avg_heart_rate"] = None     

    #(c) jarak tertulis dalam meter, bukan km 
    for i in take_indexes(HOW_MANY["distance_in_meters"]):
        row = raw_rows[i]
        meters = round(row["distance_km"] * 1000)
        add_log(row, "distance_in_meters", "distance_km", meters, row["distance_km"], "meter_to_km")
        row["distance_km"] = meters

    #(d) durasi tertulis "menit:detik" (teks), bukan angka menit 
    for i in take_indexes(HOW_MANY["duration_mmss"]):
        row = raw_rows[i]
        text = str(row["duration_sec"] // 60) + ":" + str(row["duration_sec"] % 60).zfill(2)
        add_log(row, "duration_mmss", "duration_min", text, row["duration_min"], "mmss_to_minutes")
        row["duration_min"] = text

    #(e) jarak bertanda negatif (salah input)
    for i in take_indexes(HOW_MANY["negative_distance"]):
        row = raw_rows[i]
        add_log(row, "negative_distance", "distance_km", -row["distance_km"], row["distance_km"], "abs_distance")
        row["distance_km"] = -row["distance_km"]

    #(f) penulisan jenis aktivitas tidak seragam 
    for i in take_indexes(HOW_MANY["activity_type_label"]):
        row = raw_rows[i]
        if row["activity_type"] == "running":
            new_label = random.choice(RUN_LABELS)
        else:
            new_label = random.choice(WALK_LABELS)
        add_log(row, "activity_type_label", "activity_type", repr(new_label), row["activity_type"], "normalize_type")
        row["activity_type"] = new_label

    #(g) format tanggal DD/MM/YYYY (bukan YYYY-MM-DD) 
    for i in take_indexes(HOW_MANY["date_format_dmy"]):
        row = raw_rows[i]
        year, month, day = row["date"].split("-")
        new_date = day + "/" + month + "/" + year
        add_log(row, "date_format_dmy", "date", new_date, row["date"], "parse_dmy_date")
        row["date"] = new_date

    #(h) baris duplikat: baris yang sama muncul 2x 
    duplicate_indexes = take_indexes(HOW_MANY["duplicate_row"])
    for i in duplicate_indexes:
        add_log(raw_rows[i], "duplicate_row", "(seluruh baris)", "muncul 2 kali", "muncul 1 kali", "drop_duplicate")
    final_raw = []
    for i, row in enumerate(raw_rows):
        final_raw.append(row)
        if i in duplicate_indexes:
            final_raw.append(dict(row))

    #(i) baris "sampah" yang harus dibuang
    junk_rows = [
        {"activity_id": "X001", "user_id": "U99", "date": "2026-10-14", "activity_type": "running",
         "distance_km": 5.0, "duration_min": 30.0, "avg_heart_rate": 150, "max_heart_rate": 170,
         "_issue": "unknown_user", "_value": "U99"},
        {"activity_id": "X002", "user_id": "", "date": "2026-10-20", "activity_type": "walking",
         "distance_km": 3.0, "duration_min": 35.0, "avg_heart_rate": 110, "max_heart_rate": 125,
         "_issue": "missing_user", "_value": "(kosong)"},
        {"activity_id": "X003", "user_id": "U01", "date": "2026-10-01", "activity_type": "running",
         "distance_km": 0, "duration_min": 0, "avg_heart_rate": None, "max_heart_rate": None,
         "_issue": "zero_distance_or_duration", "_value": "0 km / 0 menit"},
        {"activity_id": "X004", "user_id": "U02", "date": "2030-05-17", "activity_type": "walking",
         "distance_km": 3.5, "duration_min": 37.0, "avg_heart_rate": 111, "max_heart_rate": 123,
         "_issue": "future_date", "_value": "2030-05-17"},
    ]
    for junk in junk_rows:
        position = random.randint(0, len(final_raw))
        issue = junk.pop("_issue")
        value = junk.pop("_value")
        issue_log.append({
            "activity_id": junk["activity_id"], "issue_type": issue, "column": "(seluruh baris)",
            "raw_value": value, "expected_clean_value": "(baris dibuang)", "expected_action": "drop_row",
        })
        final_raw.insert(position, junk)

    return final_raw, expected_rows, issue_log

# 4. Membuat kunci jawaban (ringkasan dari data bersih)

def format_pace(pace_min_per_km):
    """Mengubah 5.75 -> '5:45' (menit:detik per km)"""
    if pace_min_per_km is None or pd.isna(pace_min_per_km):
        return ""
    minutes = int(pace_min_per_km)
    seconds = int(round((pace_min_per_km - minutes) * 60))
    if seconds == 60:            
        minutes += 1
        seconds = 0
    return str(minutes) + ":" + str(seconds).zfill(2)

def make_weekly_summary(clean_df, users_df):
    """Ringkasan per pengguna per minggu"""
    rows = []
    for _, user in users_df.iterrows():
        for week_number in range(1, NUMBER_OF_WEEKS + 1):
            subset = clean_df[(clean_df["user_id"] == user["user_id"]) &
                              (clean_df["week_number"] == week_number)]
            week_start = START_DATE + timedelta(days=(week_number - 1) * 7)

            number_of_sessions = len(subset)
            if number_of_sessions > 0:
                total_distance = round(subset["distance_km"].sum(), 2)
                total_duration = round(subset["duration_min"].sum(), 2)
                avg_pace = round(total_duration / total_distance, 2)
                avg_hr = subset["avg_heart_rate"].astype("float64").mean()  
                avg_hr = round(avg_hr, 1) if not pd.isna(avg_hr) else None
            else:
                total_distance = 0.0
                total_duration = 0.0
                avg_pace = None
                avg_hr = None

            rows.append({
                "user_id": user["user_id"], "week_number": week_number,
                "week_start": week_start.strftime("%Y-%m-%d"),
                "num_sessions": number_of_sessions,
                "num_running": int((subset["activity_type"] == "running").sum()),
                "num_walking": int((subset["activity_type"] == "walking").sum()),
                "total_distance_km": total_distance,
                "total_duration_min": total_duration,
                "avg_pace_min_per_km": avg_pace,
                "avg_pace_text": format_pace(avg_pace),
                "avg_heart_rate": avg_hr,
                "weekly_target_minutes": user["weekly_target_minutes"],
                "target_met": bool(total_duration >= user["weekly_target_minutes"]),
            })
    return pd.DataFrame(rows)

def make_progress_summary(weekly_df, users_df):
    """Ringkasan perkembangan 10 minggu per pengguna + rekomendasi target minggu depan"""
    rows = []
    last_week = NUMBER_OF_WEEKS
    for persona in PERSONAS:
        user_id = persona["user_id"]
        weeks = weekly_df[weekly_df["user_id"] == user_id]
        first3 = weeks[weeks["week_number"] <= 3]
        last3 = weeks[weeks["week_number"] >= last_week - 2]

        pace_first = round(first3["total_duration_min"].sum() / first3["total_distance_km"].sum(), 2)
        pace_last = round(last3["total_duration_min"].sum() / last3["total_distance_km"].sum(), 2)
        pace_change_percent = round((pace_last - pace_first) / pace_first * 100, 1)

        if pace_change_percent < -TREND_LIMIT_PERCENT:
            computed_trend = "membaik"
        elif pace_change_percent > TREND_LIMIT_PERCENT:
            computed_trend = "menurun"
        else:
            computed_trend = "stabil"

        km_first = round(first3["total_distance_km"].mean(), 2)
        km_last = round(last3["total_distance_km"].mean(), 2)
        min_last = round(last3["total_duration_min"].mean(), 2)
        active_weeks_last3 = int((last3["num_sessions"] > 0).sum())

        # Aturan Heuristik Tim: naik 10% jika membaik, 5% jika stabil, 
        # turun 10% jika menurun; jika tidak konsisten = tetap
        factor = {"membaik": 1.10, "stabil": 1.05, "menurun": 0.90}[computed_trend]
        if active_weeks_last3 < 3:
            factor = 1.00

        rows.append({
            "user_id": user_id, "name": persona["name"],
            "persona_trend": persona["persona_trend"], "computed_trend": computed_trend,
            "total_sessions": int(weeks["num_sessions"].sum()),
            "total_distance_km": round(weeks["total_distance_km"].sum(), 2),
            "total_duration_min": round(weeks["total_duration_min"].sum(), 2),
            "active_weeks": int((weeks["num_sessions"] > 0).sum()),
            "weeks_target_met": int(weeks["target_met"].sum()),
            "pace_weeks_1_3": pace_first, "pace_last_3_weeks": pace_last,
            "pace_change_percent": pace_change_percent,
            "avg_weekly_km_weeks_1_3": km_first, "avg_weekly_km_last_3_weeks": km_last,
            "avg_weekly_min_last_3_weeks": min_last,
            "rec_next_week_km": round(km_last * factor, 1),
            "rec_next_week_minutes": round(min_last * factor, 0),
        })
    return pd.DataFrame(rows)

# 5. Program Utama

def main():
    #1) data bersih
    clean_sessions = make_clean_activities()

    #2) data kotor + data bersih yang diharapkan + log masalah
    raw_rows, expected_rows, issue_log = make_dirty_data(clean_sessions)

    #3) tabel-tabel lain
    users_df = make_users_table()
    checkins_df = make_weekly_checkins()

    # simpan activities_raw.csv (data kotor/raw_rows)
    raw_columns = ["activity_id", "user_id", "date", "activity_type", "distance_km",
                   "duration_min", "avg_heart_rate", "max_heart_rate"]
    raw_df = pd.DataFrame(raw_rows)[raw_columns]
    raw_df["avg_heart_rate"] = raw_df["avg_heart_rate"].astype("Int64")   
    raw_df["max_heart_rate"] = raw_df["max_heart_rate"].astype("Int64")

    # data bersih yang diharapkan (expected_rows) 
    key_df = pd.DataFrame(expected_rows)
    key_df["pace_min_per_km"] = (key_df["duration_min"] / key_df["distance_km"]).round(2)
    key_df["pace_text"] = key_df["pace_min_per_km"].apply(format_pace)
    key_columns = ["activity_id", "user_id", "date", "week_number", "activity_type", "distance_km",
                   "duration_min", "pace_min_per_km", "pace_text", "avg_heart_rate", "max_heart_rate"]
    key_df = key_df[key_columns]
    key_df["avg_heart_rate"] = key_df["avg_heart_rate"].astype("Int64")
    key_df["max_heart_rate"] = key_df["max_heart_rate"].astype("Int64")

    weekly_df = make_weekly_summary(key_df, users_df)
    progress_df = make_progress_summary(weekly_df, users_df)

    # pemeriksaan: tren hasil hitung harus sama dengan tren rancangan persona 
    for _, row in progress_df.iterrows():
        assert row["persona_trend"] == row["computed_trend"], (
            "Tren tidak cocok untuk " + row["user_id"] + ": " +
            row["persona_trend"] + " vs " + row["computed_trend"] +
            " (" + str(row["pace_change_percent"]) + "%)")

    # simpan semua file di folder data/ berformat CSV
    users_df.to_csv(os.path.join(DATA_FOLDER, "users.csv"), index=False)
    raw_df.to_csv(os.path.join(DATA_FOLDER, "activities_raw.csv"), index=False)
    checkins_df.to_csv(os.path.join(DATA_FOLDER, "weekly_checkins.csv"), index=False)
    key_df.to_csv(os.path.join(KEY_FOLDER, "activities_clean_key.csv"), index=False)
    weekly_df.to_csv(os.path.join(KEY_FOLDER, "weekly_summary_key.csv"), index=False)
    progress_df.to_csv(os.path.join(KEY_FOLDER, "user_progress_key.csv"), index=False)
    pd.DataFrame(issue_log).to_csv(os.path.join(KEY_FOLDER, "data_quality_log.csv"), index=False)

    print("Selesai membuat data sintetis")
    print("  Pengguna                :", len(users_df))
    print("  Aktivitas bersih        :", len(key_df))
    print("  Baris di data kotor     :", len(raw_df))
    print("  Masalah yang disisipkan :", len(issue_log))
    print("  Jumlah per jenis masalah:")
    print(pd.DataFrame(issue_log)["issue_type"].value_counts().to_string())

if __name__ == "__main__":
    main()
