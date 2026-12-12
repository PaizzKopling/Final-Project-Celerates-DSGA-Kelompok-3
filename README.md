# PaceMate AI: Personal Running & Walking Coach

Chatbot pelatih lari dan jalan kaki berbasis RAG dan Long-Term Conversational Memory.
Dua tool agent: **Activity Performance Analyzer** (C6) dan **Running & Walking Knowledge Assistant** (C7).

## Struktur

```
Paket A/   Data sintetis, Knowledge Base, data processing (Naufal)
Paket B/   Vector database: RAG (C4) dan memori jangka panjang (C5) (Mayla)
Paket C/   Tool 1 (C6) dan Tool 2 (C7) (Salwa)
Paket D/   Agent LangGraph (C8) dan integrasi (Latifa)
Paket E/   Aplikasi Streamlit dan pengujian (Faiz)
```

## Alur satu pertanyaan

```
load_context -> agent <-> tools -> save_memory
```

1. `load_context`: ambil profil dan ingatan lama yang relevan milik pengguna itu (Paket B), cek kata kunci keluhan kesehatan.
2. `agent`: LLM menyusun jawaban dan memilih sendiri tool 1, tool 2, keduanya, atau tidak ada.
3. `tools`: C6 membaca data hasil C3 pengguna itu; C7 memanggil `retrieve_kb` lalu mengembalikan kutipan bersumber.
4. `save_memory`: percakapan sesi disimpan ke vector database.

## Menjalankan

**Pakai Python 3.11** (atau 3.10). Di Windows, Python 3.12 membuat ChromaDB 1.5.9 crash (access violation) saat menulis data.

```
pip install -r requirements.txt          # plus satu paket penyedia LLM
cp .env.example .env                     # lalu isi LLM_MODEL dan kunci API
python "Paket D/c8_build_index.py"       # bangun vector database (harus: 37, lalu 10 dan 10)
python "Paket D/c8_chat_cli.py" --user U01     # uji di terminal
streamlit run "Paket E/app.py"                 # aplikasi (lihat Paket E/README.md)
```

`c8_config.py` mengatur `PAKET_A_DIR` dan `VECTOR_DB_DIR` secara otomatis ke path absolut, jadi skrip Paket D bisa dijalankan dari folder mana saja. Run pertama mengunduh model embedding (sekitar 470 MB).

Pengujian pipa (tanpa LLM asli dan tanpa model embedding): `cd "Paket D" && python -m pytest tests -q`

## Untuk Paket E (Streamlit)

```python
from c8_agent import PaceMateAgent        # tambahkan "Paket D" ke sys.path, import c8_config dulu
agent = PaceMateAgent()
sid = agent.new_session_id()              # satu per sesi chat (simpan di st.session_state)
r = agent.chat("U01", "Berapa total jarakku?", sid)
r["reply"], r["tools_used"], r["memories_used"], r["health_flag"]
```

## Aturan penting

- `user_id` selalu dari aplikasi, tidak pernah dari LLM; tool 1 hanya bisa membaca data pengguna yang sedang chat.
- `conv_id` memori dibentuk `user_id_sessionid`. Jangan mengirim `conv_id` yang sama untuk percakapan berbeda: `save_conversation` menimpa.
- Kunci API hanya di `.env` (tidak di-commit).
- Saran bersifat umum, bukan nasihat medis; pedoman CDC berlaku untuk dewasa.
