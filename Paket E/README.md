# Paket E - Aplikasi Streamlit dan Pengujian (Faiz)

| File | Isi |
|---|---|
| `app.py` | C9, aplikasi Streamlit: profil, unggah, ringkasan + grafik, analisis + rekomendasi, chatbot |
| `e_backend.py` | Logika aplikasi tanpa Streamlit (workspace data, profil, unggah, dashboard) |
| `e_eval.py` | C10, evaluasi 91 soal dari `Paket A/data/eval/eval_questions.csv` |
| `tests/` | 30 uji otomatis (tanpa LLM asli dan tanpa model embedding 470 MB) |

## Menjalankan

```
pip install -r requirements.txt            # streamlit minimal 1.50; plus satu paket penyedia LLM
cp .env.example .env                       # isi LLM_MODEL dan kunci API
streamlit run "Paket E/app.py"
```

Run pertama membangun vector database otomatis (mengunduh model embedding sekitar 470 MB), jadi
`c8_build_index.py` tidak wajib dijalankan lebih dulu. Pakai Python 3.11 (lihat README utama).

Tanpa `.env`, tab Profil, Ringkasan, dan Analisis tetap berfungsi (memakai Tool 1 / C6 langsung).
Hanya tab Chatbot yang butuh LLM; kalau belum diatur, aplikasi menampilkan pesan, bukan error.

## Bagaimana data mengalir

```
file CSV/JSON --> C3 (validasi, pembersihan) --> Paket E/workspace/processed/*.csv
                                                        |-- tab Ringkasan dan Analisis (C6)
                                                        '-- Tool 1 milik agent Paket D (C6)
form profil --> workspace/users.csv + save_profile() di vector database (C5)
chat --> PaceMateAgent.chat(user_id, pesan, session_id)  (Paket D)
```

- Kode Paket A-D **tidak diubah**. Aplikasi menyalin data contoh Paket A ke `Paket E/workspace/` (di-gitignore)
  dan mengarahkan C6 ke sana lewat `Workspace.activate()`. Tombol "Reset data kerja" mengembalikan data contoh.
- Unggahan selalu dianggap milik pengguna yang sedang dipilih. Mode "Ganti" menghapus aktivitas lama pengguna
  itu, mode "Tambahkan" menambah. Kalau tidak ada satu baris pun yang lolos pembersihan, data lama tidak berubah.
- Kolom detak jantung boleh tidak ada. Nama kolom umum (`tanggal`, `jarak_km`, `durasi_menit`, `jenis`, ...) dikenali.
- Pengguna baru wajib berusia minimal 18 tahun (pedoman CDC di Knowledge Base untuk dewasa).
- Satu sesi chat = satu `session_id` per pengguna; tombol "Percakapan baru" membuat sesi baru, jadi memori
  lama tidak tertimpa (`conv_id` = `user_id_sessionid`).
- Nomor minggu (`week_number`) dari C3 dihitung dari aktivitas paling awal di SELURUH pengguna, jadi bisa bergeser
  kalau unggahan mengubah tanggal paling awal. Grafik memakai tanggal awal minggu, bukan nomor minggu.

## Pengujian (C10)

```
cd "Paket E" && python -m pytest tests -q        # uji pipa aplikasi, offline

python "Paket E/e_eval.py" --limit 5             # coba kecil dulu (butuh LLM)
python "Paket E/e_eval.py"                       # 91 soal; --sleep 4 kalau terkena batas kuota API
```

Hasil di `Paket E/eval_results/`: `eval_results.csv` (jawaban, tool, ingatan, skor per soal) dan `eval_summary.md`
(tabel untuk Laporan Tabel 3.1). Soal bertipe angka dinilai otomatis dengan toleransi dari file soal; soal
bertipe teks diisi manual di kolom `skor_manual` (1/0), lalu:

```
python "Paket E/e_eval.py" --summarize "Paket E/eval_results/eval_results.csv"
```

Evaluasi memakai vector database sementara (percakapan uji tidak masuk memori sungguhan) dan data Paket A
apa adanya. Uji `tests/` memeriksa pipa (routing, isolasi pengguna, unggahan, UI), bukan kualitas jawaban LLM.
