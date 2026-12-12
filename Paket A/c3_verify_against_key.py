# C3 - VERIFIKASI HASIL PRE-PROCESSING DENGAN DATA SINTESIS BERSIH (KUNCI)

import os
import pandas as pd
from c3_data_processing import process_activity_file

BASE_FOLDER = "."
DATA_FOLDER = os.path.join(BASE_FOLDER, "data")
KEY_FOLDER = os.path.join(DATA_FOLDER, "key")
TOLERANCE = 0.011         

total_checks = 0
failed_checks = 0

def report(name, passed, detail=""):
    """Cetak satu hasil pemeriksaan dan hitung jumlah yang gagal"""
    global total_checks, failed_checks
    total_checks += 1
    if not passed:
        failed_checks += 1
    print(("Berhasil  " if passed else "Gagal  ") + name + ("  -> " + detail if detail else ""))

def same_value(value_a, value_b):
    """Bandingkan dua nilai"""
    if pd.isna(value_a) and pd.isna(value_b):
        return True
    if pd.isna(value_a) or pd.isna(value_b):
        return False
    try:
        return abs(float(value_a) - float(value_b)) <= TOLERANCE
    except (ValueError, TypeError):
        return str(value_a) == str(value_b)

def compare_tables(name, result_df, key_df, id_columns, compare_columns):
    """Cocokkan dua tabel baris per baris berdasarkan kolom id, lalu cek tiap kolom"""
    merged = result_df.merge(key_df, on=id_columns, how="outer", suffixes=("_hasil", "_kunci"), indicator=True)
    only_one_side = merged[merged["_merge"] != "both"]
    report(name + ": baris sama dengan kunci", len(only_one_side) == 0,
           str(len(only_one_side)) + " baris tidak cocok" if len(only_one_side) > 0 else "")

    both = merged[merged["_merge"] == "both"]
    for column in compare_columns:
        wrong = 0
        for _, row in both.iterrows():
            if not same_value(row[column + "_hasil"], row[column + "_kunci"]):
                wrong += 1
        report(name + ": kolom " + column, wrong == 0, str(wrong) + " nilai berbeda" if wrong > 0 else "")

def main():
    results = process_activity_file(os.path.join(DATA_FOLDER, "activities_raw.csv"),
                                    os.path.join(DATA_FOLDER, "users.csv"))
    clean_df = results["clean"].copy()
    clean_df["date"] = clean_df["date"].dt.strftime("%Y-%m-%d")
    rejected_df = results["rejected"]

    key_clean = pd.read_csv(os.path.join(KEY_FOLDER, "activities_clean_key.csv"))
    key_weekly = pd.read_csv(os.path.join(KEY_FOLDER, "weekly_summary_key.csv"))
    key_progress = pd.read_csv(os.path.join(KEY_FOLDER, "user_progress_key.csv"))
    quality_log = pd.read_csv(os.path.join(KEY_FOLDER, "data_quality_log.csv"))

    print("1. Data aktivitas bersih vs kunci")
    compare_tables("activities", clean_df, key_clean, ["activity_id"],
                   ["user_id", "date", "week_number", "activity_type", "distance_km", "duration_min",
                    "pace_min_per_km", "avg_heart_rate", "max_heart_rate"])

    print("\n2. Ringkasan mingguan vs kunci")
    compare_tables("weekly", results["weekly"], key_weekly, ["user_id", "week_number"],
                   ["num_sessions", "num_running", "num_walking", "total_distance_km", "total_duration_min",
                    "avg_pace_min_per_km", "avg_heart_rate", "target_met"])

    print("\n3. Ringkasan perkembangan vs kunci")
    compare_tables("progress", results["progress"], key_progress, ["user_id"],
                   ["computed_trend", "total_sessions", "total_distance_km", "active_weeks", "weeks_target_met",
                    "pace_change_percent", "rec_next_week_km", "rec_next_week_minutes"])

    print("\n4. Baris yang dibuang vs log masalah")
    drop_reasons = ["duplicate_row", "unknown_user", "missing_user", "zero_distance_or_duration", "future_date"]
    for reason in drop_reasons:
        expected_count = int((quality_log["issue_type"] == reason).sum())
        real_count = int((rejected_df["reject_reason"] == reason).sum())
        report("dibuang karena " + reason, expected_count == real_count,
               "kunci=" + str(expected_count) + ", hasil=" + str(real_count))
    report("tidak ada alasan pembuangan lain", len(rejected_df) == int(quality_log["issue_type"].isin(drop_reasons).sum()))

    print("\n5. Perbaikan yang dilakukan vs log masalah")
    fix_counts = {}
    for text in clean_df["cleaning_notes"]:
        if text == "":
            continue
        for note in text.split(";"):
            fix_counts[note] = fix_counts.get(note, 0) + 1
    fix_actions = ["meter_to_km", "mmss_to_minutes", "abs_distance", "normalize_type",
                   "parse_dmy_date", "hr_invalid_to_nan", "hr_missing"]
    for action in fix_actions:
        expected_count = int((quality_log["expected_action"] == action).sum())
        real_count = fix_counts.get(action, 0)
        report("perbaikan " + action, expected_count == real_count,
               "kunci=" + str(expected_count) + ", hasil=" + str(real_count))

    print("\nRingkasan: " + str(total_checks - failed_checks) + " dari " + str(total_checks) + " pemeriksaan berhasil")
    if failed_checks > 0:
        print("Ada pemeriksaan yang gagal, periksa kembali c3_data_processing.py")

if __name__ == "__main__":
    main()
