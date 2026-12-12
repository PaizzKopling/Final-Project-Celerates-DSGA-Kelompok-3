from pathlib import Path
import pandas as pd

# Lokasi folder proyek
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "Paket A" / "data" / "processed"

# Lokasi file hasil preprocessing Paket A
ACTIVITY_FILE = DATA_DIR / "activities_clean.csv"
WEEKLY_FILE = DATA_DIR / "weekly_summary.csv"
PROGRESS_FILE = DATA_DIR / "user_progress.csv"


def load_activity_data():
    """Membaca data aktivitas, ringkasan mingguan, dan progres."""

    required_files = [
        ACTIVITY_FILE,
        WEEKLY_FILE,
        PROGRESS_FILE
    ]

    for file_path in required_files:
        if not file_path.exists():
            raise FileNotFoundError(
                f"File tidak ditemukan: {file_path}"
            )

    activities = pd.read_csv(ACTIVITY_FILE)
    weekly = pd.read_csv(WEEKLY_FILE)
    progress = pd.read_csv(PROGRESS_FILE)

    return {
        "activities": activities,
        "weekly": weekly,
        "progress": progress
    }

def get_user_activity(user_id, data=None):
    """Mengambil seluruh aktivitas milik satu pengguna."""

    if data is None:
        data = load_activity_data()

    activities = data["activities"]

    user_data = activities[
        activities["user_id"] == user_id
    ].copy()

    if user_data.empty:
        return {
            "success": False,
            "message": f"Data aktivitas untuk {user_id} tidak ditemukan."
        }

    return {
        "success": True,
        "user_id": user_id,
        "total_sessions": len(user_data),
        "activities": user_data
    }

def get_weekly_summary(user_id, data=None):
    """Mengambil ringkasan aktivitas mingguan satu pengguna."""

    if data is None:
        data = load_activity_data()

    weekly = data["weekly"]

    user_weekly = weekly[
        weekly["user_id"] == user_id
    ].copy()

    if user_weekly.empty:
        return {
            "success": False,
            "message": f"Ringkasan mingguan untuk {user_id} tidak ditemukan."
        }

    user_weekly = user_weekly.sort_values("week_number")

    return {
        "success": True,
        "user_id": user_id,
        "total_weeks": len(user_weekly),
        "weekly_summary": user_weekly
    }

def analyze_performance(user_id, data=None):
    """Mengambil hasil analisis perkembangan performa pengguna."""

    if data is None:
        data = load_activity_data()

    progress = data["progress"]

    user_progress = progress[
        progress["user_id"] == user_id
    ]

    if user_progress.empty:
        return {
            "success": False,
            "message": f"Data progres untuk {user_id} tidak ditemukan."
        }

    row = user_progress.iloc[0]

    return {
        "success": True,
        "user_id": user_id,
        "name": row["name"],
        "trend": row["computed_trend"],
        "total_sessions": int(row["total_sessions"]),
        "total_distance_km": float(row["total_distance_km"]),
        "total_duration_min": float(row["total_duration_min"]),
        "active_weeks": int(row["active_weeks"]),
        "weeks_target_met": int(row["weeks_target_met"]),
        "pace_first": float(row["pace_weeks_1_3"]),
        "pace_last": float(row["pace_last_3_weeks"]),
        "pace_change_percent": float(row["pace_change_percent"])
    }

def recommend_next_target(user_id, data=None):
    """Mengambil rekomendasi target aktivitas minggu berikutnya."""

    if data is None:
        data = load_activity_data()

    progress = data["progress"]

    user_progress = progress[
        progress["user_id"] == user_id
    ]

    if user_progress.empty:
        return {
            "success": False,
            "message": f"Data rekomendasi untuk {user_id} tidak ditemukan."
        }

    row = user_progress.iloc[0]

    return {
        "success": True,
        "user_id": user_id,
        "recommended_distance_km": float(row["rec_next_week_km"]),
        "recommended_duration_min": float(row["rec_next_week_minutes"])
    }

def analyze_activity(user_id):
    """Tool utama untuk menganalisis seluruh aktivitas pengguna."""

    data = load_activity_data()

    activity = get_user_activity(user_id, data)
    weekly = get_weekly_summary(user_id, data)
    performance = analyze_performance(user_id, data)
    recommendation = recommend_next_target(user_id, data)

    if not all([
        activity["success"],
        weekly["success"],
        performance["success"],
        recommendation["success"]
    ]):
        return {
            "success": False,
            "message": f"Data pengguna {user_id} tidak lengkap."
        }

    return {
        "success": True,
        "user_id": user_id,
        "activity": activity,
        "weekly_summary": weekly,
        "performance": performance,
        "recommendation": recommendation
    }

if __name__ == "__main__":
    data = load_activity_data()

    print("Data berhasil dimuat!")
    print("Jumlah aktivitas:", len(data["activities"]))
    print("Jumlah ringkasan mingguan:", len(data["weekly"]))
    print("Jumlah data progres:", len(data["progress"]))

    result = get_user_activity("U01", data)

    print("\n=== DATA AKTIVITAS U01 ===")
    print("Total sesi:", result["total_sessions"])
    print(result["activities"].head())

    weekly_result = get_weekly_summary("U01", data)

    print("\n=== RINGKASAN MINGGUAN U01 ===")
    print(weekly_result["weekly_summary"].to_string(index=False))

    performance = analyze_performance("U01", data)

    print("\n=== ANALISIS PERFORMA U01 ===")
    print("Nama:", performance["name"])
    print("Tren performa:", performance["trend"])
    print("Total sesi:", performance["total_sessions"])
    print("Total jarak:", performance["total_distance_km"], "km")
    print("Total durasi:", performance["total_duration_min"], "menit")
    print("Minggu aktif:", performance["active_weeks"])
    print("Target tercapai:", performance["weeks_target_met"], "minggu")
    print("Pace awal:", performance["pace_first"])
    print("Pace akhir:", performance["pace_last"])
    print("Perubahan pace:", performance["pace_change_percent"], "%")

    recommendation = recommend_next_target("U01", data)

    print("\n=== REKOMENDASI TARGET U01 ===")
    print(
        "Rekomendasi jarak:",
        recommendation["recommended_distance_km"],
        "km"
    )
    print(
        "Rekomendasi durasi:",
        recommendation["recommended_duration_min"],
        "menit"
    )

    print("\n=== PENGUJIAN TOOL UTAMA C6 ===")

    result = analyze_activity("U01")

    print("Berhasil:", result["success"])
    print("Pengguna:", result["user_id"])
    print("Tren:", result["performance"]["trend"])
    print(
        "Rekomendasi jarak:",
        result["recommendation"]["recommended_distance_km"],
        "km"
    )