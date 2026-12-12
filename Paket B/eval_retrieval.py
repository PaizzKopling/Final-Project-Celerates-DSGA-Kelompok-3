import torch  
import os
import re
import pandas as pd

from common import PAKET_A
from c4_rag_pipeline import retrieve_kb
from c5_memory import recall_memory

K = 3  # jumlah hasil teratas yang dianggap "terambil"
q = pd.read_csv(os.path.join(PAKET_A, "data/eval/eval_questions.csv"))

# mengubah teks kunci jawaban, mis. "KB01 > Milestones; Couch to 5K Week 5" menjadi himpunan pasangan (dokumen, section) yang dianggap benar
def expected_sections(ref):
    doc, rest = ref.split(">", 1)
    return {(doc.strip(), s.strip()) for s in re.split(r"[;,]", rest)}

rows = []  # tiap baris: (kategori, id soal, lulus atau tidak)

# soal KB: lulus jika minimal satu section yang benar ada di top-K
for _, r in q[q.category == "rag_knowledge"].iterrows():
    exp = expected_sections(r.source_reference)
    got = {(h["doc_id"], h["section_title"]) for h in retrieve_kb(r.question, k=K)}
    rows.append(("rag_knowledge", r.eval_id, bool(exp & got)))

# soal memori: lulus jika percakapan yang benar ada di top-K milik user itu
for _, r in q[q.category == "memory_recall"].iterrows():
    conv = r.source_reference.split(":")[1].strip()
    got = {h["conv_id"] for h in recall_memory(r.user_id, r.question, k=K)}
    rows.append(("memory_recall", r.eval_id, conv in got))

# soal "tidak pernah disebut" dan "milik user lain": lulus jika hasilnya kosong
for _, r in q[q.category.isin(["memory_absent", "memory_isolation"])].iterrows():
    rows.append((r.category, r.eval_id, len(recall_memory(r.user_id, r.question, k=K)) == 0))

# ringkasan per kategori (sum = jumlah lulus, count = jumlah soal) dan daftar soal yang gagal
df = pd.DataFrame(rows, columns=["category", "eval_id", "pass"])
print(df.groupby("category")["pass"].agg(["sum", "count", "mean"]))
print(df[~df["pass"]])