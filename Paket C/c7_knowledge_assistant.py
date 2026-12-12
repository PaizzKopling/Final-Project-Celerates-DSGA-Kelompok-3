
"""C7 - Running and Walking Knowledge Assistant.

Mengambil informasi olahraga dari Knowledge Base Paket A
menggunakan retriever RAG Paket B.
"""

import sys
from pathlib import Path

# Menentukan lokasi folder proyek
BASE_DIR = Path(__file__).resolve().parent.parent
PAKET_B_DIR = BASE_DIR / "Paket B"

# Memasukkan Paket B ke Python import path
if str(PAKET_B_DIR) not in sys.path:
    sys.path.insert(0, str(PAKET_B_DIR))

# Menggunakan retriever yang sudah dibuat di Paket B
from c4_rag_pipeline import retrieve_kb


def search_knowledge(query, k=5):
    """Mencari informasi relevan dari Knowledge Base."""

    if not isinstance(query, str) or not query.strip():
        return {
            "success": False,
            "message": "Pertanyaan tidak boleh kosong.",
            "query": query,
            "results": [],
            "references": []
        }

    try:
        hits = retrieve_kb(query.strip(), k=k)

        if not hits:
            return {
                "success": True,
                "found": False,
                "message": "Informasi yang sesuai tidak ditemukan dalam Knowledge Base.",
                "query": query,
                "results": [],
                "references": []
            }

        results = []
        references = []

        for hit in hits:
            results.append({
                "text": hit["text"],
                "score": hit["score"],
                "doc_id": hit["doc_id"],
                "title": hit["title"],
                "section_title": hit["section_title"]
            })

            references.append({
                "source_name": hit["source_name"],
                "source_url": hit["source_url"],
                "title": hit["title"],
                "section_title": hit["section_title"]
            })

        return {
            "success": True,
            "found": True,
            "query": query,
            "total_results": len(results),
            "results": results,
            "references": references
        }

    except Exception as e:
        return {
            "success": False,
            "message": f"Terjadi kesalahan saat mencari Knowledge Base: {e}",
            "query": query,
            "results": [],
            "references": []
        }


if __name__ == "__main__":
    question = "Berapa menit aktivitas sedang yang disarankan per minggu?"

    result = search_knowledge(question)

    print("=== PENGUJIAN C7 ===")
    print("Pertanyaan:", question)
    print("Berhasil:", result["success"])

    if result["success"] and result["found"]:
        print("Jumlah hasil:", result["total_results"])

        for i, item in enumerate(result["results"], start=1):
            print(f"\n--- HASIL {i} ---")
            print("Dokumen:", item["title"])
            print("Bagian:", item["section_title"])
            print("Skor:", item["score"])
            print("Isi:", item["text"])

        print("\n=== REFERENSI ===")

        for ref in result["references"]:
            print("Sumber:", ref["source_name"])
            print("Judul:", ref["title"])
            print("Bagian:", ref["section_title"])
            print("URL:", ref["source_url"])
    else:
        print(result.get("message", "Tidak ada hasil."))
