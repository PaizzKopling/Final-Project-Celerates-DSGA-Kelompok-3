import torch  
import os
import re
import pandas as pd

from common import PAKET_A
from c4_rag_pipeline import retrieve_kb

K_SHOW = 5  # jumlah hasil yang diambil dan ditampilkan untuk soal yang gagal
K_MAIN = 3  # batas top-K yang dianggap "lulus"

# Baca soal evaluasi, ambil yang kategori rag_knowledge saja
def load_questions():
    path = os.path.join(PAKET_A, "data/eval/eval_questions.csv")
    q = pd.read_csv(path)
    return q[q.category == "rag_knowledge"]

# Ubah kunci jawaban, contoh 'KB01 > Milestones; Couch to 5K Week 5', menjadi himpunan pasangan (doc_id, section_title) yang dianggap benar
def expected_sections(ref):
    doc, rest = ref.split(">", 1)
    return {(doc.strip(), s.strip()) for s in re.split(r"[;,]", rest)}

# Cetak detail satu soal yang gagal di top-3: pertanyaan, jawaban benar, dan hasil terambil
def print_failure(row, expected, results, ok5):
    print(f"\n{row.eval_id} (top-3 gagal, top-5 {'kena' if ok5 else 'GAGAL'})")
    print("  Tanya    :", row.question)
    print("  Seharusnya:", sorted(expected))
    for i, h in enumerate(results, 1):
        print(f"  {i}. {h['score']:.3f}  {h['doc_id']} > {h['section_title']}")

def main():
    q = load_questions()
    hit3 = hit5 = 0

    for _, r in q.iterrows():
        expected = expected_sections(r.source_reference)
        results = retrieve_kb(r.question, k=K_SHOW)
        got = [(h["doc_id"], h["section_title"]) for h in results]

        # lulus jika minimal satu section yang benar ada di top-K
        ok3 = bool(expected & set(got[:K_MAIN]))
        ok5 = bool(expected & set(got[:K_SHOW]))
        hit3 += ok3
        hit5 += ok5

        if not ok3:
            print_failure(r, expected, results, ok5)

    print(f"\nHit rate top-{K_MAIN}: {hit3}/{len(q)} | top-{K_SHOW}: {hit5}/{len(q)}")


if __name__ == "__main__":
    main()