# C3 - DATA PROCESSING 

import os
import sys
from datetime import datetime
import pandas as pd

# 1. Pengaturan

BASE_FOLDER = "."                     
DEFAULT_ACTIVITY_FILE = os.path.join(BASE_FOLDER, "data", "activities_raw.csv")
DEFAULT_USERS_FILE = os.path.join(BASE_FOLDER, "data", "users.csv")
OUTPUT_FOLDER = os.path.join(BASE_FOLDER, "data", "processed")

REQUIRED_COLUMNS = ["activity_id", "user_id", "date", "activity_type",
                    "distance_km", "duration_min", "avg_heart_rate", "max_heart_rate"]
ACTIVITY_TYPE_MAP = {
    "run": "running", "running": "running", "lari": "running",
    "walk": "walking", "walking": "walking", "jalan": "walking", "jalan kaki": "walking",
}
MAX_REASONABLE_DISTANCE_KM = 100      # Dianggap dalam satuan meter
MIN_HEART_RATE = 40                   
MAX_HEART_RATE = 220
TREND_LIMIT_PERCENT = 2.0            

# 2. Fungsi Bantu

def check_required_columns(df):
    """Validasi kolom: berhenti dengan pesan jelas jika ada kolom wajib yang hilang"""
    missing_columns = []
    for column in REQUIRED_COLUMNS:
        if column not in df.columns:
            missing_columns.append(column)
    if len(missing_columns) > 0:
        raise ValueError("Kolom wajib tidak ditemukan: " + ", ".join(missing_columns))

def to_number(text):
    """Ubah teks jadi angka. Jika tidak bisa (kosong/huruf) -> None"""
    try:
        return float(text)
    except (ValueError, TypeError):
        return None

def parse_date(text):
    """Baca tanggal 'YYYY-MM-DD' atau 'DD/MM/YYYY'. Mengembalikan (tanggal, catatan)"""
    try:
        if "/" in text:
            return datetime.strptime(text, "%d/%m/%Y"), "parse_dmy_date"
        return datetime.strptime(text, "%Y-%m-%d"), None
    except ValueError:
        return None, None

def parse_duration_to_minutes(text):
    """ Durasi bisa berupa angka menit ("45.37") atau teks "mm:ss" / "h:mm:ss" ("45:22")."""
    if ":" in text:
        parts = text.split(":")
        try:
            numbers = [int(p) for p in parts]
        except ValueError:
            return None, None
        if len(numbers) == 2:                       
            minutes = numbers[0] + numbers[1] / 60
        elif len(numbers) == 3:                     
            minutes = numbers[0] * 60 + numbers[1] + numbers[2] / 60
        else:
            return None, None
        return round(minutes, 2), "mmss_to_minutes"
    minutes = to_number(text)
    if minutes is None:
        return None, None
    return round(minutes, 2), None

def clean_heart_rate(text, upper_limit):
    """Detak jantung: kosong -> NaN (catatan hr_missing); di luar batas wajar -> NaN"""
    if text == "":
        return None, "hr_missing"
    value = to_number(text)
    if value is None or value < MIN_HEART_RATE or value > upper_limit:
        return None, "hr_invalid_to_nan"
    return int(round(value)), None

def format_pace(pace_min_per_km):
    """Ubah 5.75 -> '5:45' (menit:detik per km)"""
    if pace_min_per_km is None or pd.isna(pace_min_per_km):
        return ""
    minutes = int(pace_min_per_km)
    seconds = int(round((pace_min_per_km - minutes) * 60))
    if seconds == 60:
        minutes += 1
        seconds = 0
    return str(minutes) + ":" + str(seconds).zfill(2)

# 3. Membersihkan Satu Baris

def clean_one_row(row, valid_user_ids, today):
    """Mengembalikan baris_bersih atau None, alasan_dibuang / None, daftar_catatan_perbaikan"""
    notes = []

    user_id = row["user_id"].strip().upper()
    if user_id == "":
        return None, "missing_user", notes
    if user_id not in valid_user_ids:
        return None, "unknown_user", notes

    date_value, note = parse_date(row["date"].strip())
    if date_value is None:
        return None, "invalid_date", notes
    if date_value > today:
        return None, "future_date", notes
    if note is not None:
        notes.append(note)

    type_text = row["activity_type"].strip().lower()
    if type_text not in ACTIVITY_TYPE_MAP:
        return None, "unknown_activity_type", notes
    activity_type = ACTIVITY_TYPE_MAP[type_text]
    if row["activity_type"] != activity_type:        
        notes.append("normalize_type")

    distance = to_number(row["distance_km"].strip())
    duration, duration_note = parse_duration_to_minutes(row["duration_min"].strip())
    if distance is None or duration is None:
        return None, "invalid_distance_or_duration", notes
    if distance == 0 or duration == 0:
        return None, "zero_distance_or_duration", notes
    if distance < 0:
        distance = abs(distance)                      
        notes.append("abs_distance")
    if distance > MAX_REASONABLE_DISTANCE_KM:
        distance = distance / 1000                    
        notes.append("meter_to_km")
    distance = round(distance, 2)
    if duration_note is not None:
        notes.append(duration_note)

    avg_hr, avg_note = clean_heart_rate(row["avg_heart_rate"].strip(), MAX_HEART_RATE)
    max_hr, max_note = clean_heart_rate(row["max_heart_rate"].strip(), MAX_HEART_RATE + 10)
    if avg_note is not None:
        notes.append(avg_note)                        

    clean_row = {
        "activity_id": row["activity_id"].strip(),
        "user_id": user_id,
        "date": date_value,
        "activity_type": activity_type,
        "distance_km": distance,
        "duration_min": duration,
        "avg_heart_rate": avg_hr,
        "max_heart_rate": max_hr,
        "cleaning_notes": ";".join(notes),
    }
    return clean_row, None, notes

# 4. Pembersihan Seluruh Data

def clean_activities(raw_df, users_df):
    """Membersihkan seluruh data mentah. Mengembalikan (data_bersih, data_ditolak)"""
    valid_user_ids = list(users_df["user_id"])
    today = datetime.today()

    clean_rows = []
    rejected_rows = []

    duplicate_flags = raw_df.duplicated(keep="first")
    for index, row in raw_df.iterrows():
        # 1) buang duplikat 
        if duplicate_flags[index]:
            rejected = row.to_dict()
            rejected["reject_reason"] = "duplicate_row"
            rejected_rows.append(rejected)
            continue
        
        # 2) bersihkan baris
        clean_row, reject_reason, notes = clean_one_row(row, valid_user_ids, today)
        if clean_row is None:
            rejected = row.to_dict()
            rejected["reject_reason"] = reject_reason
            rejected_rows.append(rejected)
        else:
            clean_rows.append(clean_row)

    clean_df = pd.DataFrame(clean_rows)
    rejected_df = pd.DataFrame(rejected_rows)

    # hitung metrik per aktivitas
    clean_df["pace_min_per_km"] = (clean_df["duration_min"] / clean_df["distance_km"]).round(2)
    clean_df["pace_text"] = clean_df["pace_min_per_km"].apply(format_pace)
    clean_df["speed_kmh"] = (clean_df["distance_km"] / (clean_df["duration_min"] / 60)).round(2)

    # kolom pekan
    clean_df["week_start"] = clean_df["date"] - pd.to_timedelta(clean_df["date"].dt.weekday, unit="D")
    first_week_start = clean_df["week_start"].min()
    clean_df["week_number"] = ((clean_df["week_start"] - first_week_start).dt.days // 7) + 1

    # urutkan & rapikan tipe kolom
    clean_df = clean_df.sort_values(["user_id", "date"]).reset_index(drop=True)
    clean_df["avg_heart_rate"] = clean_df["avg_heart_rate"].astype("Int64")
    clean_df["max_heart_rate"] = clean_df["max_heart_rate"].astype("Int64")
    return clean_df, rejected_df

# 5. Ringkasan Pekanan

def make_weekly_summary(clean_df, users_df):
    """Satu baris per pengguna per pekan (pekan tanpa aktivitas tetap ditampilkan)"""
    last_week = int(clean_df["week_number"].max())
    first_week_start = clean_df["week_start"].min()
    rows = []

    for _, user in users_df.iterrows():
        user_data = clean_df[clean_df["user_id"] == user["user_id"]]

        for week_number in range(1, last_week + 1):
            subset = user_data[user_data["week_number"] == week_number]
            week_start = first_week_start + pd.Timedelta(days=(week_number - 1) * 7)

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
                "user_id": user["user_id"],
                "week_number": week_number,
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

# 6. Ringkasan Perkembangan (untuk Activity Performance Analyzer)

def make_progress_summary(weekly_df, users_df):
    last_week = int(weekly_df["week_number"].max())
    rows = []

    for _, user in users_df.iterrows():
        weeks = weekly_df[weekly_df["user_id"] == user["user_id"]]
        first3 = weeks[weeks["week_number"] <= 3]
        last3 = weeks[weeks["week_number"] >= last_week - 2]

        pace_first = round(first3["total_duration_min"].sum() / first3["total_distance_km"].sum(), 2)
        pace_last = round(last3["total_duration_min"].sum() / last3["total_distance_km"].sum(), 2)
        pace_change_percent = round((pace_last - pace_first) / pace_first * 100, 1)

        # pace lebih KECIL = lebih cepat = membaik
        if pace_change_percent < -TREND_LIMIT_PERCENT:
            trend = "membaik"
        elif pace_change_percent > TREND_LIMIT_PERCENT:
            trend = "menurun"
        else:
            trend = "stabil"

        km_first = round(first3["total_distance_km"].mean(), 2)
        km_last = round(last3["total_distance_km"].mean(), 2)
        min_last = round(last3["total_duration_min"].mean(), 2)
        active_weeks_last3 = int((last3["num_sessions"] > 0).sum())

        # Aturan Heuristik Tim: membaik +10%, stabil +5%, menurun -10%, tidak konsisten = tetap
        factor = {"membaik": 1.10, "stabil": 1.05, "menurun": 0.90}[trend]
        if active_weeks_last3 < 3:
            factor = 1.00

        rows.append({
            "user_id": user["user_id"],
            "name": user["name"],
            "computed_trend": trend,
            "total_sessions": int(weeks["num_sessions"].sum()),
            "total_distance_km": round(weeks["total_distance_km"].sum(), 2),
            "total_duration_min": round(weeks["total_duration_min"].sum(), 2),
            "active_weeks": int((weeks["num_sessions"] > 0).sum()),
            "weeks_target_met": int(weeks["target_met"].sum()),
            "pace_weeks_1_3": pace_first,
            "pace_last_3_weeks": pace_last,
            "pace_change_percent": pace_change_percent,
            "avg_weekly_km_weeks_1_3": km_first,
            "avg_weekly_km_last_3_weeks": km_last,
            "avg_weekly_min_last_3_weeks": min_last,
            "rec_next_week_km": round(km_last * factor, 1),
            "rec_next_week_minutes": round(min_last * factor, 0),
        })

    return pd.DataFrame(rows)

# 7. Fungsi Utama 

def process_activity_file(activity_source, users_source, output_folder=None):
    raw_df = pd.read_csv(activity_source, dtype=str, keep_default_na=False)
    users_df = pd.read_csv(users_source)

    raw_df.columns = [c.strip().lower() for c in raw_df.columns]
    check_required_columns(raw_df)

    clean_df, rejected_df = clean_activities(raw_df, users_df)
    weekly_df = make_weekly_summary(clean_df, users_df)
    progress_df = make_progress_summary(weekly_df, users_df)

    # simpan
    if output_folder is not None:
        os.makedirs(output_folder, exist_ok=True)
        save_df = clean_df.copy()
        save_df["date"] = save_df["date"].dt.strftime("%Y-%m-%d")
        save_df["week_start"] = save_df["week_start"].dt.strftime("%Y-%m-%d")
        save_df.to_csv(os.path.join(output_folder, "activities_clean.csv"), index=False)
        rejected_df.to_csv(os.path.join(output_folder, "activities_rejected.csv"), index=False)
        weekly_df.to_csv(os.path.join(output_folder, "weekly_summary.csv"), index=False)
        progress_df.to_csv(os.path.join(output_folder, "user_progress.csv"), index=False)

    return {"raw": raw_df, "clean": clean_df, "rejected": rejected_df,
            "weekly": weekly_df, "progress": progress_df}

def print_report(results):
    raw_df, clean_df, rejected_df = results["raw"], results["clean"], results["rejected"]
    print("Hasil Pre-Processing")
    print("Baris di file mentah      :", len(raw_df))
    print("Baris bersih yang dipakai :", len(clean_df))
    print("Baris dibuang             :", len(rejected_df))
    if len(rejected_df) > 0:
        print("  alasan dibuang:")
        print(rejected_df["reject_reason"].value_counts().to_string())

    # hitung jenis perbaikan dari kolom cleaning_notes
    fix_counts = {}
    for text in clean_df["cleaning_notes"]:
        if text == "":
            continue
        for note in text.split(";"):
            fix_counts[note] = fix_counts.get(note, 0) + 1
    print("Perbaikan yang dilakukan   :")
    for note in sorted(fix_counts):
        print("  ", note, "=", fix_counts[note])

if __name__ == "__main__":
    activity_file = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_ACTIVITY_FILE
    users_file = sys.argv[2] if len(sys.argv) > 2 else DEFAULT_USERS_FILE

    results = process_activity_file(activity_file, users_file, OUTPUT_FOLDER)
    print_report(results)
    print("\nHasil disimpan di folder:", OUTPUT_FOLDER)
