"""Fixture uji. Model embedding asli (470 MB) tidak dipakai agar uji cepat dan bisa offline:
embedding diganti bag-of-words ber-hash. Ini menguji PIPA (routing, isolasi, memori, format),
BUKAN kualitas retrieval, yang sudah diukur Paket B dengan model aslinya."""
import hashlib
import os
import re
import sys
import tempfile
import types
from pathlib import Path

sys.modules.setdefault("torch", types.ModuleType("torch"))   # common.py meng-import torch
os.environ["VECTOR_DB_DIR"] = tempfile.mkdtemp(prefix="pacemate_testdb_")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from chromadb import EmbeddingFunction

import c8_config  # noqa: E402,F401
import common  # noqa: E402  (Paket B)


class HashEmbedding(EmbeddingFunction):
    DIM = 384

    def __init__(self):
        pass

    def __call__(self, input):
        out = []
        for text in input:
            v = [0.0] * self.DIM
            for tok in re.findall(r"[a-z0-9]+", text.lower()):
                v[int(hashlib.md5(tok.encode()).hexdigest(), 16) % self.DIM] += 1.0
            n = sum(x * x for x in v) ** 0.5 or 1.0
            out.append([x / n for x in v])
        return out

    @staticmethod
    def name():
        return "hash-bow-test"

    def get_config(self):
        return {}

    @staticmethod
    def build_from_config(config):
        return HashEmbedding()


common._embedder = HashEmbedding()


class ScriptedLLM(BaseChatModel):
    """LLM palsu: memutar jawaban yang sudah ditulis. Mencatat setiap prompt yang diterima."""
    script: list
    calls: list = []
    cursor: int = 0

    def bind_tools(self, tools, **kwargs):
        return self

    @property
    def _llm_type(self):
        return "scripted"

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        self.calls.append(list(messages))
        item = self.script[self.cursor]
        self.cursor += 1
        msg = item(messages) if callable(item) else item
        return ChatResult(generations=[ChatGeneration(message=msg)])


def tool_call(name, **args):
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": f"call_{name}"}])


@pytest.fixture(scope="session")
def seeded():
    """Bangun indeks KB dan muat percakapan + profil contoh, sekali untuk semua uji."""
    import c4_rag_pipeline
    import c5_memory
    n_kb = c4_rag_pipeline.build_kb_index()
    n_conv, n_prof = c5_memory.load_seed_data()
    return {"kb": n_kb, "conv": n_conv, "profiles": n_prof}
