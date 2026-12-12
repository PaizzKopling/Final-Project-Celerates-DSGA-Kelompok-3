import torch  
import os
import pandas as pd

from common import PAKET_A
from c4_rag_pipeline import retrieve_kb
from c5_memory import recall_memory

# ringkas daftar skor jadi teks min/maks (dan rata-rata), aman kalau daftarnya kosong
def stat(xs, with_mean=False):
    if not xs:
        return "tidak ada data (n=0)"
    mean = f"  rata2={sum(xs) / len(xs):.3f}" if with_mean else ""
    return f"min={min(xs):.3f}{mean}  maks={max(xs):.3f}  (n={len(xs)})"

# ambil hasil KB teratas untuk satu pertanyaan, min_score=-1 supaya hasil tidak terbuang walau skornya rendah
def top_score_kb(question):
    hits = retrieve_kb(question, k=1, min_score=-1)
    return hits[0] if hits else None

# bandingkan skor teratas soal di dalam KB vs soal di luar KB
def calibrate_kb(q):
    print("=== KB: skor teratas ===")

    # soal yang jawabannya ADA di KB
    inscope = []
    for question in q[q.category == "rag_knowledge"].question:
        top = top_score_kb(question)
        if top:
            inscope.append(top["score"])
    print("Di dalam KB:", stat(inscope, with_mean=True))

    # soal yang jawabannya TIDAK ada di KB (kalori, zona detak jantung)
    for _, r in q[q.category == "rag_out_of_scope"].iterrows():
        top = top_score_kb(r.question)
        if top:
            print(f"Di luar KB {r.eval_id}: {top['score']:.3f}  "
                  f"(terambil: {top['doc_id']} > {top['section_title']})")

# bandingkan skor percakapan yang benar vs percakapan lain milik user yang sama
def calibrate_memory(q):
    print("\n=== Memori: skor percakapan benar vs percakapan lain milik user yang sama ===")
    good, bad = [], []

    for _, r in q[q.category == "memory_recall"].iterrows():
        conv = r.source_reference.split(":")[1].strip()  # conv_id yang seharusnya terambil
        # min_score=-1 supaya semua skor tercatat, tidak ada yang disaring
        for h in recall_memory(r.user_id, r.question, k=10, min_score=-1):
            (good if h["conv_id"] == conv else bad).append(h["score"])

    print("Benar :", stat(good))
    print("Salah :", stat(bad))

def main():
    q = pd.read_csv(os.path.join(PAKET_A, "data/eval/eval_questions.csv"))
    calibrate_kb(q)
    calibrate_memory(q)

if __name__ == "__main__":
    main()