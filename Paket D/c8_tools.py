"""C8 - Pembungkus LangChain untuk tool C6 (analisis aktivitas) dan C7 (knowledge assistant).

C6 dan C7 mengembalikan dict (C6 bahkan berisi DataFrame), padahal LLM butuh teks.
Di sini hasilnya diubah menjadi teks ringkas. user_id TIDAK diminta dari LLM: diambil
dari config, supaya LLM tidak bisa membuka data pengguna lain.
"""
import c8_config  # noqa: F401  (harus pertama: mengatur path dan variabel lingkungan)

import pandas as pd
from langchain_core.runnables import RunnableConfig
from langchain_core.tools import tool

import c6_activity_analyzer as c6
import c7_knowledge_assistant as c7

KB_PREVIEW_CHARS = 1200  # batas panjang tiap kutipan KB agar konteks tidak membengkak


def _fmt(x, nd=1, empty="-"):
    return empty if pd.isna(x) else f"{x:.{nd}f}"


def format_analysis(result):
    """Ubah keluaran analyze_activity() (C6) menjadi teks untuk LLM."""
    if not result.get("success"):
        return result.get("message", "Data aktivitas tidak tersedia.")

    perf, rec = result["performance"], result["recommendation"]
    acts = result["activity"]["activities"]
    weekly = result["weekly_summary"]["weekly_summary"].copy()

    # menit lari dan jalan per minggu dihitung di sini, bukan oleh LLM (dibutuhkan untuk
    # membandingkan dengan pedoman intensitas sedang/berat)
    by_type = (acts.pivot_table(index="week_number", columns="activity_type",
                                values="duration_min", aggfunc="sum", fill_value=0)
                   .reindex(columns=["running", "walking"], fill_value=0))
    weekly = weekly.merge(by_type, left_on="week_number", right_index=True, how="left")
    weekly[["running", "walking"]] = weekly[["running", "walking"]].fillna(0)

    pace_dir = "makin cepat" if perf["pace_change_percent"] < 0 else "makin lambat"
    lines = [
        f"ANALISIS AKTIVITAS: {perf['name']} ({perf['user_id']})",
        "",
        "RINGKASAN",
        f"- Total sesi: {perf['total_sessions']}; total jarak {perf['total_distance_km']:.2f} km; "
        f"total durasi {perf['total_duration_min']:.1f} menit",
        f"- Minggu aktif: {perf['active_weeks']}; target mingguan tercapai {perf['weeks_target_met']} minggu",
        f"- Detak jantung rata-rata seluruh sesi: {_fmt(acts['avg_heart_rate'].mean())} bpm; "
        f"maksimum tercatat: {_fmt(acts['max_heart_rate'].max(), 0)} bpm "
        f"({int(acts['avg_heart_rate'].isna().sum())} sesi tanpa data detak jantung)",
        "",
        "PERKEMBANGAN PERFORMA",
        f"- Tren: {perf['trend']}. Pace rata-rata 3 minggu pertama {perf['pace_first']:.2f} menit/km "
        f"-> 3 minggu terakhir {perf['pace_last']:.2f} menit/km "
        f"(perubahan {perf['pace_change_percent']:+.1f}%, {pace_dir}; pace lebih kecil = lebih cepat)",
        "",
        "REKOMENDASI TARGET MINGGU DEPAN (heuristik dari riwayat, bukan saran medis)",
        f"- Jarak {rec['recommended_distance_km']:.1f} km; durasi {rec['recommended_duration_min']:.0f} menit",
        "",
        "RINGKASAN PER MINGGU (sesi 0 = tidak ada aktivitas pada minggu itu)",
        "minggu | sesi | jarak_km | durasi_menit | menit_lari | menit_jalan | pace_min/km | hr_avg | target_menit | target_tercapai",
    ]
    for _, w in weekly.iterrows():
        lines.append(" | ".join([
            str(int(w["week_number"])), str(int(w["num_sessions"])),
            _fmt(w["total_distance_km"], 2), _fmt(w["total_duration_min"], 1),
            _fmt(w["running"], 1), _fmt(w["walking"], 1),
            _fmt(w["avg_pace_min_per_km"], 2), _fmt(w["avg_heart_rate"], 1),
            str(int(w["weekly_target_minutes"])), "ya" if w["target_met"] else "tidak"]))
    missing = [str(int(w)) for w in weekly.loc[weekly["num_sessions"] == 0, "week_number"]]
    if missing:
        lines.append(f"Minggu tanpa data aktivitas: {', '.join(missing)}")
    return "\n".join(lines)


def format_knowledge(result):
    """Ubah keluaran search_knowledge() (C7) menjadi teks bersumber untuk LLM."""
    if not result.get("success"):
        return result.get("message", "Pencarian Knowledge Base gagal.")
    if not result.get("found"):
        return result.get("message", "Tidak ada informasi yang sesuai di Knowledge Base.")

    lines = ["KUTIPAN KNOWLEDGE BASE (jawab hanya dari kutipan ini; kalau tidak menjawab "
             "pertanyaan, katakan informasinya tidak ada di Knowledge Base):", ""]
    for i, (r, ref) in enumerate(zip(result["results"], result["references"]), start=1):
        text = r["text"] if len(r["text"]) <= KB_PREVIEW_CHARS else r["text"][:KB_PREVIEW_CHARS] + " ..."
        lines += [f"[{i}] {ref['source_name']} - {ref['section_title']}", text, ""]
    seen, sources = set(), []
    for ref in result["references"]:
        key = (ref["source_name"], ref["source_url"])
        if key not in seen:
            seen.add(key)
            sources.append(f"- {ref['source_name']}: {ref['source_url']}")
    lines += ["SUMBER:"] + sources
    return "\n".join(lines)


@tool
def activity_performance_analyzer(config: RunnableConfig) -> str:
    """Analisis aktivitas lari/jalan kaki PENGGUNA YANG SEDANG MENGOBROL: total jarak, durasi,
    pace, detak jantung, ringkasan per minggu (termasuk menit lari dan menit jalan), tren
    performa, dan rekomendasi target minggu depan. Panggil untuk pertanyaan tentang riwayat atau
    perkembangan pengguna. Tidak butuh argumen; data pengguna dipilih otomatis."""
    user_id = (config.get("configurable") or {}).get("user_id")
    if not user_id:
        return "Pengguna belum teridentifikasi, analisis aktivitas tidak bisa dijalankan."
    try:
        return format_analysis(c6.analyze_activity(user_id))
    except FileNotFoundError as e:
        return f"Data aktivitas belum diproses: {e}"


@tool
def running_walking_knowledge_assistant(question: str) -> str:
    """Cari jawaban di Knowledge Base latihan lari dan jalan kaki (NHS Couch to 5K, CDC):
    program latihan bertahap, durasi aktivitas yang dianjurkan, jenis aktivitas intensitas
    sedang/berat, pemanasan, pemulihan, dan tips umum. Kembalikan kutipan beserta sumbernya.
    Masukkan pertanyaan dalam bahasa Indonesia atau Inggris."""
    return format_knowledge(c7.search_knowledge(question, k=5))


ALL_TOOLS = [activity_performance_analyzer, running_walking_knowledge_assistant]
