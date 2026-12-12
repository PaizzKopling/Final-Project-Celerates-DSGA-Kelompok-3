# Paket B - Vector Database (RAG dan Memori)

Dua "perpustakaan" untuk chatbot *Personal Running & Walking Coach*:

1. **Knowledge Base (C4):** 37 bagian dokumen NHS dan CDC, dicari berdasarkan arti, lengkap dengan sumbernya.
2. **Long-Term Memory (C5):** percakapan lama dan profil tiap pengguna. Pencarian selalu dibatasi pada `user_id` yang bertanya.

Teknologi: Chroma (jarak cosine) dan embedding multibahasa `paraphrase-multilingual-MiniLM-L12-v2` (dokumen berbahasa Inggris, pertanyaan berbahasa Indonesia).
Versi yang diuji: Python 3.10, chromadb 1.5.9, sentence-transformers 6.3.0, torch 2.11.0, pandas 2.3.3.

## Isi folder

| File | Fungsi |
|---|---|
| `common.py` | Model embedding, koneksi Chroma, lokasi folder |
| `c4_rag_pipeline.py` | Membangun indeks KB dan fungsi `retrieve_kb` |
| `c5_memory.py` | Fungsi memori dan profil |
| `eval_retrieval.py` | Menghitung hit rate |
| `diagnose_rag.py` | Menampilkan soal KB yang gagal |
| `calibrate.py` | Membandingkan skor benar dan salah |
| `requirements.txt` | Daftar paket (versi dikunci) |

Folder `vector_db/` dibuat otomatis dan tidak perlu masuk repositori.

## Cara menjalankan

Folder `Paket B` harus bersebelahan dengan `Paket A` (yang berisi `data/` dan `knowledge_base/`). Jalankan dari dalam `Paket B`.

```
Kode_Projek_Stupen/
├── Paket A/
└── Paket B/
```

```
pip install -r requirements.txt
$env:PAKET_A_DIR="..\Paket A"      # Windows PowerShell
```

Variabel `PAKET_A_DIR` hanya berlaku di terminal yang sedang terbuka. Lalu jalankan berurutan:

```
python c4_rag_pipeline.py     # harus tertulis "Chunk terindeks: 37"
python c5_memory.py           # harus tertulis (10, 10)
python eval_retrieval.py      # hitung hit rate
python diagnose_rag.py        # opsional: soal KB yang gagal
python calibrate.py           # opsional: kalibrasi ambang skor
```

Run pertama mengunduh model (sekitar 470 MB), jadi butuh internet. Setelah mengubah kode KB, jalankan `c4_rag_pipeline.py` dulu sebelum evaluasi.

## Fungsi untuk modul lain

```python
from c4_rag_pipeline import retrieve_kb
from c5_memory import recall_memory, get_profile, save_conversation

retrieve_kb("Berapa menit jalan cepat per minggu?", k=5)
recall_memory("U01", "Aku biasanya lari jam berapa?")
get_profile("U01")
save_conversation("U01", "C11", "2026-12-12", [("user", "..."), ("assistant", "...")])
```

- `retrieve_kb` mengembalikan list dict urut dari yang paling mirip. Isi tiap dict: `text`, `score`, `doc_id`, `title`, `source_name`, `source_url`, `section_title`.
- `recall_memory` mengembalikan `text`, `score`, `conv_id`, `session_date`. Hasilnya `[]` kalau pengguna belum punya percakapan atau tidak ada yang cukup relevan.
- `get_profile` mengembalikan dict (`age`, `fitness_level`, `preferred_activity`, `weekly_target_minutes`, `personal_goal`) atau `None`.
- `conv_id` harus unik per pengguna. Memakai `user_id` dan `conv_id` yang sama akan menimpa percakapan lama.

## Hasil evaluasi

| Uji | Hasil |
|---|---|
| Retrieval KB top-3 (16 soal) | 12/16 (75%) |
| Retrieval KB top-5 (16 soal) | 14/16 (87,5%) |
| Memori: `memory_recall` | 10/10 |
| Memori: `memory_absent` | 2/2 |
| Memori: `memory_isolation` | 2/2 |

## Keputusan desain

- **1 bagian dokumen = 1 chunk.** Dokumen sudah dipecah per bagian `## ...` dan tiap bagian pendek.
- **Judul dokumen tidak di-embed**, karena membuat semua chunk KB01 terlihat mirip. Judul tetap ada di metadata sebagai sumber.
- **Glosarium Inggris-Indonesia.** Kata kunci Indonesia (mis. "pemanasan" untuk *warm-up*) ditambahkan ke teks yang di-embed, bukan ke teks yang ditampilkan.
- **Aturan nomor minggu.** Embedding lemah membedakan angka, jadi kalau pertanyaan menyebut "minggu ke-N" (1-9), bagian "Couch to 5K Week N" ikut dipastikan terambil. Frasa seperti "seminggu 3 kali" tidak dianggap nomor minggu.
- **ID memori memuat `user_id`** (`conv_{user_id}_{conv_id}`), jadi `conv_id` yang sama milik pengguna berbeda tidak saling menimpa.

## Catatan untuk Paket C dan D

- **Pakai `k=5` untuk `retrieve_kb`.** Hit rate naik dari 75% (top-3) ke 87,5% (top-5).
- **Pertanyaan di luar KB (kalori, zona detak jantung) tidak bisa disaring lewat skor.** Skor soal dalam KB (0,46-0,80) tumpang tindih dengan soal luar KB (0,56-0,59). Agen perlu diinstruksikan: jawab hanya dari konteks yang diambil, dan katakan tidak tersedia kalau jawabannya tidak ada.
- **`recall_memory` bisa memuat percakapan kurang relevan.** Skor benar (0,34-0,69) dan salah (0,29-0,50) tumpang tindih, jadi ambang `0.30` hanya batas bawah yang aman. Pakai ingatan hanya kalau nyambung dengan pertanyaan, dan selalu kirim `user_id` yang benar.

## Keterbatasan

- Set evaluasi kecil, dan perbaikan retrieval disusun setelah melihat soal yang gagal, jadi angkanya bukan uji pada data baru.
- Uji memori ringan: tiap pengguna hanya punya 1-2 percakapan, dan hasil kosong untuk `memory_absent` dan `memory_isolation` datang dari filter `user_id`, bukan dari ambang skor.
- RAG-02 dan RAG-07 (Couch to 5K) masih meleset karena bagian "Week N" yang pendek dan mirip menutupi bagian lain. Aturan nomor minggu hanya berlaku untuk minggu 1-9.

## Pemecahan masalah

| Masalah | Solusi |
|---|---|
| `WinError 1114` saat memuat torch | Pastikan `import torch` ada di baris pertama file. Jika masih terjadi, pasang Microsoft Visual C++ Redistributable (x64) lalu mulai ulang VS Code. |
| File atau folder tidak ditemukan | `PAKET_A_DIR` belum diatur ke folder Paket A yang berisi `data/` dan `knowledge_base/`. |
| Hasil evaluasi tidak berubah setelah mengubah kode | Indeks belum dibangun ulang. Jalankan `python c4_rag_pipeline.py` dulu. |
| Pesan `Redirects are currently not supported` atau `Loading weights` | Hanya info dari torch dan sentence-transformers. Abaikan. |
