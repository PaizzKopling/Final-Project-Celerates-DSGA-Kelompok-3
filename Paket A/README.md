# Ringkasan Paket A

Paket ini berisi data sintetis (C1), dokumen Knowledge Base (C2), dan skrip data processing (C3) untuk chatbot *Personal Running & Walking Coach* berbasis RAG dan Long-Term Conversational Memory.

## Gambaran konsep

1. **C1** membuat data sintetis dari rancangan persona dengan tambaha jawaban yang benar (jarak, pace, tren) diketahui sebagai *kunci jawaban*.
2. Data sengaja **dikotori** (duplikat, satuan meter, durasi `mm:ss`, dll.) dan dicatat di `data_quality_log.csv`.
3. **C3** membersihkan data, lalu hasilnya dibandingkan dengan kunci (`c3_verify_against_key.py`).
4. **C2** menyiapkan tiga dokumen knowledge base ringkas bermetadata sumber untuk RAG.
5. **Evaluation dataset** (pertanyaan + jawaban benar) dipakai untuk mengukur ketepatan chatbot.

## Struktur folder

```
pacemate_c1_c3/
├── c1_generate_synthetic_data.py   # C1: generator data (10 pengguna x 10 minggu)
├── c1b_make_eval_dataset.py        # C1: evaluation dataset + percakapan memori
├── c2_load_knowledge_base.py       # C2: pembaca dokumen KB (bahan chunking RAG)
├── c3_data_processing.py           # C3: validasi, pembersihan, metrik, ringkasan
├── c3_verify_against_key.py        # pengujian C3 terhadap kunci jawaban
├── knowledge_base/
│   ├── kb01_nhs_couch_to_5k.txt
│   ├── kb02_cdc_adult_activity.txt
│   └── kb03_cdc_what_counts.txt
└── data/
    ├── users.csv                    # profil pengguna (atribut sesuai ringkasan proyek)
    ├── activities_raw.csv           # data aktivitas KOTOR (input C3)
    ├── weekly_checkins.csv          # perasaan + catatan mingguan (terhubung lewat user_id)
    ├── key/                         # Kunci Jawaban
    │   ├── activities_clean_key.csv
    │   ├── weekly_summary_key.csv
    │   ├── user_progress_key.csv
    │   └── data_quality_log.csv
    ├── eval/
    │   ├── eval_questions.csv       # 91 pertanyaan + jawaban benar
    │   └── memory_seed_conversations.csv
    └── processed/                   # keluaran C3 (untuk tahap berikutnya)
        ├── activities_clean.csv
        ├── activities_rejected.csv
        ├── weekly_summary.csv
        └── user_progress.csv
```

**Urutan menjalankan** 

```
python c1_generate_synthetic_data.py
python c1b_make_eval_dataset.py
python c3_data_processing.py
python c3_verify_against_key.py
python c2_load_knowledge_base.py
```

## C1 - Data sintetis

- **10 persona (U01-U10), 10 minggu** (28 September - 6 Desember 2026), 386 aktivitas bersih.
- Tren rancangan: membaik (U01, U03, U05, U08, U09), stabil (U02, U04, U06, U07), menurun (U10, pace melambat dan detak jantung naik di minggu 8-10).
- Skenario khusus: U06 minggu ke-6 kosong, U07 minggu ke-5 kosong, U08 hanya 1 sesi di minggu 5 dan 6.
- Skema `activities_raw.csv`: `activity_id, user_id, date, activity_type, distance_km, duration_min, avg_heart_rate, max_heart_rate`.

**Kekotoran yang disisipkan** (55 masalah pada 396 baris):

| Jenis | Jumlah | Penanganan |
|---|---|---|
| `duplicate_row` | 6 | buang salah satu |
| `missing_hr` | 7 | biarkan NaN, jangan isi 0 |
| `hr_outlier` | 5 | di luar 40-220 bpm menjadi NaN |
| `distance_in_meters` | 5 | bagi 1000 |
| `duration_mmss` | 6 | ubah ke menit desimal |
| `negative_distance` | 3 | nilai mutlak |
| `activity_type_label` | 12 | seragamkan ke `running` / `walking` |
| `date_format_dmy` | 7 | baca sebagai hari/bulan/tahun |
| baris sampah | 4 | buang baris |

**Aturan yang dipakai:**
- Pace = durasi (menit) / jarak (km). Pace mingguan = total durasi / total jarak.
- Label tren: perubahan pace 3 minggu terakhir vs 3 minggu pertama. Di bawah -2% = *membaik*, di atas +2% = *menurun*, selain itu *stabil*.
- Rekomendasi target minggu depan (aturan heuristik tim, bukan dari KB): rata-rata jarak 3 minggu terakhir x 1,10 (membaik), 1,05 (stabil), atau 0,90 (menurun); jika ada minggu kosong, tetap.
- `weekly_target_minutes` dalam menit agar sebanding dengan rekomendasi CDC.

## C1b - Evaluation dataset

91 pertanyaan: `activity_analysis` (44), `recommendation` (10), `rag_knowledge` (16), `rag_out_of_scope` (2), `combined` (3), `memory_recall` (10), `memory_plus_activity` (2), `memory_absent` (2), `memory_isolation` (2). Percakapan di `memory_seed_conversations.csv` harus dimasukkan ke vector database lebih dulu, dengan `user_id` sebagai metadata filter.

## C2 - Knowledge Base

- Tiga dokumen ringkasan (sekitar 2.200 kata), ditulis ulang dengan kata sendiri, berbahasa Inggris, dengan metadata sumber di awal tiap file.
- Dibagi per bagian `## ...` (37 bagian: KB01 20, KB02 8, KB03 9) yang siap menjadi chunk; KB01 dipecah per minggu. Tiap dokumen punya bagian *Quick facts*.
- Pakai model embedding **multibahasa** karena pertanyaan evaluasi berbahasa Indonesia.
- Isi diambil dari halaman yang dibaca 9-10 Desember 2026
- KB tidak memuat zona detak jantung atau kalori sehingga dua pertanyaan `rag_out_of_scope` memang tidak terjawab.

## C3 - Data processing

Alur: baca CSV sebagai teks, validasi kolom wajib, bersihkan baris demi baris, hitung metrik (jarak, durasi, pace, kecepatan, detak jantung), buat ringkasan mingguan dan perkembangan, simpan ke `data/processed/`.

Fungsi `process_activity_file(sumber_aktivitas, sumber_users, folder_output)` menerima path atau file dari `st.file_uploader` yang siap diintegrasikan pada streamlit

Hasil uji: 41 pemeriksaan di `c3_verify_against_key.py` seluruhnya berhasil; uji negatif (konversi meter dimatikan) membuat 10 pemeriksaan gagal sehingga pengujian terbukti mendeteksi bug.