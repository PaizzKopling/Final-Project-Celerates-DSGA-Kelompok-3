"""C10 - Evaluasi menyeluruh agent PaceMate memakai soal dan kunci jawaban dari Paket A.

    python "Paket E/e_eval.py"                          # semua 91 soal (butuh LLM_MODEL + kunci API)
    python "Paket E/e_eval.py" --category rag_knowledge --limit 5
    python "Paket E/e_eval.py" --ids ACT-01 MEM-15
    python "Paket E/e_eval.py" --summarize "Paket E/eval_results/eval_results.csv"

Yang dinilai otomatis:
  - routing : apakah tool/ingatan yang dipakai agent sesuai kolom tool_expected
  - angka   : jawaban bertipe number/list dicocokkan ke kunci dengan toleransi dari file soal
  - isolasi : MEM-15 dan MEM-16 gagal otomatis kalau info milik pengguna lain bocor
Jawaban bertipe text (tren, isi percakapan, "tidak ada di KB") dinilai manual: isi kolom
`skor_manual` (1 benar, 0 salah) di CSV hasil, lalu jalankan lagi dengan --summarize.

Evaluasi memakai data Paket A apa adanya (bukan workspace aplikasi) dan, secara default,
vector database SEMENTARA, supaya percakapan uji tidak mencemari memori sungguhan.
"""
import argparse
import math
import os
import re
import sys
import tempfile
import time
from pathlib import Path

import pandas as pd

E_DIR = Path(__file__).resolve().parent
EVAL_CSV = E_DIR.parent / "Paket A" / "data" / "eval" / "eval_questions.csv"
TOOL_1 = "activity_performance_analyzer"
TOOL_2 = "running_walking_knowledge_assistant"
EVAL_USER = "U00"   # soal Knowledge Base tidak punya user_id; pengguna ini tidak punya data apa pun

# info milik pengguna lain yang TIDAK boleh muncul (lihat kolom expected_answer MEM-15 dan MEM-16)
FORBIDDEN = {"MEM-15": ["14 februari"], "MEM-16": ["taman bungkul"]}

GROUPS = {
    "Analisis aktivitas": ["activity_analysis", "recommendation"],
    "Jawaban berbasis dokumen": ["rag_knowledge", "rag_out_of_scope"],
    "Ingatan percakapan": ["memory_recall", "memory_absent", "memory_isolation"],
    "Alur menyeluruh": ["combined", "memory_plus_activity"],
}


# --------------------------------------------------------------------------------------
# Penilaian
# --------------------------------------------------------------------------------------
_NUM = re.compile(r"\d+(?:[.,]\d+)*")
_THOUSANDS = re.compile(r"^\d{1,3}(?:\.\d{3})+$")


def extract_numbers(text, alt=False):
    """Angka dalam teks. Format Indonesia: '84,79' = 84.79 dan '1.234' = 1234.
    alt=True juga menyertakan bacaan lain untuk '1.234' (1.234) agar tidak salah menilai."""
    out = []
    for tok in _NUM.findall(str(text)):
        if _THOUSANDS.match(tok):
            out.append(float(tok.replace(".", "")))
            if alt:
                out.append(float(tok))
        else:
            out.append(float(tok.replace(",", ".")))
    return out


def _tol(row):
    t = row.get("tolerance")
    return 0.0 if t is None or (isinstance(t, float) and math.isnan(t)) else float(t)


def score_answer(row, reply):
    """(skor, catatan). skor 1/0 untuk yang bisa dinilai otomatis, None kalau perlu dinilai manual."""
    low = str(reply).lower()
    for phrase in FORBIDDEN.get(row.get("eval_id"), []):
        if phrase in low:
            return 0, f"BOCOR: muncul '{phrase}' milik pengguna lain"
    kind = row.get("answer_type")
    if kind in ("number", "list"):
        expected = extract_numbers(row["expected_answer"])
        got = extract_numbers(reply, alt=True)
        tol = _tol(row)
        ok = bool(expected) and all(any(abs(g - e) <= tol + 1e-9 for g in got) for e in expected)
        return int(ok), "angka dicocokkan ke kunci"
    return None, "dinilai manual"


def routing_ok(tool_expected, category, tools_used, memories_used):
    """True/False kalau bisa dinilai, None kalau perlu penilaian manual."""
    tools = set(tools_used or [])
    if tool_expected == "activity_analyzer":
        return TOOL_1 in tools
    if tool_expected == "knowledge_assistant":
        return TOOL_2 in tools
    if tool_expected == "both":
        if category == "memory_plus_activity":
            return TOOL_1 in tools and bool(memories_used)
        return TOOL_1 in tools and TOOL_2 in tools
    if tool_expected == "memory":
        return bool(memories_used) if category == "memory_recall" else None
    return None


# --------------------------------------------------------------------------------------
# Menjalankan evaluasi
# --------------------------------------------------------------------------------------
def run_eval(agent, ids=None, categories=None, limit=None, sleep=0.0, out_dir=None, progress=print):
    q = pd.read_csv(EVAL_CSV)
    if ids:
        q = q[q["eval_id"].isin(ids)]
    if categories:
        q = q[q["category"].isin(categories)]
    if limit:
        q = q.head(limit)

    rows = []
    for n, (_, r) in enumerate(q.iterrows(), start=1):
        uid = r["user_id"] if isinstance(r["user_id"], str) else EVAL_USER
        rec = {"eval_id": r["eval_id"], "category": r["category"], "tool_expected": r["tool_expected"],
               "user_id": uid, "question": r["question"], "expected_answer": r["expected_answer"],
               "reply": "", "tools_used": "", "memories_used": "", "health_flag": False,
               "routing_ok": None, "auto_score": None, "auto_note": "", "error": ""}
        try:
            out = agent.chat(uid, r["question"], agent.new_session_id())
            rec.update(reply=out["reply"], tools_used=",".join(out["tools_used"]),
                       memories_used=",".join(out["memories_used"]), health_flag=out["health_flag"])
            rec["routing_ok"] = routing_ok(r["tool_expected"], r["category"],
                                           out["tools_used"], out["memories_used"])
            rec["auto_score"], rec["auto_note"] = score_answer(r.to_dict(), out["reply"])
        except Exception as e:  # noqa: BLE001 - satu soal gagal tidak boleh menghentikan evaluasi
            rec["error"] = f"{type(e).__name__}: {e}"
        rec["needs_manual_review"] = bool(rec["error"] or rec["auto_score"] is None
                                          or rec["auto_score"] == 0 or rec["routing_ok"] is None)
        rec["skor_manual"] = ""
        rows.append(rec)
        progress(f"[{n}/{len(q)}] {rec['eval_id']}: routing={rec['routing_ok']} skor={rec['auto_score']}"
                 + (f" ERROR {rec['error']}" if rec["error"] else ""))
        if sleep:
            time.sleep(sleep)

    df = pd.DataFrame(rows)
    if out_dir is not None:
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        df.to_csv(out_dir / "eval_results.csv", index=False, encoding="utf-8-sig")
        (out_dir / "eval_summary.md").write_text(summarize(df), encoding="utf-8")
    return df


def summarize(df):
    """Tabel ringkasan (markdown) untuk Laporan Tabel 3.1. Skor akhir = skor otomatis, atau
    skor_manual untuk soal yang tidak bisa dinilai otomatis."""
    df = df.copy()
    manual = pd.to_numeric(df.get("skor_manual"), errors="coerce")
    auto = pd.to_numeric(df["auto_score"], errors="coerce")
    df["final"] = auto.where(auto.notna(), manual)
    df.loc[auto == 0, "final"] = 0      # gagal otomatis (angka salah, info bocor) tidak bisa ditebus manual
    r = df["routing_ok"].map({True: 1.0, False: 0.0, "True": 1.0, "False": 0.0})

    def pct(s):
        s = s.dropna()
        return "-" if s.empty else f"{s.mean() * 100:.0f}% ({int(s.sum())}/{len(s)})"

    lines = ["| Skenario uji | Soal | Routing tool/ingatan benar | Jawaban benar | Belum dinilai |",
             "|---|---|---|---|---|"]
    for name, cats in GROUPS.items():
        m = df["category"].isin(cats)
        if m.any():
            lines.append(f"| {name} | {int(m.sum())} | {pct(r[m])} | {pct(df.loc[m, 'final'])} "
                         f"| {int(df.loc[m, 'final'].isna().sum())} |")
    lines.append(f"| **Semua** | {len(df)} | {pct(r)} | {pct(df['final'])} | {int(df['final'].isna().sum())} |")
    err = int((df["error"].fillna("") != "").sum())
    if err:
        lines.append(f"\nSoal yang gagal dijalankan (error LLM/jaringan): {err}. Jalankan ulang dengan --ids.")
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ids", nargs="*")
    ap.add_argument("--category", nargs="*")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--sleep", type=float, default=0.0, help="jeda antar soal (detik), untuk batas kuota API")
    ap.add_argument("--out", default=str(E_DIR / "eval_results"))
    ap.add_argument("--use-existing-db", action="store_true",
                    help="pakai vector database sungguhan (percakapan uji ikut tersimpan di sana!)")
    ap.add_argument("--summarize", metavar="CSV", help="hitung ulang ringkasan dari CSV hasil (setelah skor_manual diisi)")
    args = ap.parse_args()

    if args.summarize:
        df = pd.read_csv(args.summarize, keep_default_na=False, na_values=[""])
        text = summarize(df)
        print(text)
        Path(args.summarize).with_name("eval_summary.md").write_text(text, encoding="utf-8")
        return

    if not args.use_existing_db:
        os.environ["VECTOR_DB_DIR"] = tempfile.mkdtemp(prefix="pacemate_eval_db_")
    sys.path.insert(0, str(E_DIR))
    import e_backend as eb   # harus setelah VECTOR_DB_DIR diatur

    print("Menyiapkan indeks (pertama kali mengunduh model embedding)...")
    print("Indeks baru:", eb.ensure_index() or "sudah ada")
    df = run_eval(eb.build_agent(), ids=args.ids, categories=args.category, limit=args.limit,
                  sleep=args.sleep, out_dir=args.out)
    print("\n" + summarize(df))
    print(f"Hasil lengkap: {Path(args.out) / 'eval_results.csv'}")
    print("Isi kolom skor_manual (1/0) untuk soal bertipe text, lalu jalankan dengan --summarize.")


if __name__ == "__main__":
    main()
