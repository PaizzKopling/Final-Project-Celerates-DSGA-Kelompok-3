"""C8/C11 - Konfigurasi bersama: path absolut antar-paket, pemuatan .env, dan pembuat LLM.

Modul ini harus di-import PERTAMA oleh modul Paket D, karena ia mengatur
PAKET_A_DIR dan VECTOR_DB_DIR sebelum Paket B (common.py) dibaca.
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAKET_A = ROOT / "Paket A"
PAKET_B = ROOT / "Paket B"
PAKET_C = ROOT / "Paket C"

# Paket B membaca dua variabel ini lewat os.environ saat di-import.
os.environ.setdefault("PAKET_A_DIR", str(PAKET_A))
os.environ.setdefault("VECTOR_DB_DIR", str(ROOT / "vector_db"))

for p in (PAKET_C, PAKET_B):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

# .env opsional (python-dotenv); variabel lingkungan biasa tetap berlaku
try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except ImportError:
    pass

# Berapa kali agent boleh bolak-balik antara LLM dan tool dalam satu pertanyaan
MAX_STEPS = int(os.environ.get("AGENT_MAX_STEPS", "8"))
# Jumlah chunk KB dan ingatan yang diambil (Paket B menyarankan k=5 untuk KB)
KB_TOP_K = 5
MEMORY_TOP_K = 3


def get_llm():
    """Buat model chat dari variabel lingkungan, tanpa mengunci ke satu penyedia.

    LLM_MODEL    wajib, mis. "gpt-4o-mini", "gemini-2.0-flash", "claude-haiku-4-5"
    LLM_PROVIDER opsional, mis. "openai", "google_genai", "anthropic" (ditebak dari nama model bila kosong)
    Kunci API memakai nama standar penyedia (OPENAI_API_KEY, GOOGLE_API_KEY, ANTHROPIC_API_KEY, ...).
    """
    model = os.environ.get("LLM_MODEL")
    if not model:
        raise RuntimeError(
            "LLM_MODEL belum diatur. Salin .env.example menjadi .env lalu isi LLM_MODEL "
            "dan kunci API penyedia yang dipakai.")
    from langchain.chat_models import init_chat_model
    provider = os.environ.get("LLM_PROVIDER") or None
    kwargs = {}
    if os.environ.get("LLM_TEMPERATURE"):   # opsional; sebagian model memakai nilai tetap dan mengabaikannya
        kwargs["temperature"] = float(os.environ["LLM_TEMPERATURE"])
    return init_chat_model(model, model_provider=provider, **kwargs)
