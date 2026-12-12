"""Fixture uji Paket E. Sama seperti Paket D: embedding asli (470 MB) diganti bag-of-words ber-hash
dan LLM diganti LLM palsu, sehingga yang diuji adalah PIPA aplikasi, bukan kualitas jawaban."""
import hashlib
import os
import re
import sys
import tempfile
import types
from pathlib import Path

sys.modules.setdefault("torch", types.ModuleType("torch"))   # common.py (Paket B) meng-import torch
os.environ["VECTOR_DB_DIR"] = tempfile.mkdtemp(prefix="pacemate_e_testdb_")
os.environ["PACEMATE_WORKSPACE"] = tempfile.mkdtemp(prefix="pacemate_e_ws_")
E_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(E_DIR))

import pytest
from chromadb import EmbeddingFunction
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult

import e_backend as eb  # noqa: E402  (meng-import c8_config lebih dulu)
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
def index_ready():
    return eb.ensure_index()


@pytest.fixture()
def ws(tmp_path, index_ready):
    """Workspace baru di folder sementara, sudah aktif (C6 diarahkan ke sana)."""
    w = eb.Workspace(tmp_path / "ws").ensure().activate()
    yield w
    # kembalikan C6 ke workspace bawaan lingkungan uji supaya uji lain tidak terpengaruh
    eb.Workspace().ensure().activate()
