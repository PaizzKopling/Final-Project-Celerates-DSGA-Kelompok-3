"""Paket E - logika aplikasi PaceMate (tanpa Streamlit, supaya bisa diuji).

Prinsip: kode Paket A-D TIDAK diubah. Semua yang berubah karena aplikasi dipakai
(profil baru, file aktivitas yang diunggah) ditulis ke folder kerja `Paket E/workspace/`,
lalu Tool 1 (C6) diarahkan ke folder itu. Data contoh di Paket A tetap utuh.

Alur unggah file aktivitas:
  CSV/JSON -> normalisasi kolom -> gabung dengan data mentah di workspace
  -> C3 (process_activity_file) ke folder sementara -> diperiksa -> baru disimpan.
Kalau pemeriksaan gagal, data lama tidak berubah.
"""
import json
import os
import shutil
import sys
import tempfile
import time
from io import BytesIO
from pathlib import Path

E_DIR = Path(__file__).resolve().parent
ROOT = E_DIR.parent
if str(ROOT / "Paket D") not in sys.path:
    sys.path.insert(0, str(ROOT / "Paket D"))

import c8_config  # noqa: E402  (harus pertama: mengatur path Paket B/C dan variabel lingkungan)

if str(c8_config.PAKET_A) not in sys.path:
    sys.path.insert(0, str(c8_config.PAKET_A))

import pandas as pd  # noqa: E402

import c3_data_processing as c3  # noqa: E402  (Paket A)
import c6_activity_analyzer as c6  # noqa: E402  (Paket C)

FITNESS_LEVELS = ["beginner", "intermediate", "advanced"]
ACTIVITY_PREFS = ["running", "walking", "both"]
MIN_ADULT_AGE = 18
USER_COLUMNS = ["user_id", "name", "age", "fitness_level", "preferred_activity",
                "weekly_target_minutes", "personal_goal"]

# nama kolom lain yang sering muncul di ekspor smartwatch/Strava -> nama kolom C3
COLUMN_ALIASES = {
    "tanggal": "date", "start_date": "date", "start_time": "date",
    "tipe": "activity_type", "type": "activity_type", "jenis": "activity_type",
    "sport": "activity_type", "activity": "activity_type",
    "jarak_km": "distance_km", "distance": "distance_km", "jarak": "distance_km",
    "durasi_menit": "duration_min", "duration": "duration_min", "durasi": "duration_min",
    "avg_hr": "avg_heart_rate", "average_heartrate": "avg_heart_rate",
    "max_hr": "max_heart_rate",
}
TEMPLATE_CSV = (
    "activity_id,user_id,date,activity_type,distance_km,duration_min,avg_heart_rate,max_heart_rate\n"
    "T001,U01,2026-10-05,running,3.20,28.5,158,176\n"
    "T002,U01,2026-10-07,walking,4.00,50,115,130\n"
)


# --------------------------------------------------------------------------------------
# Workspace
# --------------------------------------------------------------------------------------
def default_workspace_path():
    return Path(os.environ.get("PACEMATE_WORKSPACE", E_DIR / "workspace"))


class Workspace:
    """Salinan data kerja: users.csv, activities_raw.csv, dan hasil C3 di processed/."""

    def __init__(self, path=None):
        self.path = Path(path) if path else default_workspace_path()
        self.users_csv = self.path / "users.csv"
        self.raw_csv = self.path / "activities_raw.csv"
        self.processed = self.path / "processed"

    # ---- inisialisasi ----
    def ensure(self):
        """Salin data contoh Paket A saat pertama kali, lalu proses dengan C3."""
        self.path.mkdir(parents=True, exist_ok=True)
        if not self.users_csv.exists():
            shutil.copy(c8_config.PAKET_A / "data" / "users.csv", self.users_csv)
        if not self.raw_csv.exists():
            shutil.copy(c8_config.PAKET_A / "data" / "activities_raw.csv", self.raw_csv)
        if not all((self.processed / f).exists() for f in
                   ("activities_clean.csv", "weekly_summary.csv", "user_progress.csv")):
            self._process(self.raw_csv, self.users_csv, self.processed)
        return self

    def reset(self):
        """Kembalikan ke data contoh Paket A (profil di vector database tidak ikut diubah)."""
        shutil.rmtree(self.path, ignore_errors=True)
        return self.ensure()

    def activate(self):
        """Arahkan Tool 1 (C6) ke folder processed milik workspace ini."""
        c6.ACTIVITY_FILE = self.processed / "activities_clean.csv"
        c6.WEEKLY_FILE = self.processed / "weekly_summary.csv"
        c6.PROGRESS_FILE = self.processed / "user_progress.csv"
        return self

    @staticmethod
    def _process(raw_csv, users_csv, out_dir):
        return c3.process_activity_file(str(raw_csv), str(users_csv), output_folder=str(out_dir))

    # ---- pengguna ----
    def users(self):
        return pd.read_csv(self.users_csv)

    def get_user(self, user_id):
        df = self.users()
        row = df[df["user_id"] == user_id]
        return None if row.empty else row.iloc[0].to_dict()

    def next_user_id(self):
        nums = [int(u[1:]) for u in self.users()["user_id"] if str(u)[1:].isdigit()]
        return f"U{(max(nums) + 1 if nums else 1):02d}"

    def save_user(self, user_id, name, age, fitness_level, preferred_activity,
                  weekly_target_minutes, personal_goal):
        """Buat atau ubah pengguna: tulis users.csv, simpan profil ke memori (C5), proses ulang.

        Mengembalikan user_id. Memunculkan ValueError dengan pesan yang bisa ditampilkan.
        """
        name = str(name or "").strip()
        goal = str(personal_goal or "").strip()
        if not name:
            raise ValueError("Nama tidak boleh kosong.")
        if not goal:
            raise ValueError("Tujuan pribadi tidak boleh kosong.")
        try:
            age = int(age)
            target = int(weekly_target_minutes)
        except (TypeError, ValueError):
            raise ValueError("Usia dan target mingguan harus berupa angka.")
        if fitness_level not in FITNESS_LEVELS:
            raise ValueError(f"Level kebugaran harus salah satu dari {FITNESS_LEVELS}.")
        if preferred_activity not in ACTIVITY_PREFS:
            raise ValueError(f"Aktivitas favorit harus salah satu dari {ACTIVITY_PREFS}.")
        if not 10 <= target <= 1000:
            raise ValueError("Target mingguan harus antara 10 dan 1000 menit.")

        df = self.users()
        old = df[df["user_id"] == user_id]
        is_new = old.empty
        # pedoman CDC di Knowledge Base berlaku untuk dewasa; pengguna lama yang sudah di bawah
        # 18 (data contoh) boleh tetap ada, tapi usianya tidak boleh diubah ke angka di bawah 18
        if age < MIN_ADULT_AGE and (is_new or age != int(old.iloc[0]["age"])):
            raise ValueError(f"Pedoman yang dipakai berlaku untuk dewasa: usia minimal {MIN_ADULT_AGE} tahun.")
        if age > 100:
            raise ValueError("Usia tidak wajar.")

        row = {"user_id": user_id, "name": name, "age": age, "fitness_level": fitness_level,
               "preferred_activity": preferred_activity, "weekly_target_minutes": target,
               "personal_goal": goal}
        new_df = pd.concat([df[df["user_id"] != user_id], pd.DataFrame([row])], ignore_index=True)
        new_df = new_df.sort_values("user_id", key=lambda s: s.str[1:].astype(int)).reset_index(drop=True)

        # proses ulang dulu ke folder sementara; target mingguan memengaruhi "target_met"
        with tempfile.TemporaryDirectory(prefix="pacemate_users_") as tmp:
            tmp_users = Path(tmp) / "users.csv"
            new_df[USER_COLUMNS].to_csv(tmp_users, index=False)
            out = Path(tmp) / "processed"
            self._process(self.raw_csv, tmp_users, out)
            shutil.copy(tmp_users, self.users_csv)
            self._replace_processed(out)

        import c5_memory
        c5_memory.save_profile(user_id, row)
        return user_id

    # ---- unggah aktivitas ----
    def import_activities(self, user_id, content, filename="upload.csv", mode="replace"):
        """Proses file aktivitas milik `user_id`.

        mode "replace": ganti seluruh aktivitas pengguna ini; "append": tambahkan.
        Mengembalikan laporan (dict). Memunculkan ValueError kalau file tidak bisa dipakai.
        """
        if self.get_user(user_id) is None:
            raise ValueError(f"Pengguna {user_id} belum terdaftar. Simpan profil dulu.")
        if mode not in ("replace", "append"):
            raise ValueError("mode harus 'replace' atau 'append'.")

        up = _read_upload(content, filename)
        up.columns = [_norm_col(c) for c in up.columns]
        up = up.rename(columns={k: v for k, v in COLUMN_ALIASES.items()
                                if k in up.columns and v not in up.columns})

        missing = [c for c in ("date", "activity_type", "distance_km", "duration_min") if c not in up.columns]
        if missing:
            raise ValueError("Kolom wajib tidak ditemukan: " + ", ".join(missing)
                             + ". Kolom yang dikenali: " + ", ".join(c3.REQUIRED_COLUMNS) + ".")
        for opt in ("avg_heart_rate", "max_heart_rate"):
            if opt not in up.columns:
                up[opt] = ""   # tanpa detak jantung: C3 menandai hr_missing, baris tetap dipakai
        if up.empty:
            raise ValueError("File tidak berisi baris data.")

        other_ids = sorted({str(u).strip().upper() for u in up["user_id"]} - {user_id, ""}) \
            if "user_id" in up.columns else []
        up["user_id"] = user_id   # unggahan selalu milik pengguna yang sedang dipilih

        raw = pd.read_csv(self.raw_csv, dtype=str, keep_default_na=False)
        if mode == "replace":
            raw = raw[raw["user_id"] != user_id]
        taken = set(raw["activity_id"])
        stamp = time.strftime("%y%m%d%H%M%S")
        given = up["activity_id"] if "activity_id" in up.columns else [""] * len(up)
        ids = []
        for i, aid in enumerate(given):
            aid = str(aid).strip()
            if not aid or aid in taken:
                aid = f"UP-{user_id}-{stamp}-{i + 1:03d}"
            taken.add(aid)
            ids.append(aid)
        up["activity_id"] = ids

        up = up[c3.REQUIRED_COLUMNS].astype(str).apply(lambda col: col.str.strip())
        merged = pd.concat([raw[c3.REQUIRED_COLUMNS], up], ignore_index=True)

        with tempfile.TemporaryDirectory(prefix="pacemate_up_") as tmp:
            tmp_raw = Path(tmp) / "activities_raw.csv"
            merged.to_csv(tmp_raw, index=False)
            out = Path(tmp) / "processed"
            res = self._process(tmp_raw, self.users_csv, out)

            new_ids = set(ids)
            clean_new = res["clean"][res["clean"]["activity_id"].isin(new_ids)]
            rej = res["rejected"]
            rej_new = rej[rej["activity_id"].isin(new_ids)] if not rej.empty else rej
            if clean_new.empty:
                reasons = rej_new["reject_reason"].value_counts().to_dict() if not rej_new.empty else {}
                raise ValueError("Tidak ada baris yang lolos pembersihan. Alasan penolakan: "
                                 + (", ".join(f"{k}={v}" for k, v in reasons.items()) or "tidak diketahui")
                                 + ". Data lama tidak diubah.")
            shutil.copy(tmp_raw, self.raw_csv)
            self._replace_processed(out)

        notes = []
        for n in clean_new["cleaning_notes"].fillna(""):
            notes += [x for x in str(n).split(";") if x]
        return {
            "rows_in_file": len(up),
            "rows_clean": len(clean_new),
            "rows_rejected": len(rej_new),
            "reject_reasons": rej_new["reject_reason"].value_counts().to_dict() if not rej_new.empty else {},
            "fixes": pd.Series(notes).value_counts().to_dict() if notes else {},
            "rejected": rej_new.reset_index(drop=True),
            "other_user_ids_overridden": other_ids,
            "mode": mode,
        }

    def _replace_processed(self, out_dir):
        self.processed.mkdir(parents=True, exist_ok=True)
        for f in Path(out_dir).glob("*.csv"):
            shutil.copy(f, self.processed / f.name)

    # ---- data untuk tampilan ----
    def dashboard(self, user_id):
        """Data siap tampil untuk satu pengguna, dari C6. None kalau belum ada aktivitas."""
        self.activate()
        try:
            res = c6.analyze_activity(user_id)
        except FileNotFoundError:
            return None
        if not res.get("success"):
            return None
        perf, rec = res["performance"], res["recommendation"]
        acts = res["activity"]["activities"].copy()
        weekly = res["weekly_summary"]["weekly_summary"].copy()
        acts["date"] = pd.to_datetime(acts["date"])
        weekly["week_start"] = pd.to_datetime(weekly["week_start"])

        total_km, total_min = perf["total_distance_km"], perf["total_duration_min"]
        summary = {
            "sessions": perf["total_sessions"],
            "distance_km": total_km,
            "duration_min": total_min,
            "avg_pace": (total_min / total_km) if total_km else float("nan"),   # menit/km, seluruh sesi
            "avg_hr": acts["avg_heart_rate"].astype(float).mean(),
            "max_hr": acts["max_heart_rate"].astype(float).max(),
            "sessions_without_hr": int(acts["avg_heart_rate"].isna().sum()),
            "active_weeks": perf["active_weeks"],
            "weeks_target_met": perf["weeks_target_met"],
        }
        return {"name": perf["name"], "summary": summary, "performance": perf,
                "recommendation": rec, "activities": acts, "weekly": weekly,
                "narrative": performance_narrative(perf, summary)}


def performance_narrative(perf, summary):
    """Penjelasan singkat perkembangan, dibuat dari angka C6 (tanpa LLM, tanpa angka baru)."""
    change = perf["pace_change_percent"]
    arah = "lebih cepat" if change < 0 else "lebih lambat" if change > 0 else "sama"
    parts = [
        f"Tren pace kamu **{perf['trend']}**: rata-rata {perf['pace_first']:.2f} menit/km pada 3 minggu "
        f"pertama menjadi {perf['pace_last']:.2f} menit/km pada 3 minggu terakhir "
        f"({change:+.1f}%, {arah}; pace lebih kecil berarti lebih cepat).",
        f"Dari {perf['active_weeks']} minggu aktif, target mingguan tercapai di "
        f"{perf['weeks_target_met']} minggu.",
    ]
    if summary["sessions_without_hr"]:
        parts.append(f"{summary['sessions_without_hr']} sesi tidak punya data detak jantung, "
                     "jadi rata-rata detak jantung hanya dari sesi yang ada datanya.")
    return " ".join(parts)


# --------------------------------------------------------------------------------------
# Pembaca file unggahan
# --------------------------------------------------------------------------------------
def _norm_col(c):
    return str(c).strip().lower().replace(" ", "_")


def _read_upload(content, filename):
    """Baca CSV atau JSON (daftar objek, atau {"activities": [...]}) menjadi DataFrame teks."""
    name = str(filename).lower()
    if isinstance(content, str):
        content = content.encode("utf-8")
    try:
        if name.endswith(".json"):
            data = json.loads(content.decode("utf-8-sig"))
            if isinstance(data, dict):
                data = data.get("activities") or data.get("data") or [data]
            df = pd.DataFrame(data)
            return df.astype(str).replace({"None": "", "nan": ""})
        return pd.read_csv(BytesIO(content), dtype=str, keep_default_na=False,
                           encoding="utf-8-sig", sep=None, engine="python")
    except (ValueError, UnicodeDecodeError, pd.errors.ParserError, json.JSONDecodeError) as e:
        raise ValueError(f"File tidak bisa dibaca sebagai CSV/JSON: {e}")


# --------------------------------------------------------------------------------------
# Vector database, agent, dan LLM
# --------------------------------------------------------------------------------------
def index_status():
    """Jumlah dokumen di vector database: KB (harus 37) dan memori."""
    import common
    kb = common.get_collection("knowledge_base").count()
    mem = common.get_collection("user_memory").count()
    return {"kb": kb, "memory": mem, "ready": kb > 0 and mem > 0}


def ensure_index():
    """Bangun indeks KB dan muat data contoh memori kalau masih kosong. Tidak butuh LLM."""
    import c4_rag_pipeline
    import c5_memory
    st = index_status()
    built = {}
    if st["kb"] == 0:
        built["kb"] = c4_rag_pipeline.build_kb_index()
    if st["memory"] == 0:
        built["conversations"], built["profiles"] = c5_memory.load_seed_data()
    return built


def llm_config_problem():
    """Teks masalah konfigurasi LLM, atau None kalau LLM_MODEL sudah diisi."""
    if os.environ.get("LLM_MODEL"):
        return None
    return ("LLM_MODEL belum diatur. Salin `.env.example` menjadi `.env`, isi `LLM_MODEL` dan "
            "kunci API penyedia (mis. `GOOGLE_API_KEY`), lalu jalankan ulang aplikasi.")


def build_agent():
    """Buat PaceMateAgent (Paket D). Dipisah supaya mudah diganti saat pengujian."""
    from c8_agent import PaceMateAgent
    return PaceMateAgent()


def memory_texts(conv_ids):
    """Teks percakapan lama yang dipakai agent (untuk ditampilkan di UI)."""
    import common
    if not conv_ids:
        return {}
    r = common.get_collection("user_memory").get(ids=[f"conv_{c}" for c in conv_ids])
    return {i.removeprefix("conv_"): d for i, d in zip(r["ids"], r["documents"])}
