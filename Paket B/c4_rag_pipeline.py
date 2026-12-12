"""C4 - Pipeline RAG: baca Knowledge Base (KB) -> 1 section = 1 chunk -> embedding -> Chroma -> retriever."""
import torch
import os
import re
import sys

from common import PAKET_A, get_client, get_collection, get_embedder

KB_COLLECTION = "knowledge_base"
META_FIELDS = ("doc_id", "title", "source_name", "source_url", "section_title")

# Istilah Inggris menjadi kata kunci Indonesia, ditambahkan ke teks yang di-embed (bukan menerjemahkan dokumen)
GLOSSARY = [
    (r"warm-?up",             "pemanasan"),
    (r"cool-?down",           "pendinginan"),
    (r"\brepeat",             "mengulang, ulangi"),
    (r"rest day",             "hari istirahat"),
    (r"\bshoes\b",            "sepatu, perlengkapan"),
    (r"\bposture\b",          "postur tubuh"),
    (r"\bbreath",             "pernapasan"),
    (r"motivat",              "motivasi, semangat"),
    (r"\bstretch",            "peregangan"),
    (r"brisk",                "jalan cepat"),
    (r"moderate",             "intensitas sedang"),
    (r"vigorous",             "intensitas berat"),
    (r"muscle-strengthening", "penguatan otot"),
]

# mendeteksi penyebutan nomor minggu dalam pertanyaan pengguna (inggris/indonesia)
WEEK_RE = re.compile(
    r"(?<![a-z])(?:minggu|pekan|week)\s*(?:ke)?\s*-?\s*(\d{1,2})\b"
    r"(?!\s*(?:kali|x|hari|sesi|menit|km|times|days|sessions))",
    re.IGNORECASE)

# membaca seluruh section Knowledge Base dari folder Paket A menggunakan file c2_load_knowledge_base.py
def _load_sections():
    if PAKET_A not in sys.path:
        sys.path.insert(0, PAKET_A)
    import c2_load_knowledge_base as c2

    c2.KB_FOLDER = os.path.join(PAKET_A, "knowledge_base")  
    return c2.load_all_sections()

# cari istilah Inggris di satu section, lalu kembalikan kata kunci Indonesia dari GLOSSARY
# section "Couch to 5K Week N" dikecualikan karena pemanasan di sana hanya disebut sambil lalu
def _keywords_id(section_title, text):
    if section_title.startswith("Couch to 5K Week"):
        return ""
    haystack = f"{section_title}\n{text}"
    return ", ".join(idn for pat, idn in GLOSSARY if re.search(pat, haystack, re.IGNORECASE))

# membangun indeks Knowledge Base ke dalam ChromaDB
def build_kb_index(rebuild=True):
    # menghapus koleksi Knowledge Base lama di ChromaDB sebelum membuat indeks baru
    if rebuild:
        try:
            get_client().delete_collection(KB_COLLECTION)
        except Exception:
            pass  

    docs, embed_texts, metas, ids = [], [], [], []

    # memproses setiap section Knowledge Base satu per satu, kemudian menyiapkan teks, kata kunci, metadata, dan ID unik untuk masing-masing section
    for i, s in enumerate(_load_sections()):
        doc = f"{s['section_title']}\n{s['text']}"
        kw = _keywords_id(s["section_title"], s["text"])
        docs.append(doc)
        embed_texts.append(doc + (f"\nKata kunci: {kw}" if kw else ""))
        metas.append({k: s[k] for k in META_FIELDS})
        ids.append(f"{s['doc_id']}_{i:02d}")  

    col = get_collection(KB_COLLECTION)

    # embedding dihitung sendiri karena teks yang di-embed berbeda dari teks yang ditampilkan
    vectors = [list(map(float, v)) for v in get_embedder()(embed_texts)]
    col.add(documents=docs, embeddings=vectors, metadatas=metas, ids=ids)
    return col.count()

# mencari chunk "Couch to 5K Week N" jika pertanyaan menyebut nomor minggu
# mengembalikan (id, dokumen, metadata, jarak), atau None jika tidak ada nomor minggu
def _forced_week_hit(col, query):
    m = WEEK_RE.search(query)
    if not m or not 1 <= int(m.group(1)) <= 9:
        return None
    where = {"$and": [{"doc_id": "KB01"},
                      {"section_title": f"Couch to 5K Week {int(m.group(1))}"}]}
    r = col.query(query_texts=[query], n_results=1, where=where)
    if not r["ids"][0]:
        return None
    return r["ids"][0][0], r["documents"][0][0], r["metadatas"][0][0], r["distances"][0][0]

# mencari k chunk Knowledge Base yang paling mirip dengan pertanyaan pengguna
# mengembalikan list dict: text, score, doc_id, title, source_name, source_url, section_title
# min_score dibiarkan 0.0 karena skor pertanyaan di dalam dan di luar KB saling tumpang tindih
def retrieve_kb(query, k=3, min_score=0.0):
    col = get_collection(KB_COLLECTION)
    r = col.query(query_texts=[query], n_results=k)
    hits = list(zip(r["ids"][0], r["documents"][0], r["metadatas"][0], r["distances"][0]))

    forced = _forced_week_hit(col, query)
    if forced:  
        hits = ([forced] + [h for h in hits if h[0] != forced[0]])[:k]

    out = []
    for _id, doc, meta, dist in hits:
        score = 1 - dist  # Chroma memberi jarak (kecil = mirip), dibalik menjadi skor (besar = mirip)
        if score >= min_score:
            out.append({"text": doc, "score": round(score, 4), **meta})
    return out


if __name__ == "__main__":
    print("Chunk terindeks:", build_kb_index())
    for h in retrieve_kb("Berapa menit aktivitas sedang yang disarankan per minggu?"):
        print(h["score"], h["doc_id"], h["section_title"])