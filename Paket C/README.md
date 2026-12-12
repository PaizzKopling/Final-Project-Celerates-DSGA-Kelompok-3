# Paket C — Activity Analyzer dan Knowledge Assistant

## 1. Deskripsi

Paket C merupakan bagian dari proyek Personal Running & Walking Coach yang menyediakan dua tool utama, yaitu Activity Analyzer (C6) dan Knowledge Assistant (C7).

Paket ini menghubungkan hasil pengolahan data aktivitas dari Paket A dengan sistem Retrieval-Augmented Generation (RAG) dari Paket B.

## 2. Struktur Folder

```text
Paket C/
├── c6_activity_analyzer.py
├── c7_knowledge_assistant.py
└── README.md
```

## 3. C6 — Activity Analyzer

### Deskripsi

C6 digunakan untuk menganalisis riwayat aktivitas lari dan berjalan pengguna berdasarkan data yang telah diproses oleh Paket A.

### Sumber Data

C6 menggunakan tiga file hasil pemrosesan Paket A:

- `activities_clean.csv`
- `weekly_summary.csv`
- `user_progress.csv`

### Fungsi Utama

| Fungsi | Keterangan |
|---|---|
| `load_activity_data()` | Memuat seluruh data aktivitas yang diperlukan. |
| `get_user_activity()` | Mengambil riwayat aktivitas berdasarkan ID pengguna. |
| `get_weekly_summary()` | Mengambil ringkasan aktivitas mingguan pengguna. |
| `analyze_performance()` | Menganalisis performa dan perkembangan pengguna. |
| `recommend_next_target()` | Mengambil rekomendasi target aktivitas minggu berikutnya. |
| `analyze_activity()` | Menggabungkan seluruh proses analisis aktivitas pengguna. |

### Contoh Penggunaan

```python
from c6_activity_analyzer import analyze_activity

result = analyze_activity("U01")
print(result)
```

### Hasil Pengujian

Pengujian dilakukan menggunakan pengguna U01.

- Jumlah sesi aktivitas: 26
- Total jarak: 84.79 km
- Tren performa: membaik
- Rekomendasi jarak berikutnya: 11.1 km
- Rekomendasi durasi berikutnya: 87 menit

Rekomendasi merupakan hasil perhitungan heuristik dari data proyek, bukan rekomendasi medis.

## 4. C7 — Knowledge Assistant

### Deskripsi

C7 merupakan pembungkus (wrapper) dari fungsi retriever yang tersedia pada Paket B. Tool ini digunakan untuk mencari informasi terkait aktivitas fisik, lari, dan kesehatan umum berdasarkan dokumen dalam Knowledge Base.

C7 menggunakan fungsi `retrieve_kb()` dari `c4_rag_pipeline.py` pada Paket B.

### Fungsi Utama

`search_knowledge(query, k=5)`

Fungsi ini menerima pertanyaan pengguna, mengambil dokumen yang relevan dari Knowledge Base, dan mengembalikan hasil pencarian beserta referensinya.

### Informasi yang Dikembalikan

- Teks hasil retrieval.
- Skor kemiripan dokumen.
- ID dokumen.
- Judul sumber.
- Judul bagian dokumen.
- Nama sumber referensi.
- URL sumber referensi.

### Contoh Penggunaan

```python
from c7_knowledge_assistant import search_knowledge

result = search_knowledge(
    "Berapa menit aktivitas sedang yang disarankan per minggu?"
)

print(result)
```

### Hasil Pengujian

C7 berhasil mengambil lima hasil retrieval dari Knowledge Base untuk pertanyaan pengujian mengenai durasi aktivitas fisik mingguan.

Hasil retrieval mencakup dokumen dari CDC dan NHS beserta referensi sumbernya.

C7 menyediakan konteks dan referensi bagi agent utama untuk menyusun jawaban. Penyusunan jawaban akhir oleh LLM dilakukan pada Paket D.

## 5. Cara Menjalankan

Jalankan perintah berikut dari direktori utama proyek:

```powershell
python "Paket C/c6_activity_analyzer.py"
```

Untuk menguji C7:

```powershell
python "Paket C/c7_knowledge_assistant.py"
```

Pastikan dependensi Paket B sudah terpasang dan Knowledge Base telah diindeks sebelum menjalankan C7.

## 6. Integrasi dengan Paket Lain

Paket C memiliki keterkaitan dengan paket lain sebagai berikut:

- **Paket A:** Menyediakan data aktivitas yang telah dibersihkan dan diringkas untuk C6.
- **Paket B:** Menyediakan pipeline RAG dan Knowledge Base yang digunakan oleh C7.
- **Paket D:** Mengintegrasikan C6 dan C7 sebagai tools dalam agent utama, bersama LLM dan sistem memori.

## 7. Batasan

- Analisis aktivitas bergantung pada data hasil pemrosesan Paket A.
- Informasi pengetahuan bergantung pada dokumen yang tersedia di Knowledge Base.
- Hasil retrieval tidak selalu seluruhnya relevan sehingga agent utama perlu memilih konteks yang benar-benar mendukung jawaban.
- Informasi aktivitas dan rekomendasi bersifat umum, bukan pengganti konsultasi tenaga kesehatan.
