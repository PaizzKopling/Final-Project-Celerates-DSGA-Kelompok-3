import torch  
import os
import chromadb
from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction

# Lokasi folder Paket A dan folder database vektor 
PAKET_A = os.environ.get("PAKET_A_DIR", "./Paket A")
DB_DIR = os.environ.get("VECTOR_DB_DIR", "./vector_db")

# Model multibahasa (dokumen KB berbahasa Inggris, pertanyaan berbahasa Indonesia)
EMBED_MODEL = "paraphrase-multilingual-MiniLM-L12-v2"

_embedder = None  # disimpan di sini supaya model cuma dimuat sekali

# kembalikan fungsi embedding. Model dimuat saat pertama kali dipanggil saja
def get_embedder():
    global _embedder
    if _embedder is None:
        _embedder = SentenceTransformerEmbeddingFunction(
            model_name=EMBED_MODEL, normalize_embeddings=True)
    return _embedder

# buka koneksi ke database Chroma yang tersimpan di folder DB_DIR
def get_client():
    return chromadb.PersistentClient(path=DB_DIR)

# ambil koleksi bernama `name`, dibuat otomatis kalau belum ada. memakai jarak cosine, jadi skor kemiripan = 1 - distance
def get_collection(name):
    return get_client().get_or_create_collection(
        name=name, embedding_function=get_embedder(),
        metadata={"hnsw:space": "cosine"})