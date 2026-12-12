"""C5 - Long-term memory: simpan percakapan dan profil per user_id, lalu panggil kembali."""
import torch  
import os
import json
import pandas as pd

from common import PAKET_A, get_collection

MEM_COLLECTION = "user_memory"

# batas bawah yang aman yaitu di bawah skor jawaban benar terendah (0.342), jadi tidak ada yang terbuang
# catatan: skor benar dan salah tumpang tindih, jadi ambang ini tidak menyaring hasil yang kurang relevan
DEFAULT_MIN_SCORE = 0.30

PROFILE_KEYS = ["age", "fitness_level", "preferred_activity", "weekly_target_minutes", "personal_goal"]

# menyimpan satu percakapan sebagai satu dokumen, dengan user_id di metadata
# turns berbentuk [(role, message), ...]
def save_conversation(user_id, conv_id, session_date, turns):
    text = "\n".join(f"{role}: {msg}" for role, msg in turns)
    get_collection(MEM_COLLECTION).upsert(
        ids=[f"conv_{conv_id}"], documents=[text],          
        metadatas=[{"type": "conversation", "user_id": user_id,
                    "conv_id": conv_id, "session_date": session_date}])

# menyimpan profil pengguna dalam bentuk teks (untuk dicari) dan JSON di metadata (untuk diambil utuh)
def save_profile(user_id, profile):
    p = {k: (int(profile[k]) if k in ("age", "weekly_target_minutes") else str(profile[k]))
         for k in PROFILE_KEYS}
    text = ("Profil pengguna: usia {age}, level {fitness_level}, aktivitas {preferred_activity}, "
            "target {weekly_target_minutes} menit/minggu, tujuan {personal_goal}").format(**p)
    get_collection(MEM_COLLECTION).upsert(
        ids=[f"profile_{user_id}"], documents=[text],
        metadatas=[{"type": "profile", "user_id": user_id, "profile_json": json.dumps(p)}])

# mengambil profil langsung lewat id (bukan pencarian kemiripan), None jika belum ada
def get_profile(user_id):
    r = get_collection(MEM_COLLECTION).get(ids=[f"profile_{user_id}"])
    return json.loads(r["metadatas"][0]["profile_json"]) if r["ids"] else None

# mencari percakapan lama milik user_id saja, hasil kosong jika tidak ada yang cukup relevan
# mengembalikan list dict: text, score, conv_id, session_date
def recall_memory(user_id, query, k=3, min_score=DEFAULT_MIN_SCORE):
    col = get_collection(MEM_COLLECTION)

    # filter user_id memastikan ingatan pengguna lain tidak ikut terambil
    where = {"$and": [{"user_id": user_id}, {"type": "conversation"}]}
    if not col.get(where=where, limit=1)["ids"]:
        return []  # pengguna belum punya percakapan tersimpan

    r = col.query(query_texts=[query], n_results=k, where=where)
    out = []
    for doc, meta, dist in zip(r["documents"][0], r["metadatas"][0], r["distances"][0]):
        score = 1 - dist  # Chroma memberi jarak (kecil = mirip), dibalik menjadi skor (besar = mirip)
        if score >= min_score:
            out.append({"text": doc, "score": round(score, 4),
                        "conv_id": meta["conv_id"], "session_date": meta["session_date"]})
    return out

# memuat percakapan contoh dan profil 10 pengguna dari folder Paket A
# mengembalikan (jumlah percakapan, jumlah profil)
def load_seed_data():
    seed = pd.read_csv(os.path.join(PAKET_A, "data/eval/memory_seed_conversations.csv"))
    for conv_id, g in seed.groupby("conv_id"):
        g = g.sort_values("turn_no")  
        save_conversation(g["user_id"].iloc[0], conv_id, g["session_date"].iloc[0],
                          list(zip(g["role"], g["message"])))

    users = pd.read_csv(os.path.join(PAKET_A, "data/users.csv"))
    for _, u in users.iterrows():
        save_profile(u["user_id"], u)
    return seed["conv_id"].nunique(), len(users)

if __name__ == "__main__":
    print("Percakapan, profil:", load_seed_data())
    print(recall_memory("U01", "Aku biasanya lari jam berapa dan di mana?"))