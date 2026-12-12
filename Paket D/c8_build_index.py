"""Bangun vector database sekali (atau ulang dari nol):  python "Paket D/c8_build_index.py"

Mengisi indeks Knowledge Base (C4) dan memuat profil + percakapan contoh (C5).
Boleh dijalankan dari folder mana saja; path diatur oleh c8_config. Tidak perlu LLM atau kunci API.
"""
import c8_config  # noqa: F401  (harus pertama)

def build_all(reset=True):
    import common
    if reset:   # hapus isi lama (koleksi), bukan foldernya, supaya aman di Windows
        for name in ("knowledge_base", "user_memory"):
            try:
                common.get_client().delete_collection(name)
            except Exception:
                pass
    import c4_rag_pipeline
    import c5_memory
    n_kb = c4_rag_pipeline.build_kb_index()
    n_conv, n_prof = c5_memory.load_seed_data()
    return n_kb, n_conv, n_prof


if __name__ == "__main__":
    n_kb, n_conv, n_prof = build_all()
    print(f"Chunk KB terindeks: {n_kb} (harus 37)")
    print(f"Percakapan contoh: {n_conv}, profil: {n_prof} (harus 10 dan 10)")
